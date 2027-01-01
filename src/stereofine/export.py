from __future__ import annotations

from dataclasses import dataclass, field
import math
import os
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from .photo_profiles import Photos, write_photo
from .anaglyph import make_anaglyph
from .color_profiles import promote_pair, transform_rgb
from .config import ANAGLYPH_JPEG_QUALITY, ANAGLYPH_TARGET_HEIGHT, CROSS_JPEG_QUALITY, SBS_JPEG_QUALITY
from .metadata import MetadataCopyResult, copy_metadata_without_preview_or_orientation
from .models import OutputMode


@dataclass
class ExportResult:
    sbs_path: Path | None = None
    anaglyph_path: Path | None = None
    cross_path: Path | None = None
    metadata_results: list[MetadataCopyResult] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def to_uint8_output(image: np.ndarray) -> np.ndarray:
    """Perform the intentional final conversion to 8-bit for JPEG output."""
    arr = np.asarray(image)
    if arr.dtype == np.uint8:
        return np.ascontiguousarray(arr)
    if arr.dtype == np.uint16:
        return ((arr.astype(np.uint32) + 128) // 257).astype(np.uint8)
    if np.issubdtype(arr.dtype, np.floating):
        # Color modules may work in normalized float. Keep this conversion explicit.
        if arr.size and float(np.nanmax(arr)) <= 1.00001:
            arr = arr * 255.0
        return np.clip(np.rint(arr), 0, 255).astype(np.uint8)
    raise TypeError(f"Nicht unterstützte Ausgabebittiefe: {arr.dtype}")


def resize_array_to_height(image: np.ndarray, target_height: int) -> np.ndarray:
    if target_height <= 0 or image.shape[0] <= target_height:
        return image
    ratio = target_height / image.shape[0]
    target_width = max(1, round(image.shape[1] * ratio))
    if image.dtype == np.uint16:
        import cv2
        return cv2.resize(image, (target_width, target_height), interpolation=cv2.INTER_LANCZOS4)
    pil = Image.fromarray(image, "RGB")
    return np.asarray(pil.resize((target_width, target_height), Image.Resampling.LANCZOS), dtype=np.uint8)


def _save_rgb_jpeg(image: np.ndarray, path: Path, *, quality: int) -> None:
    """Write a complete JPEG before atomically replacing an existing output."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            Image.fromarray(image, "RGB").save(
                handle,
                format="JPEG",
                quality=int(quality),
                subsampling=0,
                optimize=True,
            )
            handle.flush()
            os.fsync(handle.fileno())
        if not temp_path.is_file() or temp_path.stat().st_size <= 0:
            raise RuntimeError(f"Ausgabedatei wurde nicht korrekt geschrieben: {path}")
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)


def _save_rgb_tiff(image: np.ndarray, path: Path, icc_profile: bytes | None) -> None:
    import tifffile
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    temp = Path(name)
    try:
        os.close(fd)
        with temp.open('w+b') as handle:
            tifffile.imwrite(handle, image, photometric='rgb', compression='deflate',
                             metadata=None, iccprofile=icc_profile)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def deviation_filename_suffix(value: float | None) -> str:
    """Round measured total deviation to whole permille, at least three digits."""
    if value is None or not math.isfinite(value) or value < 0:
        return ""
    return f"_{math.floor(value + 0.5):03d}"


def save_pair_outputs(
    left: np.ndarray,
    right: np.ndarray,
    folder: Path,
    base_name: str,
    *,
    output_mode: OutputMode = "both",
    gray_anaglyph: bool = False,
    save_cross: bool = False,
    tiff_sbs: bool = False,
    sbs_suffix: str = "_sbs",
    icc_profile: bytes | None = None,
    metadata_source: Path | None = None,
    filename_deviation_permille: float | None = None,
    path_guard=None,
    output_owner=None,
    cancellation=None,
    photos: Photos | None = None,
) -> ExportResult:
    if left.shape != right.shape:
        raise ValueError(f"Halbbilder haben unterschiedliche Größen: {left.shape} != {right.shape}")
    if output_mode not in {"both", "sbs", "anaglyph"}:
        raise ValueError(f"Unbekannter Ausgabemodus: {output_mode}")

    from .output_naming import validate_sbs_suffix
    sbs_suffix = validate_sbs_suffix(sbs_suffix)
    result = ExportResult()
    output_stem = base_name + deviation_filename_suffix(filename_deviation_permille)
    legacy_tiff = tiff_sbs and photos is None
    if photos is None:
        photos = Photos(sbs="tif" if tiff_sbs else "jpg95", sbs_suffix=sbs_suffix)
    sbs, ana, cross = photos.paths(folder, output_stem, save_cross)
    if output_mode in {"both", "sbs"}:
        result.sbs_path = sbs
    result.cross_path = cross
    if output_mode in {"both", "anaglyph"}:
        result.anaglyph_path = ana
    if path_guard is not None:
        path_guard.claim((result.sbs_path, result.cross_path, result.anaglyph_path), output_owner)

    def check_cancelled():
        if cancellation is not None:
            cancellation.raise_if_cancelled()

    check_cancelled()
    left, right = promote_pair(left, right)
    def high(rgb):
        if rgb.dtype == np.uint8:
            return rgb.astype(np.uint16) * 257
        if rgb.dtype != np.uint16:
            raise ValueError("8/16 Bit RGB")
        return rgb

    def metadata(path, kind, *, srgb=True):
        if path.suffix == ".png":
            return
        meta = copy_metadata_without_preview_or_orientation(
            metadata_source, path, preserve_output_profile=True, output_srgb=srgb)
        result.metadata_results.append(meta)
        if meta.attempted and not meta.success:
            result.warnings.append(f"Metadaten {kind}: {meta.message}")

    def save(image, target, key):
        if key.startswith("jpg"):
            _save_rgb_jpeg(image, target, quality=int(key[3:]))
        else:
            write_photo(target, image, key)

    def stereo(first, second, path, key, kind):
        check_cancelled()
        if key in ("tif", "tif16", "png16"):
            convert = high if key.endswith("16") else to_uint8_output
            if not (legacy_tiff and kind == "SBS"):
                first, second = convert(first), convert(second)
            pair = np.concatenate((first, second), axis=1)
            if key == "png16":
                write_photo(path, pair, key, icc_profile)
            else:
                _save_rgb_tiff(pair, path, icc_profile)
            metadata(path, kind, srgb=not bool(icc_profile))
        else:
            pair = np.concatenate([to_uint8_output(transform_rgb(eye, icc_profile))
                                   for eye in (first, second)], axis=1)
            save(pair, path, key)
            metadata(path, kind)

    if result.sbs_path is not None:
        stereo(left, right, result.sbs_path, photos.sbs, "SBS")
    if result.cross_path is not None:
        stereo(right, left, result.cross_path, photos.cross, "Kreuzblick")
    if result.anaglyph_path is not None:
        check_cancelled()
        def convert_eye(eye):
            if photos.anaglyph.endswith("16"):
                return transform_rgb(high(eye), icc_profile)
            return to_uint8_output(transform_rgb(eye, icc_profile))
        anaglyph = make_anaglyph(convert_eye(left), convert_eye(right), gray=gray_anaglyph)
        anaglyph = resize_array_to_height(anaglyph, ANAGLYPH_TARGET_HEIGHT)
        check_cancelled()
        save(anaglyph, result.anaglyph_path, photos.anaglyph)
        metadata(result.anaglyph_path, "Anaglyph")

    return result

