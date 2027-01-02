from __future__ import annotations

import math
import numpy as np
from PIL import Image
from .disparity_review import classify_deviation

from .alignment import _warp_pair_symmetric_simple
from .geometry import center_crop_to_common_size, crop_pair_to_aspect_and_framing, crop_shifted_pair_to_overlap

def _rgb_to_luma_uint8(rgb: np.ndarray) -> np.ndarray:
    """Return uint8 luma image from an RGB array."""
    arr = np.asarray(rgb)
    if arr.ndim == 2:
        if arr.dtype == np.uint8:
            return arr
        gray = arr
    elif arr.ndim == 3 and arr.shape[2] >= 3:
        gray = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2])
    else:
        gray = np.zeros(arr.shape[:2], dtype=np.float32)
    return np.clip(gray, 0, 255).astype(np.uint8)

def _resize_pair_for_disparity(left: np.ndarray, right: np.ndarray, max_width: int) -> tuple[np.ndarray, np.ndarray, float]:
    """Resize a corrected pair for dense/semi-dense disparity analysis.

    The returned scale maps full-resolution half-image pixels to analysis pixels.
    """
    if left is None or right is None:
        return left, right, 1.0
    h = min(left.shape[0], right.shape[0])
    w = min(left.shape[1], right.shape[1])
    left = left[:h, :w]
    right = right[:h, :w]
    if w <= 0 or max_width <= 0 or w <= max_width:
        return left, right, 1.0
    scale = float(max_width) / float(w)
    new_size = (max(1, round(w * scale)), max(1, round(h * scale)))
    l_img = Image.fromarray(left, "RGB").resize(new_size, Image.Resampling.LANCZOS)
    r_img = Image.fromarray(right, "RGB").resize(new_size, Image.Resampling.LANCZOS)
    return np.asarray(l_img, dtype=np.uint8), np.asarray(r_img, dtype=np.uint8), scale

def _robust_percentiles(values: np.ndarray, percentiles: list[float]) -> dict[str, float | None]:
    values = np.asarray(values, dtype=np.float32)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return {str(p).replace('.', '_'): None for p in percentiles}
    out = {}
    for p in percentiles:
        out[str(p).replace('.', '_')] = float(np.percentile(values, p))
    return out

def _largest_components_for_mask(mask: np.ndarray, values: np.ndarray, prefer_high: bool, min_area: int) -> list[dict]:
    """Return connected-component summaries for an extreme disparity mask."""
    try:
        import cv2
    except Exception:
        return []
    mask_u8 = (np.asarray(mask, dtype=bool).astype(np.uint8) * 255)
    n, labels, stats, _centroids = cv2.connectedComponentsWithStats(mask_u8, connectivity=8)
    comps = []
    for idx in range(1, int(n)):
        area = int(stats[idx, cv2.CC_STAT_AREA])
        if area < int(min_area):
            continue
        ys, xs = np.where(labels == idx)
        if ys.size == 0:
            continue
        vals = np.asarray(values[ys, xs], dtype=np.float32)
        vals = vals[np.isfinite(vals)]
        if vals.size == 0:
            continue
        robust_value = float(np.percentile(vals, 98 if prefer_high else 2))
        comps.append({
            "area_px": area,
            "bbox": [
                int(stats[idx, cv2.CC_STAT_LEFT]),
                int(stats[idx, cv2.CC_STAT_TOP]),
                int(stats[idx, cv2.CC_STAT_LEFT] + stats[idx, cv2.CC_STAT_WIDTH]),
                int(stats[idx, cv2.CC_STAT_TOP] + stats[idx, cv2.CC_STAT_HEIGHT]),
            ],
            "mean_permille": float(np.mean(vals)),
            "median_permille": float(np.median(vals)),
            "robust_edge_permille": robust_value,
        })
    comps.sort(key=lambda c: (abs(float(c.get("robust_edge_permille", 0.0))), int(c.get("area_px", 0))), reverse=True)
    return comps[:8]

def _classify_range(result: dict) -> None:
    if result['uncertain_reasons']:
        result.update(status='uncertain', traffic='gray')
    else:
        result['status'], result['traffic'] = classify_deviation(result['deviation_permille'])


def analyze_horizontal_disparity(left_rgb, right_rgb, max_width=2000, *, parallel=False) -> dict:
    """Keep local endpoint evidence separate from confidence in the full span."""
    result = _measure_range(left_rgb, right_rgb, max_width, parallel=parallel)
    reasons = set(result.get('uncertain_reasons', ()))
    ready = bool(result.get('ready'))
    sufficient = ready and not reasons.intersection({
        'disparity_range_unreliable', 'low_valid_area'})
    limits = result.get('search_limit_edges', ())
    result['endpoint_assessment'] = {
        'near_supported': sufficient and 'near' not in limits and not reasons.intersection({
            'near_edge_unconfirmed', 'near_control_unconfirmed', 'nearer_surface_unresolved',
            'high_edge_cluster_missing'}),
        'far_supported': sufficient and 'far' not in limits and not reasons.intersection({
            'far_edge_unconfirmed', 'far_edge_outside_estimate', 'low_edge_cluster_missing'}),
        'range_confirmed': ready and not reasons and result.get('status') != 'uncertain',
    }
    for name, marker in result.get('endpoints', {}).get('markers', {}).items():
        if not result['endpoint_assessment'].get(name + '_supported'):
            marker['tentative'] = True
    return result


def _measure_range(left_rgb, right_rgb, max_width, *, parallel=False) -> dict:
    """Resolve uncertain endpoints separately. Never run a second dense match."""
    result = _analyze_horizontal_disparity(left_rgb, right_rgb, max_width, **({"parallel": True} if parallel else {}))
    reasons = result.get('uncertain_reasons', [])
    far_problem = bool({'far_edge_unconfirmed', 'far_edge_outside_estimate'}.intersection(reasons))
    near_problem = 'near_edge_unconfirmed' in reasons
    if not result.get('ready') or not (far_problem or near_problem):
        return result
    nh, nw = min(left_rgb.shape[0], right_rgb.shape[0]), min(left_rgb.shape[1], right_rgb.shape[1])
    ah, aw = result['analysis_height'], result['analysis_width']
    if min(nh / ah, nw / aw) < 1.5 or result['deviation_permille'] < .5:
        return result

    from .range_evidence import measure_range_evidence
    left, right = left_rgb[:nh, :nw], right_rgb[:nh, :nw]
    evidence = measure_range_evidence(left, right, int(max_width), result)
    far, near = (evidence['endpoints'][key] for key in ('far', 'near'))
    low, high = result['low_edge_permille'], result['high_edge_permille']
    audit = dict(accepted=False, reason='primary_endpoints_unconfirmed',
                 original_low_edge_permille=low, original_high_edge_permille=high,
                 original_deviation_permille=high-low)
    result['range_recovery'] = audit
    margin = .5 * 1000 / aw
    markers = result.setdefault('endpoints', {}).setdefault('markers', {})

    def apply(name, point, value):
        marker = point.get('marker')
        if marker is not None:
            markers[name] = dict(marker, target_permille=value)
        else:
            markers.pop(name, None)
        audit[name + '_accepted'] = True
        audit['accepted'] = True

    # A directly verified foreground may extend a supported near estimate.
    # Never move an existing foreground backwards to resolve a far conflict.
    if near['confirmed'] and near['edge_permille'] > high + margin:
        high = near['edge_permille'] + margin
        apply('near', near, high)
        reasons[:] = [x for x in reasons if x != 'near_edge_unconfirmed']
        audit['reason'] = 'native_near_supported'

    if far_problem and far['confirmed']:
        value = far['edge_permille']
        audit['verified_far_permille'] = value
        support = result['far_confirmation']['maximum_supported_px']
        if support is not None and value > (1 - support) * 1000 / aw:
            audit['reason'] = 'unresolved_original_far_support'
        elif value < high - .5:
            # Only a contraction discards potential scene depth. Check that
            # end on a smaller proxy using direct matches, without another SGBM.
            shrink = value - margin > low + 1e-9
            accepted = True
            near_uncertain = not near['confirmed']
            if shrink:
                control = measure_range_evidence(left, right, max(80, round(aw*2/3)))
                other = control['endpoints']['far']
                differences = {}
                for key in ('far', 'near'):
                    first, second = evidence['endpoints'][key], control['endpoints'][key]
                    differences[key] = (abs(first['edge_permille'] - second['edge_permille'])
                                        if first['confirmed'] and second['confirmed'] else None)
                audit['endpoint_differences_permille'] = differences
                near_uncertain = differences['near'] is None or differences['near'] > 1.5
                if not other['confirmed']:
                    accepted = False
                    audit['reason'] = 'control_endpoints_unconfirmed'
                elif differences['far'] > 1.5:
                    accepted = False
                    audit['reason'] = 'control_endpoints_disagree'
                elif other['edge_permille'] < value:
                    far = other
            if accepted:
                low = far['edge_permille'] - margin
                apply('far', far, low)
                reasons[:] = [x for x in reasons if x not in
                              {'far_edge_unconfirmed', 'far_edge_outside_estimate'}]
                if shrink:
                    reasons.append('range_completeness_unconfirmed')
                audit['reason'] = 'native_far_supported_at_both_scales' if shrink else 'native_far_supported'
                if near_uncertain and 'near_edge_unconfirmed' not in reasons:
                    reasons.append('near_control_unconfirmed')

    if audit['accepted']:
        scope = 'observed_range_completeness_unconfirmed' if reasons else 'confirmed_range_extension'
        if 'near_control_unconfirmed' in reasons:
            scope = 'observed_range_near_control_unconfirmed'
        audit.update(scope=scope, measurement_margin_permille=margin)
        result.update(low_edge_permille=low, high_edge_permille=high,
                      deviation_permille=high-low, deviation_method='independent_native_endpoints')
        _classify_range(result)
    return result


def _analyze_horizontal_disparity(
    left_rgb: np.ndarray,
    right_rgb: np.ndarray,
    max_width: int = 2000,
    *, parallel: bool = False,
) -> dict:
    """Dense/semi-dense horizontal disparity probe for corrected stereo pairs.

    This is deliberately independent of AKAZE/SIFT matches.  It runs on the
    geometrically corrected pair and estimates horizontal parallax only.
    """
    try:
        import cv2
    except Exception as exc:
        return {
            "ready": False,
            "status": "error",
            "message": f"OpenCV nicht verfügbar: {exc}",
        }

    left_small, right_small, scale = _resize_pair_for_disparity(left_rgb, right_rgb, int(max_width))
    if left_small is None or right_small is None:
        return {"ready": False, "status": "error", "message": "Kein vollständiges Bildpaar."}

    h, w = left_small.shape[:2]
    if h < 40 or w < 80:
        return {"ready": False, "status": "error", "message": "Analysebild zu klein."}

    gray_l = _rgb_to_luma_uint8(left_small)
    gray_r = _rgb_to_luma_uint8(right_small)

    # Moderate local contrast normalization; useful for real stereo pairs with
    # slight camera/color differences, but still conservative.
    try:
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        gray_l_eq = clahe.apply(gray_l)
        gray_r_eq = clahe.apply(gray_r)
    except Exception:
        gray_l_eq, gray_r_eq = gray_l, gray_r

    # Cover a practical stereo range.  Values are in analysis pixels.
    # v1c returns to the wider original probe range.  The no-data side guard
    # bands are expected with SGBM and are shown as diagnostics; the near/far
    # decision no longer uses the most extreme tiny clusters, so the range itself
    # should not create false red Deviation values.
    search_half_range_permille = 80.0
    max_disp = int(max(32, min(192, round(w * (search_half_range_permille / 1000.0)))))
    min_disp = -max_disp
    num_disp = int(math.ceil((2 * max_disp + 1) / 16.0) * 16)
    if num_disp < 16:
        num_disp = 16

    block_size = 5
    channels = 1
    p1 = 8 * channels * block_size * block_size
    p2 = 32 * channels * block_size * block_size

    parameters = dict(
        minDisparity=min_disp,
        numDisparities=num_disp,
        blockSize=block_size,
        P1=p1,
        P2=p2,
        disp12MaxDiff=2,
        uniquenessRatio=8,
        speckleWindowSize=0,
        preFilterCap=31,
        mode=cv2.STEREO_SGBM_MODE_SGBM,
    )

    # SGBM's common full-search ROI otherwise removes large physical rims,
    # even for disparities whose correspondence is inside the real image.
    # Pad only for the matcher, then check every correspondence in the actual
    # unpadded images through LR consistency and independent patch evidence.
    padding = max(abs(min_disp), abs(min_disp + num_disp)) + block_size
    padded_l = cv2.copyMakeBorder(gray_l_eq, 0, 0, padding, padding, cv2.BORDER_REFLECT_101)
    padded_r = cv2.copyMakeBorder(gray_r_eq, 0, 0, padding, padding, cv2.BORDER_REFLECT_101)

    def compute(matcher, a, b):
        # Keep the original SGBM candidates for direct near-point verification.
        # Apply the same OpenCV speckle filter to the dense population only.
        fixed = matcher.compute(a, b)
        raw = fixed[:, padding:padding+w].astype(np.float32) / 16.0
        invalid = (min_disp - 1) * 16
        cv2.filterSpeckles(fixed, invalid, 80, 2 * 16)
        return raw, fixed[:, padding:padding+w] != invalid

    matcher = cv2.StereoSGBM_create(**parameters)
    if parallel:
        # Keep each matcher's mutable state private. Only single-pair analysis
        # with sufficient memory enables this, never the outer batch pool.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix='StereoFine-SGBM') as pool:
            reverse = pool.submit(compute, cv2.StereoSGBM_create(**parameters), padded_r, padded_l)
            disp_l_raw, stable_l = compute(matcher, padded_l, padded_r)
            disp_r_raw, stable_r = reverse.result()
    else:
        disp_l_raw, stable_l = compute(matcher, padded_l, padded_r)
        disp_r_raw, stable_r = compute(matcher, padded_r, padded_l)

    # Use the same settings in both directions. OpenCV rounds the search
    # length up to a multiple of 16. Admit only labels with a counterpart
    # in the opposite direction, including the two nominal boundaries.
    valid_l = np.isfinite(disp_l_raw) & (np.abs(disp_l_raw) <= max_disp)
    valid_r = np.isfinite(disp_r_raw) & (np.abs(disp_r_raw) <= max_disp)

    # Texture/confidence mask: disparity from flat areas is often unstable.
    sobel_x = cv2.Sobel(gray_l_eq, cv2.CV_32F, 1, 0, ksize=3)
    sobel_y = cv2.Sobel(gray_l_eq, cv2.CV_32F, 0, 1, ksize=3)
    grad = cv2.magnitude(sobel_x, sobel_y)
    texture_thresh = max(5.0, float(np.percentile(grad, 55)) * 0.35)
    texture_mask = grad >= texture_thresh

    # Left/right consistency.  For a left disparity d = x_left - x_right, the
    # corresponding right pixel is x_right = x_left - d.  Swapped SGBM returns
    # approximately -d at that location.
    yy, xx = np.indices((h, w), dtype=np.float32)
    x_right = xx - disp_l_raw
    y_right = yy
    disp_r_at = cv2.remap(
        disp_r_raw,
        x_right.astype(np.float32),
        y_right.astype(np.float32),
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=np.nan,
    )
    valid_r_at = cv2.remap(
        valid_r.astype(np.uint8),
        x_right.astype(np.float32),
        y_right.astype(np.float32),
        interpolation=cv2.INTER_NEAREST,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    ).astype(bool)
    lr_error = np.abs(disp_l_raw + disp_r_at)
    lr_consistent = np.isfinite(lr_error) & (lr_error <= 1.5)

    border = max(8, block_size * 2)
    border_mask = np.zeros((h, w), dtype=bool)
    border_mask[border:h-border if h > 2*border else h, border:w-border if w > 2*border else w] = True

    reciprocal = valid_l & valid_r_at & lr_consistent & border_mask
    stable_r_at = cv2.remap(stable_r.astype(np.float32), x_right, y_right, cv2.INTER_LINEAR) == 1
    confidence_mask = reciprocal & stable_l & stable_r_at & texture_mask
    valid_count = int(np.count_nonzero(confidence_mask))
    total = int(h * w)
    valid_ratio = 100.0 * valid_count / max(1, total)

    disp_permille = (disp_l_raw.astype(np.float32) / max(1.0, float(w))) * 1000.0
    valid_values = disp_permille[confidence_mask]
    if valid_values.size == 0:
        return {
            "ready": False,
            "status": "uncertain",
            "message": "Zu wenig belastbare Disparitätsdaten.",
            "analysis_width": int(w),
            "analysis_height": int(h),
            "scale": float(scale),
            "valid_pixels": 0,
            "valid_percent": 0.0,
        }

    pct = _robust_percentiles(valid_values, [0, 0.5, 1, 2, 5, 50, 95, 98, 99, 99.5, 100])

    # Robust percentiles remain the baseline. Small genuinely near surfaces
    # require separate physical evidence; a raw maximum remains unsafe.
    low_05 = pct["0_5"]
    high_995 = pct["99_5"]
    low_1 = pct["1"]
    high_99 = pct["99"]
    low_2 = pct["2"]
    high_98 = pct["98"]

    # 1/99 is the conservative default estimate.  0.5/99.5 is recorded as a
    # slightly more extreme cross-check; 0/100 remains diagnostic only.
    low_edge = low_1
    from .near_point import confirm_near_edge
    # Horizontal reflection changes d to -d without exchanging views. Reuse
    # the independent patch verifier to audit the opposite end of the range.
    # This is a certainty check only: never substitute a narrower range merely
    # because the actual farthest surface cannot be measured.
    far_confirmation = confirm_near_edge(
        np.ascontiguousarray(gray_l[:, ::-1]),
        np.ascontiguousarray(gray_r[:, ::-1]),
        np.ascontiguousarray(-disp_l_raw[:, ::-1]),
        np.ascontiguousarray(confidence_mask[:, ::-1]), -low_edge,
    )
    far_confirmation["coordinate_system"] = "horizontally_reflected_analysis_pixels_disparity_negated"
    near_confirmation = confirm_near_edge(gray_l, gray_r, disp_l_raw, confidence_mask, high_99)
    native_h = min(left_rgb.shape[0], right_rgb.shape[0])
    native_w = min(left_rgb.shape[1], right_rgb.shape[1])
    if not near_confirmation["confirmed"]:
        from .near_point_recovery import recover_near_edge
        near_confirmation, _ = recover_near_edge(
            gray_l, gray_r, disp_l_raw, confidence_mask, near_confirmation,
            left_rgb[:native_h, :native_w], right_rgb[:native_h, :native_w],
        )
    from .near_point import audit_nearer_surfaces
    near_confirmation, unresolved = audit_nearer_surfaces(
        gray_l, gray_r, disp_l_raw, reciprocal, near_confirmation,
        left_rgb[:native_h, :native_w],
        right_rgb[:native_h, :native_w])
    high_edge = float(near_confirmation["edge_permille"])
    deviation_permille = abs(high_edge - low_edge)
    deviation_permille_0_5_99_5 = abs(high_995 - low_05)
    deviation_permille_2_98 = abs(high_98 - low_2)

    min_area = max(80, int(total * 0.00005))
    low_mask = confidence_mask & (disp_permille <= low_2)
    high_mask = confidence_mask & (disp_permille >= high_98)
    low_components = _largest_components_for_mask(low_mask, disp_permille, prefer_high=False, min_area=min_area)
    high_components = _largest_components_for_mask(high_mask, disp_permille, prefer_high=True, min_area=min_area)

    # Conservative certainty rules.  These do not claim a perfect depth map; they
    # decide whether the automatic Deviation/Near/Far estimate is safe enough.
    uncertain_reasons = []
    if unresolved:
        uncertain_reasons.append("nearer_surface_unresolved")
    if valid_ratio < 2.0:
        uncertain_reasons.append("low_valid_area")
    if not low_components:
        uncertain_reasons.append("low_edge_cluster_missing")
    if not far_confirmation["confirmed"] or far_confirmation["unsupported_extreme"]:
        uncertain_reasons.append("far_edge_unconfirmed")
    supported_far = far_confirmation["maximum_supported_px"]
    if supported_far is not None and supported_far > -low_edge * w / 1000.0 + .5:
        uncertain_reasons.append("far_edge_outside_estimate")
    if not high_components:
        uncertain_reasons.append("high_edge_cluster_missing")
    range_evidence_permille = deviation_permille
    if (near_confirmation.get("recovery_validation") or {}).get("accepted"):
        # A measurement reserve is a framing allowance, not evidence of scene
        # depth. It must not make an otherwise uniform plane look certain.
        measured_near = max(high_99, float(near_confirmation["maximum_supported_px"]) * 1000 / w)
        range_evidence_permille = abs(measured_near - low_edge)
    if range_evidence_permille < 0.5:
        uncertain_reasons.append("disparity_range_unreliable")
    if not near_confirmation["confirmed"] or near_confirmation["unsupported_extreme"]:
        uncertain_reasons.append("near_edge_unconfirmed")
    supported_max = near_confirmation.get("maximum_supported_px")
    search_limit_edges = [name for name, value in (("near", supported_max), ("far", supported_far))
                          if value is not None and value >= max_disp - 2]
    if search_limit_edges:
        uncertain_reasons.append("disparity_search_limit")

    warning_reasons = []
    if deviation_permille_0_5_99_5 - deviation_permille > max(5.0, deviation_permille * 0.25):
        warning_reasons.append("outer_range_wider")
    if deviation_permille - deviation_permille_2_98 > max(5.0, deviation_permille * 0.25):
        warning_reasons.append("inner_range_narrower")
    if valid_ratio < 10.0:
        warning_reasons.append("low_valid_area_warning")

    classification = dict(uncertain_reasons=uncertain_reasons, deviation_permille=deviation_permille)
    _classify_range(classification)
    traffic, status = classification['traffic'], classification['status']

    from .endpoints import locate_endpoints
    endpoints = locate_endpoints((h, w), near_confirmation, far_confirmation, low_edge, high_edge)

    return {
        "ready": True,
        "status": status,
        "traffic": traffic,
        "analysis_width": int(w),
        "analysis_height": int(h),
        "requested_max_width": int(max_width),
        "scale": float(scale),
        "min_disparity_px": int(min_disp),
        "num_disparities_px": int(num_disp),
        "search_half_range_permille": float(search_half_range_permille),
        "search_limit_edges": search_limit_edges,
        "expected_side_no_data_px": int(border),
        "expected_side_no_data_permille": float(1000.0 * border / max(1.0, float(w))),
        "valid_pixels": valid_count,
        "valid_percent": float(valid_ratio),
        "texture_threshold": float(texture_thresh),
        "lr_consistency_threshold_px": 1.5,
        "disparity_percentiles_permille": pct,
        "low_edge_permille": float(low_edge),
        "high_edge_permille": float(high_edge),
        "deviation_permille": float(deviation_permille),
        "deviation_method": "percentile_1_confirmed_near",
        "near_confirmation": near_confirmation,
        "far_confirmation": far_confirmation,
        "endpoints": endpoints,
        "deviation_permille_0_5_99_5": float(deviation_permille_0_5_99_5),
        "deviation_permille_2_98": float(deviation_permille_2_98),
        "uncertain_reasons": uncertain_reasons,
        "warning_reasons": warning_reasons,
        "low_components": low_components,
        "high_components": high_components,
        # Compact arrays for visualization only; not written to JSON directly.
        "_analysis_gray": (gray_l, gray_r),
        "_left_preview": left_small,
        "_disp_permille": disp_permille,
        "_confidence_mask": confidence_mask,
        "_low_mask": low_mask,
        "_high_mask": high_mask,
    }

def json_safe_disparity_summary(result: dict) -> dict:
    """Strip preview arrays from a disparity result before persistence/reporting."""
    return {k: v for k, v in result.items() if not str(k).startswith("_")}


def render_pair_for_disparity_analysis_from_arrays(
    left: np.ndarray | None,
    right: np.ndarray | None,
    correction: dict | None,
    manual_offset_x: int = 0,
    manual_offset_y: int = 0,
    output_aspect: str = "maximum",
    crop_zoom: float = 1.0,
    crop_pan_x_permille: int = 0,
    crop_pan_y_permille: int = 0,
    input_aspect_ratio: float | None = None,
    return_aligned_shape: bool = False,
    *,
    geometry=None,
) -> (tuple[np.ndarray | None, np.ndarray | None] |
      tuple[np.ndarray | None, np.ndarray | None, tuple[int, int] | None]):
    """Render the corrected pair for dense Nah/Fern analysis.

    This mirrors the GUI single-image disparity path, but is deliberately
    standalone so batch workers can compute JSON-only Nah/Fern results without
    touching Tk widgets.  Floating-window masks are not applied here because
    near/far analysis must inspect the corrected image content before masking.
    The optional aligned shape lets automatic framing solve its final-width
    reserve without another full image warp.
    """
    if left is None or right is None:
        return (None, None, None) if return_aligned_shape else (None, None)

    if correction is not None or (geometry is not None and geometry.active):
        left, right = _warp_pair_symmetric_simple(left, right, correction, geometry=geometry)
    else:
        left, right, _changed = center_crop_to_common_size(left, right)

    aligned_shape = left.shape[:2]
    left, right, _changed = crop_shifted_pair_to_overlap(
        left,
        right,
        int(manual_offset_x),
        int(manual_offset_y),
    )

    if input_aspect_ratio is None:
        h, w = left.shape[:2]
        input_aspect_ratio = w / max(1, h)

    left, right, _changed = crop_pair_to_aspect_and_framing(
        left,
        right,
        output_aspect,
        float(crop_zoom),
        int(crop_pan_x_permille),
        int(crop_pan_y_permille),
        float(input_aspect_ratio),
    )
    return (left, right, aligned_shape) if return_aligned_shape else (left, right)

