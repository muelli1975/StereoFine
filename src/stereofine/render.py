from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from .exposure import apply_exposure_and_look

from .alignment import warp_pair_symmetric
from .color_transfer import COLOR_METHOD, SymmetricColorTransfer, apply_symmetric_color_transfer, fit_symmetric_color_transfer
from .browse_cache import image_cache_budget
from .config import CROP_ZOOM_LEVELS
from .geometry import (
    apply_floating_window_masks,
    apply_orientation,
    center_crop_to_common_size,
    crop_pair_to_aspect_and_framing,
    crop_shifted_pair_to_overlap,
    clamp_pair_offset,
)
from .inputs import LoadedStereoPair
from .state import PairState, reproducible_alignment_correction


@dataclass(frozen=True)
class RenderInfo:
    effective_offset_x_px: int
    effective_offset_y_px: int
    color_refit: bool
    color_applied: bool
    preview_base: Any = None
    aligned_shape: tuple[int, int] | None = None
    output_icc_profile: bytes | None = None
    input_aspect: float | None = None
    aligned_pair: Any = None


def _stable_digest(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _oriented_pair(loaded: LoadedStereoPair, state: PairState) -> tuple[np.ndarray, np.ndarray]:
    t = state.input_transform
    left = apply_orientation(loaded.left, t.left_orientation, t.left_mirror)
    right = apply_orientation(loaded.right, t.right_orientation, t.right_mirror)
    if t.swap_eyes:
        left, right = right, left
    left, right, _changed = center_crop_to_common_size(left, right)
    return np.ascontiguousarray(left), np.ascontiguousarray(right)


def _color_basis(state: PairState, left: np.ndarray, right: np.ndarray) -> dict[str, Any]:
    return {
        "sampling_version": 2,
        "input_transform": asdict(state.input_transform),
        "alignment_correction_sha256": _stable_digest(reproducible_alignment_correction(state.alignment.correction) or {}),
        "effective_offset_x_px": int(state.effective_offset_x_px),
        "effective_offset_y_px": int(state.effective_offset_y_px),
        "aspect": state.framing.aspect,
        "crop_zoom_index": int(state.framing.crop_zoom_index),
        "pan_x_permille": int(state.framing.pan_x_permille),
        "pan_y_permille": int(state.framing.pan_y_permille),
        "shape": [int(left.shape[0]), int(left.shape[1]), 3],
        "dtype": str(left.dtype),
        **({"geometry": state.geometry.to_dict()} if state.geometry.active else {}),
    }


def match_final_pair_color(left: np.ndarray, right: np.ndarray, state: PairState):
    """Apply the existing colour stage to an already prepared final crop."""
    color_refit = False
    basis = _color_basis(state, left, right)
    transfer: SymmetricColorTransfer | None = None
    if state.color.valid and state.color.method == COLOR_METHOD and state.color.basis == basis:
        try:
            transfer = SymmetricColorTransfer.from_dict(state.color.parameters)
        except Exception:
            transfer = None
    if transfer is None:
        transfer = fit_symmetric_color_transfer(left, right)
        state.color.method = transfer.method
        state.color.parameters = transfer.to_dict()
        state.color.basis = basis
        state.color.valid = True
        color_refit = True
    strength = max(0.0, min(1.0, float(state.color.strength)))
    state.color.strength = strength
    left, right = apply_symmetric_color_transfer(left, right, transfer, strength=strength)
    return left, right, color_refit


def render_final_pair(
    loaded: LoadedStereoPair,
    state: PairState,
    *,
    apply_color: bool = True,
    apply_floating_window: bool = True,
    preview_bounds: tuple[int, int] | None = None,
    aligned_pair=None,
    retain_aligned: bool = False,
    aligned_cache_workers: int = 1,
) -> tuple[np.ndarray, np.ndarray, RenderInfo]:
    """Render the current reproducible StereoFine pair from master data.

    Order is deliberate:
      input orientation -> manual and automatic geometry -> auto+manual x/y -> crop/framing
      -> optional symmetric color match -> optional floating-window masks.

    Color never feeds back into registration/disparity. Floating-window masks are
    last because they are presentation masks, not scene content.
    """

    if aligned_pair is None:
        left, right = _oriented_pair(loaded, state)
        # "Original" is the oriented source, before alignment/overlap.
        input_aspect = left.shape[1] / max(1, left.shape[0])
        left, right = warp_pair_symmetric(left, right, state.alignment.correction, geometry=state.geometry)
    else:
        left, right, input_aspect = aligned_pair
    # The current render always uses the full pair. Only a later reuse is
    # optional. Pending batch results each occupy one of the worker slots.
    aligned_pair = None
    if retain_aligned:
        limit = image_cache_budget() // max(1, aligned_cache_workers)
        if left.nbytes + right.nbytes <= limit:
            aligned_pair = (left, right, input_aspect)
    aligned_shape = left.shape[:2]
    preview_base = None
    if preview_bounds is not None:
        from .preview_render import build_aligned_preview_base
        preview_base = build_aligned_preview_base(left, right, original_aspect=input_aspect,
            max_width=preview_bounds[0], max_height=preview_bounds[1], icc_profile=loaded.icc_profile,
            state=state, source_token=id(loaded))

    # Store the accepted value, so reversing from an overlap limit moves at once.
    dx, dy = clamp_pair_offset(left, right, state.effective_offset_x_px, state.effective_offset_y_px)
    state.manual.delta_x_px = dx - state.auto_offset_x_px
    state.manual.delta_y_px = dy

    left, right, _changed = crop_shifted_pair_to_overlap(
        left,
        right,
        int(state.effective_offset_x_px),
        int(state.effective_offset_y_px),
    )

    zoom_index = max(0, min(len(CROP_ZOOM_LEVELS) - 1, int(state.framing.crop_zoom_index)))
    state.framing.crop_zoom_index = zoom_index
    left, right, _changed = crop_pair_to_aspect_and_framing(
        left,
        right,
        state.framing.aspect,
        CROP_ZOOM_LEVELS[zoom_index],
        int(state.framing.pan_x_permille),
        int(state.framing.pan_y_permille),
        input_aspect,
    )

    color_refit = False
    color_applied = False
    if apply_color and state.color.enabled:
        left, right, color_refit = match_final_pair_color(left, right, state)
        color_applied = True

    output_profile = loaded.icc_profile
    if apply_color and (state.exposure or (state.look.enabled and state.look.strength > 0)):
        from .color_profiles import transform_rgb
        # LUTs operate on display-referred sRGB, before presentation masks.
        left = transform_rgb(left, output_profile)
        right = transform_rgb(right, output_profile)
        left, right = apply_exposure_and_look(left, right, state.exposure, state.look)
        output_profile = None  # None is the established sRGB contract.

    if apply_floating_window:
        fw = state.floating_window.normalize()
        left, right = apply_floating_window_masks(
            left,
            right,
            fw.left_permille,
            fw.right_permille,
            fw.top_permille,
            fw.bottom_permille,
        )

    return left, right, RenderInfo(
        effective_offset_x_px=int(state.effective_offset_x_px),
        effective_offset_y_px=int(state.effective_offset_y_px),
        color_refit=color_refit,
        color_applied=color_applied,
        preview_base=preview_base,
        aligned_shape=aligned_shape,
        output_icc_profile=output_profile,
        input_aspect=input_aspect,
        aligned_pair=aligned_pair,
    )

