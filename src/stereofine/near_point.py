"""Photometrically confirm small, genuinely near regions independently of SGBM."""
from __future__ import annotations

import numpy as np


def verify_patch(left: np.ndarray, right: np.ndarray, x: int, y: int) -> dict | None:
    import cv2
    radius, vertical = 8, 2
    h, w = left.shape
    if not (radius + 1 <= x < w - radius - 1 and radius + vertical <= y < h - radius - vertical):
        return None
    patch = left[y-radius:y+radius+1, x-radius:x+radius+1]
    if float(patch.std()) < 6:
        return None
    scores = cv2.matchTemplate(right[y-radius-vertical:y+radius+vertical+1], patch, cv2.TM_CCOEFF_NORMED)
    _, peak, _, position = cv2.minMaxLoc(scores)
    if peak < .85:
        return None
    px, py = position
    other = scores.copy()
    other[max(0, py-1):py+2, max(0, px-3):px+4] = -1
    uniqueness = peak - float(other.max())
    if uniqueness < .05:
        return None
    subpixel = 0.0
    if 0 < px < scores.shape[1] - 1:
        lo, mid, hi = map(float, scores[py, px-1:px+2])
        curvature = lo - 2 * mid + hi
        if curvature < -1e-6:
            subpixel = float(np.clip(.5 * (lo - hi) / curvature, -.5, .5))
    rx, ry = px + radius, y - vertical + py
    if not (radius + vertical <= ry < h - radius - vertical):
        return None
    inverse = right[ry-radius:ry+radius+1, rx-radius:rx+radius+1]
    reverse = cv2.matchTemplate(left[ry-radius-vertical:ry+radius+vertical+1], inverse, cv2.TM_CCOEFF_NORMED)
    _, reverse_peak, _, back = cv2.minMaxLoc(reverse)
    if reverse_peak < .85 or np.hypot(back[0] + radius - x, ry - vertical + back[1] - y) > 1.0:
        return None
    # A reversible peak can still have an ambiguous alternative in the reverse strip.
    bx, by = back
    reverse[max(0, by-1):by+2, max(0, bx-3):bx+4] = -1
    if reverse_peak - float(reverse.max()) < .05:
        return None
    return {"x": int(x), "y": int(y), "disparity_px": float(x - rx - subpixel),
            "vertical_px": int(y - ry), "correlation": float(peak), "uniqueness": float(uniqueness)}


def supported_near_edge(points: list[dict], baseline_px: float, width: int) -> dict:
    """Require spatial corroboration of extreme values, rather than a maximum."""
    supported = []
    for index, point in enumerate(points):
        for other in points[:index] + points[index+1:]:
            distance = np.hypot(point["x"] - other["x"], point["y"] - other["y"])
            if 6 <= distance <= 64 and abs(point["disparity_px"] - other["disparity_px"]) <= 3:
                supported.append(point)
                break
    maximum = max((p["disparity_px"] for p in supported), default=None)
    edge = float(baseline_px)
    # Do not change a uniform/known-good plane for subpixel NCC/SGBM noise.
    # A confirmed, more extreme region receives half an analysis pixel of
    # measurement margin before the existing three-permille framing is applied.
    if maximum is not None and maximum > edge + .5:
        edge = maximum + .5
    return {"edge_permille": edge * 1000 / width, "supported_points": len(supported),
            "maximum_supported_px": maximum, "verified_points": points,
            "supported_matches": supported,
            "confirmed": maximum is not None and maximum >= baseline_px - 1.5,
            "unsupported_extreme": any(p["disparity_px"] > edge + .5 for p in points if p not in supported),
            "method": "percentile_99_plus_reciprocal_patch_support"}


def confirm_near_edge(left_gray: np.ndarray, right_gray: np.ndarray, disparity_px: np.ndarray,
                      confidence: np.ndarray, baseline_permille: float) -> dict:
    import cv2
    h, w = left_gray.shape
    values = disparity_px[confidence]
    threshold = float(np.percentile(values, 98))
    mask = (confidence & (disparity_px >= threshold)).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    regions = []
    for label in range(1, count):
        if stats[label, cv2.CC_STAT_AREA] < max(32, int(h * w * .00002)):
            continue
        ys, xs = np.where(labels == label)
        regions.append((float(np.percentile(disparity_px[ys, xs], 98)), ys, xs))
    regions.sort(key=lambda row: row[0], reverse=True)
    seeds = []

    def add_seed(x, y):
        if any((x-a)**2 + (y-b)**2 < 64 for a, b in seeds):
            return False
        seeds.append((int(x), int(y)))
        return True

    for _, ys, xs in regions[:12]:
        order = np.argsort(-disparity_px[ys, xs], kind="stable")
        added = 0
        for index in order:
            if add_seed(int(xs[index]), int(ys[index])):
                added += 1
                if added == 8:
                    break
    corners = cv2.goodFeaturesToTrack(left_gray, maxCorners=600, qualityLevel=.01, minDistance=8, blockSize=5)
    if corners is not None:
        corners = np.rint(corners[:, 0]).astype(int)
        for row in range(3):
            for col in range(3):
                cell = corners[(corners[:, 0] * 3 // w == col) & (corners[:, 1] * 3 // h == row)]
                # Cover holes/rims independently as well as the dense near tail.
                priority = sorted(cell.tolist(), key=lambda p: (bool(confidence[p[1], p[0]]),
                                                               -float(disparity_px[p[1], p[0]])))
                added = 0
                for x, y in priority:
                    if add_seed(x, y):
                        added += 1
                        if added == 8:
                            break
    verified = []
    for x, y in seeds:
        point = verify_patch(left_gray, right_gray, x, y)
        if point is not None:
            verified.append(point)
    # The very nearest surface may have only one good initial seed. Seek
    # corroboration around the strongest verified candidates and along the
    # physical rim instead of silently discarding that surface as an island.
    extremes = sorted(verified, key=lambda p: p["disparity_px"], reverse=True)[:6]
    for point in extremes:
        for dx, dy in ((-8, 0), (8, 0), (0, -8), (0, 8), (-8, 8), (8, 8), (-16, 0), (16, 0)):
            x, y = point["x"] + dx, point["y"] + dy
            if add_seed(x, y):
                corroboration = verify_patch(left_gray, right_gray, x, y)
                if corroboration is not None:
                    verified.append(corroboration)
    result = supported_near_edge(verified, baseline_permille * w / 1000, w)
    result.update(probed_points=len(seeds), baseline_percentile_permille=float(baseline_permille))
    return result


def _surface_match(left, right, x, y, rx, ry, expected):
    """Check a compact surface against the entire epipolar strip in both directions.

    Return the measured displacement and an ambiguity flag. The dense estimate
    can veto a different match but cannot force the search to prefer it.
    """
    import cv2
    h, w = left.shape
    if not (rx < x < w-rx-1 and ry+2 <= y < h-ry-2):
        return None, False
    patch = left[y-ry:y+ry+1, x-rx:x+rx+1]
    # Weak yet distinctive texture can survive here. A flat patch cannot.
    if patch.std() < 3 or np.diff(patch.astype(np.float32), axis=1).std() < 2:
        return None, False
    line = right[y-ry-2:y+ry+3]
    scores = cv2.matchTemplate(line, patch, cv2.TM_CCOEFF_NORMED)
    predicted = round(x-expected)-rx
    if not 1 <= predicted < scores.shape[1]-1:
        return None, False
    local = float(scores[1:4, predicted-1:predicted+2].max())
    if local < .94:
        return None, False
    _, peak, _, (px, py) = cv2.minMaxLoc(scores)
    shift = x-px-rx
    if abs(shift-expected) > 1 or abs(py-2) > 1:
        # A stronger match elsewhere supplies no evidence for the proposed
        # surface. Only a near-tie at the expected location is ambiguous.
        return None, peak-local < .001
    scores[max(0, py-1):py+2, max(0, px-2):px+3] = -1
    gap = peak-float(scores.max())
    if gap < .10:
        return None, True
    iy = y+py-2
    if not ry+2 <= iy < h-ry-2:
        return None, False
    inverse = line[py:py+2*ry+1, px:px+2*rx+1]
    reverse = cv2.matchTemplate(left[iy-ry-2:iy+ry+3], inverse, cv2.TM_CCOEFF_NORMED)
    _, best, _, (bx, by) = cv2.minMaxLoc(reverse)
    if best < .94 or abs(bx+rx-x) > 1 or abs(iy+by-2-y) > 1:
        return None, False
    reverse[max(0, by-1):by+2, max(0, bx-2):bx+3] = -1
    if best-float(reverse.max()) < .10:
        return None, True
    return dict(x=int(x), y=int(y), disparity_px=float(shift), correlation=float(peak),
                uniqueness=gap, vertical_px=int(2-py)), False


def _surface_points(mask):
    """Sample separated interior points. Keep the patch narrow across thin objects."""
    import cv2
    h, w = mask.shape
    distance = cv2.distanceTransform(np.pad(mask.astype(np.uint8), 1), cv2.DIST_C, 3)[1:-1, 1:-1]
    for _ in range(6):
        _, depth, _, (x, y) = cv2.minMaxLoc(distance)
        if depth < 2:
            break
        distance[max(0, y-6):y+7, max(0, x-6):x+7] = 0
        radius = max(2, min(8, int(depth)-1))
        yield x, y, max(radius, 5 if w > 2*h else 2), max(radius, 5 if h > 2*w else 2)


def audit_nearer_surfaces(left, right, disparity, reciprocal, baseline, native_left, native_right):
    """Audit nearer regions even when the dominant surface was confirmed.

    Only this audit sees reciprocal matches before texture filtering. The
    percentile population and the existing 17x17 and 41x41 checks stay intact.
    """
    import cv2
    from .disparity import _rgb_to_luma_uint8
    h, w = disparity.shape
    edge = baseline['edge_permille'] * w / 1000
    candidate = reciprocal & (disparity > edge + max(2., w*.002))
    if np.count_nonzero(candidate) < 64:
        return baseline, False
    _, labels, stats, _ = cv2.connectedComponentsWithStats(candidate.astype(np.uint8), connectivity=8)
    hits = []
    unresolved = -np.inf
    scale = native_left.shape[1]/w
    for label in np.argsort(-stats[1:, 4])[:12]+1:
        x0, y0, sw, sh, area = map(int, stats[label])
        if area < 16:
            break
        if min(sw, sh) < 3:
            continue
        box = np.s_[y0:y0+sh, x0:x0+sw]
        region = labels[box] == label
        q1, median, q3 = np.percentile(disparity[box][region], (25, 50, 75))
        if q3-q1 > 1:
            continue
        region &= np.abs(disparity[box]-median) <= 1
        points = []
        ambiguous = 0
        for u, v, rx, ry in _surface_points(region):
            x, y = x0+u, y0+v
            # Confirm once at the best available resolution. After resizing a
            # half-pixel displacement may fail an integer correlation peak.
            if scale <= 1:
                point, unclear = _surface_match(left, right, x, y, rx, ry, median)
            else:
                nx = round((x+.5)*scale-.5)
                ny = round((y+.5)*native_left.shape[0]/h-.5)
                nrx, nry = (max(2, min(20, round((r-1)*scale))) for r in (rx, ry))
                start = ny-nry-3
                if start < 0:
                    continue
                rows = slice(start, ny+nry+4)
                point, unclear = _surface_match(_rgb_to_luma_uint8(native_left[rows]),
                                                _rgb_to_luma_uint8(native_right[rows]),
                                                nx, ny-start, nrx, nry, median*scale)
                if point is not None:
                    point.update(x=x, y=y, disparity_px=point['disparity_px']/scale)
            if unclear:
                ambiguous += 1
            elif point is not None:
                points.append(point)
        hits.extend(points)
        if len(points) < 2 and ambiguous + len(points) >= 2:
            unresolved = max(unresolved, median)
    # A thin surface can split into islands. Require the same spatial and
    # disparity agreement across their measured points, without filling holes.
    hits = supported_near_edge(hits, edge, w)['supported_matches']
    if not hits:
        return baseline, unresolved > edge
    result = supported_near_edge(baseline['verified_points'] + hits, edge, w)
    result = dict(baseline, **result)
    result['method'] = 'reciprocal_surface_confirmation'
    return result, unresolved > result['edge_permille']*w/1000
