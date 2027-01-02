from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

import numpy as np

from .alignment import analyze_pair_features, warp_pair_symmetric
from .disparity_review import needs_disparity_review
from .config import (
    ALIGNMENT_ANALYSIS_MAX_WIDTH,
    AUTO_NEAR_WINDOW_BACK_PERMILLE,
    CROP_ZOOM_LEVELS,
    DISPARITY_ANALYSIS_MAX_WIDTH,
)
from .disparity import (
    analyze_horizontal_disparity,
    json_safe_disparity_summary,
    render_pair_for_disparity_analysis_from_arrays,
)
from .framing import AutoNearGeometry, compute_auto_near_framing
from .geometry import apply_orientation, center_crop_to_common_size
from .manual_geometry import GeometryAdjustment
from .inputs import LoadedStereoPair, master_to_uint8
from .models import AnalysisRecord, SourceStamp
from .preferences import inherit_missing_preferences, with_series_input
from .preview_render import build_preview_base_from_oriented_pair, render_preview_from_base
from .sidecar import SidecarLoadResult, SidecarStatus, load_sidecar, save_sidecar, source_stamp_to_dict
from .sources import StereoSource, SourceDirectoryIndex, build_source_stamp, load_source, validate_source_files, validate_source_names
from .state import AlignmentState, DisparityState, PairState, reproducible_alignment_correction
from .worker import CancellationToken


@dataclass(frozen=True)
class ProcessingDefaults:
    """GUI/session defaults for settings that a source does not provide."""

    left_orientation: str = "0"
    right_orientation: str = "0"
    left_mirror: bool = False
    right_mirror: bool = False
    swap_eyes: bool = False
    aspect: str = "original"
    color_enabled: bool = True
    look_enabled: bool = False
    look_preset_id: str = ""
    look_path: str = ""
    look_strength: float = 1.0


@dataclass(frozen=True)
class ProcessingOptions:
    analysis_method: str = "AKAZE"
    force_alignment: bool = False
    force_disparity: bool = False
    save_sidecar: bool = True
    keep_loaded_pair: bool = False
    preview_max_width: int | None = None
    preview_max_height: int | None = None
    defaults: ProcessingDefaults = ProcessingDefaults()
    # Explicit single-image Start: fresh automatic geometry and near framing
    # for the selected crop, without carrying manual x/y nudges into the result.
    restart_alignment: bool = False
    # A single-image save must reproduce the source currently shown in the GUI.
    expected_source_stamp: SourceStamp | None = None
    read_series_input: bool = True
    parallel_features: bool = False
    geometry: GeometryAdjustment | None = None
    reset_manual_edits: bool = False
    aligned_cache_workers: int = 1


@dataclass
class ProcessedSource:
    source: StereoSource
    source_stamp: SourceStamp
    state: PairState
    sidecar_status: SidecarStatus
    alignment_from_cache: bool
    disparity_from_cache: bool
    loaded_pair: LoadedStereoPair | None = None
    preview_pair: tuple[np.ndarray, np.ndarray] | None = None
    messages: list[str] = field(default_factory=list)
    aligned_pair: tuple[np.ndarray, np.ndarray, float] | None = None

    @property
    def analysis_record(self) -> AnalysisRecord:
        d = self.state.disparity
        near_position, far_position = self.state.current_scene_positions_permille()
        status, traffic = d.displayed_classification
        correction = self.state.alignment.correction or {}
        trapez = correction.get("trapez_apply") or {}
        vergence_applied = None
        vergence_v = None
        vergence_h = None
        if bool(trapez.get("enabled", False)):
            value = trapez.get("max_relative_y_correction_px_fullres")
            if value is not None:
                vergence_applied = float(value)
        elif bool(correction.get("vergence_ready", False)):
            if correction.get("vergence_v_px") is not None:
                vergence_v = float(correction.get("vergence_v_px"))
            if correction.get("vergence_h_px") is not None:
                vergence_h = float(correction.get("vergence_h_px"))
        return AnalysisRecord(
            source_name=self.source.display_name,
            model=self.state.alignment.model,
            matches=self.state.alignment.matches,
            inliers=self.state.alignment.inliers,
            vertical_error_mean_px=self.state.alignment.vertical_error_mean_px,
            near_permille=near_position,
            far_permille=far_position,
            total_permille=d.total_permille,
            traffic=traffic,
            favorite=bool(self.state.favorite),
            status=status,
            notes="; ".join(self.messages + list(self.state.disparity.uncertain_reasons) + list(self.state.disparity.warning_reasons)),
            rotation_deg=correction.get("rotation_deg"),
            vergence_applied_px=vergence_applied,
            vergence_v_px=vergence_v,
            vergence_h_px=vergence_h,
            uncertain=d.needs_review,
            alignment_needs_review=self.state.alignment.needs_review,
        )


@dataclass(frozen=True)
class BatchProgress:
    index: int
    total: int
    source_name: str
    stage: str
    preview_rgb: np.ndarray | None = None
    state: PairState | None = None


@dataclass
class BatchAnalysisResult:
    processed: list[ProcessedSource] = field(default_factory=list)
    failed: list[tuple[StereoSource, str]] = field(default_factory=list)

    @property
    def records(self) -> list[AnalysisRecord]:
        return [item.analysis_record for item in self.processed]


class _NullCancellationToken:
    def raise_if_cancelled(self) -> None:
        return None


def _stable_digest(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _alignment_basis(state: PairState, method: str) -> dict[str, Any]:
    return {
        "input_transform": asdict(state.input_transform),
        "method": str(method).upper(),
        "max_width": int(ALIGNMENT_ANALYSIS_MAX_WIDTH),
        **({"geometry": state.geometry.to_dict()} if state.geometry.active else {}),
    }


def _disparity_basis(state: PairState) -> dict[str, Any]:
    return {
        "input_transform": asdict(state.input_transform),
        "alignment_correction_sha256": _stable_digest(reproducible_alignment_correction(state.alignment.correction) or {}),
        "aspect": state.framing.aspect,
        "crop_zoom_index": int(state.framing.crop_zoom_index),
        "pan_x_permille": int(state.framing.pan_x_permille),
        "pan_y_permille": int(state.framing.pan_y_permille),
        "max_width": int(DISPARITY_ANALYSIS_MAX_WIDTH),
        **({"geometry": state.geometry.to_dict()} if state.geometry.active else {}),
    }


def _oriented_master_pair(loaded: LoadedStereoPair, state: PairState) -> tuple[np.ndarray, np.ndarray]:
    t = state.input_transform
    left = apply_orientation(loaded.left, t.left_orientation, t.left_mirror)
    right = apply_orientation(loaded.right, t.right_orientation, t.right_mirror)
    if t.swap_eyes:
        left, right = right, left
    left, right, _changed = center_crop_to_common_size(left, right)
    return np.ascontiguousarray(left), np.ascontiguousarray(right)


def _state_from_sidecar(load_result: SidecarLoadResult) -> PairState:
    if load_result.document is None:
        return PairState()
    if load_result.status == SidecarStatus.VALID:
        return PairState.from_sidecar(load_result.document)
    # Stale/invalid sidecars must never silently leak edits into a different or
    # changed source.  The file remains untouched until a successful new save.
    return PairState()


def _apply_processing_defaults(state: PairState, defaults: ProcessingDefaults) -> None:
    state.input_transform.left_orientation = defaults.left_orientation
    state.input_transform.right_orientation = defaults.right_orientation
    state.input_transform.left_mirror = defaults.left_mirror
    state.input_transform.right_mirror = defaults.right_mirror
    state.input_transform.swap_eyes = defaults.swap_eyes
    state.framing.aspect = defaults.aspect
    state.color.enabled = defaults.color_enabled
    state.color.strength = 1.0
    from .state import LookState
    state.look = LookState(defaults.look_enabled, defaults.look_preset_id,
                           defaults.look_path, defaults.look_strength).normalize()


def _store_alignment_result(state: PairState, result: dict[str, Any], basis: dict[str, Any]) -> None:
    state.alignment = AlignmentState(
        method=str(result.get("method") or state.alignment.method or "AKAZE"),
        model=result.get("model"),
        matches=int(result["matches"]) if result.get("matches") is not None else None,
        inliers=int(result["inliers"]) if result.get("inliers") is not None else None,
        coverage_percent=float(result["coverage_percent"]) if result.get("coverage_percent") is not None else None,
        vertical_error_mean_px=float(result["residual_vertical_mean"]) if result.get("residual_vertical_mean") is not None else None,
        vertical_error_median_px=float(result["residual_vertical_median"]) if result.get("residual_vertical_median") is not None else None,
        vertical_error_p90_px=float(result["residual_vertical_p90"]) if result.get("residual_vertical_p90") is not None else None,
        vertical_error_p95_px=float(result["residual_vertical_p95"]) if result.get("residual_vertical_p95") is not None else None,
        vertical_error_max_px=float(result["residual_vertical_max"]) if result.get("residual_vertical_max") is not None else None,
        needs_review=bool(result.get("alignment_needs_review")),
        correction=result.get("correction"),
        basis=dict(basis),
        valid=True,
    )


def _store_disparity_result(
    state: PairState,
    result: dict[str, Any],
    *,
    basis: dict[str, Any],
    base_width_px: int,
    update_framing: bool = True,
    framing_geometry: AutoNearGeometry | None = None,
) -> None:
    summary = json_safe_disparity_summary(result)
    ready = bool(result.get("ready"))
    low = result.get("low_edge_permille")
    high = result.get("high_edge_permille")
    total = result.get("deviation_permille")
    uncertain_reasons = list(result.get("uncertain_reasons") or [])
    warning_reasons = list(result.get("warning_reasons") or [])
    valid = ready and low is not None and high is not None and total is not None

    state.disparity = DisparityState(
        low_edge_permille=float(low) if low is not None else None,
        high_edge_permille=float(high) if high is not None else None,
        total_permille=float(total) if total is not None else None,
        method=result.get('deviation_method'),
        measurement_scope=(result.get('range_recovery') or {}).get('scope', 'robust_estimate'),
        uncertain=bool(uncertain_reasons) or str(result.get("status")) == "uncertain",
        uncertain_reasons=uncertain_reasons,
        warning_reasons=warning_reasons,
        traffic=str(result.get("traffic") or "gray"),
        status=str(result.get("status") or ("ok" if valid else "uncertain")),
        basis=dict(basis),
        reference_width_px=int(base_width_px) if basis.get("rendered_pair") else None,
        valid=bool(valid),
        stale=False,
        diagnostics=summary,
        endpoints=dict(result.get("endpoints") or {}),
        review_required=needs_disparity_review(result) if valid else None,
    )

    if not update_framing:
        return

    near = compute_auto_near_framing(
        high_edge_permille=state.disparity.high_edge_permille,
        base_width_px=int(base_width_px),
        ready=ready,
        uncertain=state.disparity.uncertain,
        back_permille=state.framing.auto_near_back_permille,
        geometry=framing_geometry,
    )
    state.framing.auto_near_offset_x_px = near.offset_x_px
    state.framing.auto_near_shift_permille = near.shift_permille
    state.framing.auto_near_base_width_px = near.base_width_px
    state.framing.auto_near_status = near.status


def current_disparity_basis(state: PairState) -> dict[str, Any]:
    """Identify the exact visible crop, excluding color and presentation masks."""
    return {**_disparity_basis(state), "rendered_pair": True,
            "offset_x_px": state.effective_offset_x_px,
            "offset_y_px": state.effective_offset_y_px}


def disparity_basis_matches(left: dict[str, Any], right: dict[str, Any]) -> bool:
    """Reuse a measured crop across manual nudges, retaining its reference shift."""
    if left.get("rendered_pair") and right.get("rendered_pair"):
        ignored = {"offset_x_px", "offset_y_px"}
        return ({key: value for key, value in left.items() if key not in ignored}
                == {key: value for key, value in right.items() if key not in ignored})
    return left == right


def refresh_current_disparity(loaded: LoadedStereoPair, state: PairState, *, cancellation=None,
                              aligned_pair=None, retain_aligned=False, parallel=False,
                              aligned_cache_workers=1):
    """Measure the final crop without changing registration or window framing."""
    from .render import render_final_pair
    token = cancellation or _NullCancellationToken()
    token.raise_if_cancelled()
    left, right, info = render_final_pair(loaded, state, apply_color=False, apply_floating_window=False,
                                          aligned_pair=aligned_pair, retain_aligned=retain_aligned,
                                          aligned_cache_workers=aligned_cache_workers)
    token.raise_if_cancelled()
    left, right = master_to_uint8(left), master_to_uint8(right)
    result = analyze_horizontal_disparity(left, right, DISPARITY_ANALYSIS_MAX_WIDTH,
                                          **({"parallel": True} if parallel else {}))
    from .endpoints import to_master
    result['endpoints'] = to_master(result.get('endpoints') or {}, state,
                                    info.aligned_shape, info.input_aspect)
    token.raise_if_cancelled()
    _store_disparity_result(state, result, basis=current_disparity_basis(state),
                            base_width_px=left.shape[1], update_framing=False)
    return info.aligned_pair if retain_aligned else None


def _alignment_cache_usable(
    load_result: SidecarLoadResult,
    state: PairState,
    basis: dict[str, Any],
    options: ProcessingOptions,
) -> bool:
    if options.force_alignment or options.restart_alignment or options.geometry is not None:
        return False
    return (
        load_result.alignment_cache_valid
        and state.alignment.valid
        and state.alignment.correction is not None
        and state.alignment.basis == basis
    )


def _disparity_cache_usable(
    load_result: SidecarLoadResult,
    state: PairState,
    basis: dict[str, Any],
    options: ProcessingOptions,
    *,
    alignment_recomputed: bool,
) -> bool:
    if options.force_disparity or alignment_recomputed:
        return False
    return (
        load_result.disparity_cache_valid
        and state.disparity.valid
        and not state.disparity.stale
        and disparity_basis_matches(state.disparity.basis, basis)
    )


def process_source(
    source: StereoSource,
    options: ProcessingOptions = ProcessingOptions(),
    *,
    cancellation: CancellationToken | None = None,
    directory_index: SourceDirectoryIndex | None = None,
    decoded: tuple[LoadedStereoPair, SourceStamp] | None = None,
) -> ProcessedSource:
    """Load/analyse one source using the same GUI-independent 1.0 core.

    This is intentionally the shared primitive for single-image work, batch
    analysis and later batch export.  It never touches Tk/CustomTkinter.
    """

    token = cancellation or _NullCancellationToken()
    token.raise_if_cancelled()
    if decoded is not None and build_source_stamp(source, decoded[0]) == decoded[1]:
        validate_source_files(source, directory_index)
        loaded, source_stamp = decoded
    else:
        loaded = (load_source(source) if directory_index is None else
                  load_source(source, directory_index=directory_index))
        source_stamp = build_source_stamp(source, loaded)
    token.raise_if_cancelled()
    if options.expected_source_stamp is not None and source_stamp != options.expected_source_stamp:
        raise ValueError("Die Quelldatei wurde seit dem Laden verändert. Bitte das Bild erneut öffnen, bevor es gespeichert wird.")
    load_result = load_sidecar(source.sidecar_path, expected_source=source_stamp)
    state = _state_from_sidecar(load_result)
    defaults = with_series_input(options.defaults, source) if options.read_series_input else options.defaults
    if load_result.document is not None and load_result.status == SidecarStatus.VALID:
        inherit_missing_preferences(state, defaults, load_result.document)
    else:
        _apply_processing_defaults(state, defaults)
    # Pipeline mismatches invalidate only the affected calculated cache.  User
    # intent (favorite, manual framing, floating window, color enabled flag) is
    # retained.
    if not load_result.color_cache_valid:
        state.color.valid = False
    if options.reset_manual_edits:
        state.reset_manual_to_auto()
    if options.geometry is not None:
        state.geometry = options.geometry
    if options.restart_alignment or options.geometry is not None:
        # Modify only the worker's local state. A failed/cancelled run must not
        # erase the saved edits or replace the currently displayed session.
        state.manual.reset()
        state.framing.auto_near_back_permille = AUTO_NEAR_WINDOW_BACK_PERMILLE
        state.framing.clear_auto_near(status="stale")
        state.color.valid = False
    messages: list[str] = []
    if load_result.message:
        messages.append(load_result.message)

    # The requested method is a processing choice.  A sidecar produced with a
    # different method is re-analysed rather than silently overriding the UI.
    method = str(options.analysis_method or state.alignment.method or "AKAZE").upper()
    state.alignment.method = method

    proxies = None

    def analysis_proxies() -> tuple[np.ndarray, np.ndarray]:
        nonlocal proxies
        if proxies is None:
            left, right = _oriented_master_pair(loaded, state)
            proxies = master_to_uint8(left), master_to_uint8(right)
        return proxies

    alignment_basis = _alignment_basis(state, method)
    alignment_from_cache = _alignment_cache_usable(load_result, state, alignment_basis, options)
    if not alignment_from_cache:
        token.raise_if_cancelled()
        detect_options = {'parallel_detection': True} if options.parallel_features else {}
        if state.geometry.active:
            detect_options['geometry'] = state.geometry
        result = analyze_pair_features(*analysis_proxies(), method, ALIGNMENT_ANALYSIS_MAX_WIDTH,
                                       **detect_options)
        token.raise_if_cancelled()
        _store_alignment_result(state, result, alignment_basis)

    # Only a measurement of the finished crop can be reused as the displayed
    # result. Legacy pre-framing measurements must be refreshed once, while
    # retaining their saved automatic framing and all explicit user edits.
    disparity_basis = current_disparity_basis(state)
    disparity_from_cache = _disparity_cache_usable(
        load_result,
        state,
        disparity_basis,
        options,
        alignment_recomputed=not alignment_from_cache,
    )
    aligned_pair = None
    if (not disparity_from_cache and alignment_from_cache
            and "disparity" not in load_result.pipeline_mismatches
            and state.framing.auto_near_offset_x_px is not None):
        # Saving a crop must use the same framing as the interactive preview.
        aligned_pair = refresh_current_disparity(
            loaded, state, cancellation=token, retain_aligned=options.keep_loaded_pair,
            aligned_cache_workers=options.aligned_cache_workers, parallel=options.parallel_features)
    elif not disparity_from_cache:
        token.raise_if_cancelled()
        zoom_index = max(0, min(len(CROP_ZOOM_LEVELS) - 1, int(state.framing.crop_zoom_index)))
        state.framing.crop_zoom_index = zoom_index
        left_proxy, right_proxy = analysis_proxies()
        input_aspect = left_proxy.shape[1] / max(1, left_proxy.shape[0])
        # Warp once before either crop. A 16-bit master must still be warped
        # at full precision for the final measurement and display.
        aligned = warp_pair_symmetric(left_proxy, right_proxy, state.alignment.correction,
                                      geometry=state.geometry)
        if loaded.left.dtype == loaded.right.dtype == np.uint8:
            aligned_pair = (*aligned, input_aspect)
        dleft, dright, aligned_shape = render_pair_for_disparity_analysis_from_arrays(
            *aligned, None,
            # Automatic near framing is a baseline calculation. User x/y
            # nudges are deliberately not part of the automatic analysis.
            manual_offset_x=0,
            manual_offset_y=0,
            output_aspect=state.framing.aspect,
            crop_zoom=CROP_ZOOM_LEVELS[zoom_index],
            crop_pan_x_permille=state.framing.pan_x_permille,
            crop_pan_y_permille=state.framing.pan_y_permille,
            input_aspect_ratio=input_aspect,
            return_aligned_shape=True,
        )
        del aligned
        if dleft is None or dright is None:
            result = {"ready": False, "status": "error", "message": "Kein vollständiges Bildpaar für Deviation-Analyse."}
            base_width = 0
        else:
            base_width = int(dleft.shape[1])
            result = analyze_horizontal_disparity(dleft, dright, DISPARITY_ANALYSIS_MAX_WIDTH,
                                                  **({"parallel": True} if options.parallel_features else {}))
        token.raise_if_cancelled()
        geometry = (AutoNearGeometry(aligned_shape, state.framing.aspect,
                                    CROP_ZOOM_LEVELS[zoom_index], input_aspect)
                    if aligned_shape is not None else None)
        _store_disparity_result(state, result, basis=_disparity_basis(state),
                                base_width_px=base_width, framing_geometry=geometry)
        # The baseline above places the stereo window. Its overlap can change
        # both the content and the width of the selected aspect/crop. Measure
        # that finished pair once, without feeding the result back into framing.
        del result, dleft, dright
        aligned_pair = refresh_current_disparity(
            loaded, state, cancellation=token, aligned_pair=aligned_pair,
            retain_aligned=options.keep_loaded_pair, aligned_cache_workers=options.aligned_cache_workers,
            parallel=options.parallel_features)

    preview_pair: tuple[np.ndarray, np.ndarray] | None = None
    if options.preview_max_width and options.preview_max_height:
        token.raise_if_cancelled()
        base = build_preview_base_from_oriented_pair(
            *analysis_proxies(),
            state,
            max_width=max(1, int(options.preview_max_width)),
            max_height=max(1, int(options.preview_max_height)),
            apply_color=False,
            icc_profile=loaded.icc_profile,
        )
        preview = render_preview_from_base(
            base,
            state,
            apply_color=True,
            apply_floating_window=True,
        )
        preview_pair = (preview.left, preview.right)

    if options.save_sidecar:
        token.raise_if_cancelled()
        document = state.to_sidecar(source=source_stamp_to_dict(source_stamp))
        save_sidecar(source.sidecar_path, document)

    return ProcessedSource(
        source=source,
        source_stamp=source_stamp,
        state=state,
        sidecar_status=load_result.status,
        alignment_from_cache=alignment_from_cache,
        disparity_from_cache=disparity_from_cache,
        loaded_pair=loaded if options.keep_loaded_pair else None,
        preview_pair=preview_pair,
        aligned_pair=aligned_pair,
        messages=messages,
    )


def process_batch_analysis(
    sources: Iterable[StereoSource],
    options: ProcessingOptions = ProcessingOptions(),
    *,
    cancellation: CancellationToken | None = None,
    progress: Callable[[BatchProgress], None] | None = None,
) -> BatchAnalysisResult:
    """Run the shared core over a folder without writing image outputs."""

    token = cancellation or _NullCancellationToken()
    source_list = list(sources)
    validate_source_names(source_list, check_outputs=False)
    result = BatchAnalysisResult()
    total = len(source_list)
    for index, source in enumerate(source_list, start=1):
        token.raise_if_cancelled()
        if progress:
            progress(BatchProgress(index, total, source.display_name, "analysis"))
        try:
            item = process_source(source, options, cancellation=token)  # type: ignore[arg-type]
            result.processed.append(item)
        except Exception as exc:
            result.failed.append((source, str(exc)))
    token.raise_if_cancelled()
    return result

