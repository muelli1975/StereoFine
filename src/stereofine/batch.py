from __future__ import annotations

from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
import os
from pathlib import Path
import sys
from threading import Lock, local
from typing import Callable, Iterable

import numpy as np

from .anaglyph import make_anaglyph
from .config import ANALYSIS_REPORT_FILENAME
from .export import ExportResult, save_pair_outputs
from .models import AnalysisRecord
from .photo_profiles import Photos
from .output_naming import validate_sbs_suffix
from .output_paths import OutputPathGuard
from .preferences import with_series_input
from .processing import BatchProgress, ProcessedSource, ProcessingOptions, process_source
from .render import render_final_pair
from .reports import write_analysis_report
from .sidecar import save_sidecar, source_stamp_to_dict
from .sources import StereoSource, SourceDirectoryIndex, validate_source_names
from .worker import CancellationToken, JobCancelled

BATCH_PREVIEW_MAX_WIDTH = 960
BATCH_PREVIEW_MAX_HEIGHT = 640


def _available_memory():
    if sys.platform == 'win32':
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [('size', ctypes.c_uint32), ('load', ctypes.c_uint32),
                        ('total', ctypes.c_uint64), ('available', ctypes.c_uint64),
                        ('other', ctypes.c_uint64 * 5)]

        status = MemoryStatus()
        status.size = ctypes.sizeof(status)
        return status.available if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None
    try:
        return os.sysconf('SC_AVPHYS_PAGES') * os.sysconf('SC_PAGE_SIZE')
    except (AttributeError, OSError, ValueError):
        return None


def batch_worker_count(loaded):
    cpus = len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else (os.cpu_count() or 1)
    limit = min(4, cpus) if sys.platform == 'win32' else min(3, max(1, cpus // 2))
    available = _available_memory()
    if not available or available < 2 * 1024 ** 3:
        return 1
    pair_bytes = loaded.left.nbytes + loaded.right.nbytes
    per_worker = max(640 * 1024 ** 2, pair_bytes * 9)
    return max(1, min(limit, available // (2 * per_worker)))


@dataclass(frozen=True)
class BatchActivity:
    total: int
    active: int = 0
    finished: int = 0


@dataclass(frozen=True)
class BatchRunOptions:
    processing: ProcessingOptions = ProcessingOptions()
    analysis_only: bool = False
    favorites_only: bool = False
    output_folder: Path | None = None
    gray_anaglyph: bool = False
    save_cross: bool = False
    tiff_sbs: bool = False
    preview_mode: str = "Farbig"
    report_path: Path | None = None
    language: str = "de"
    append_deviation_to_filename: bool = False
    save_anaglyph: bool = True
    sbs_suffix: str = "_sbs"
    analysis_workers: int = 1
    photos: Photos | None = None


@dataclass
class BatchRunItem:
    processed: ProcessedSource
    export: ExportResult | None = None
    export_skipped_reason: str | None = None


@dataclass
class BatchRunResult:
    items: list[BatchRunItem] = field(default_factory=list)
    failed: list[tuple[StereoSource, str]] = field(default_factory=list)
    report_path: Path | None = None
    language: str = "de"

    @property
    def exported_count(self) -> int:
        return sum(1 for item in self.items if item.export is not None)

    @property
    def skipped_export_count(self) -> int:
        return sum(1 for item in self.items if item.export is None and item.export_skipped_reason is not None)

    @property
    def warnings(self) -> list[tuple[StereoSource, str]]:
        result: list[tuple[StereoSource, str]] = []
        for item in self.items:
            if item.export is None:
                continue
            for warning in item.export.warnings:
                result.append((item.processed.source, warning))
        return result


def _error_record(source: StereoSource, message: str) -> AnalysisRecord:
    return AnalysisRecord(
        source_name=source.display_name,
        model=None,
        matches=None,
        inliers=None,
        vertical_error_mean_px=None,
        near_permille=None,
        far_permille=None,
        total_permille=None,
        traffic="–",
        favorite=False,
        status="error",
        notes=message,
    )


def _export_preview(left, right, profile):
    """Reuse the finished master render and curves, without a second warp/fit."""
    import cv2
    from .color_profiles import transform_rgb
    from .inputs import master_to_uint8
    scale=min(1., BATCH_PREVIEW_MAX_WIDTH / left.shape[1], BATCH_PREVIEW_MAX_HEIGHT / left.shape[0])
    size=(max(1,round(left.shape[1]*scale)),max(1,round(left.shape[0]*scale)))
    return tuple(master_to_uint8(transform_rgb(cv2.resize(image,size,interpolation=cv2.INTER_AREA),profile))
                 for image in (left,right))


def run_batch(
    sources: Iterable[StereoSource],
    options: BatchRunOptions = BatchRunOptions(),
    *,
    cancellation: CancellationToken | None = None,
    progress: Callable[[BatchProgress], None] | None = None,
    activity: Callable[[BatchActivity], None] | None = None,
) -> BatchRunResult:
    """Analyse and optionally export a complete source set.

    Every source goes through ``process_source`` first.  Therefore analysis-only,
    normal batch and favorites-only batch all share the identical alignment,
    disparity, automatic 3‰ framing and sidecar reuse logic.
    """

    source_list = list(sources)
    workers = max(1, min(4, options.analysis_workers, len(source_list)))
    if workers == 1 or len(set(source_list)) != len(source_list):
        return _run_batch(source_list, options, cancellation, progress, activity, None, 1)
    pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="StereoFine-analysis")
    try:
        return _run_batch(source_list, options, cancellation, progress, activity, pool, workers)
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def _run_batch(source_list, options, cancellation, progress, activity, pool, workers):
    if not options.analysis_only:
        validate_sbs_suffix(options.sbs_suffix)
    validate_source_names(source_list, check_outputs=not options.analysis_only)
    total = len(source_list)
    result = BatchRunResult(language=options.language)
    records: list[AnalysisRecord] = []
    path_guard = OutputPathGuard(path for source in source_list for path in (source.left_path, source.right_path))

    # Build the batch preview from the already existing analysis proxies.
    # Normal image export retains only the current master pair and drops
    # it immediately afterwards; analysis-only never retains the master pair.
    process_options = replace(
        options.processing,
        parallel_features=False,
        keep_loaded_pair=not options.analysis_only,
        preview_max_width=BATCH_PREVIEW_MAX_WIDTH if options.analysis_only else None,
        preview_max_height=BATCH_PREVIEW_MAX_HEIGHT if options.analysis_only else None,
    )
    series_options = {}
    series_lock = Lock()
    thread_state = local()
    pending = {}

    counts = BatchActivity(total)
    counts_lock = Lock()

    def update_counts(active_delta, finished_delta=0):
        nonlocal counts
        if activity is not None:
            # Queue the snapshot inside the lock to preserve cross-thread event order.
            with counts_lock:
                counts = BatchActivity(total, counts.active + active_delta,
                                       counts.finished + finished_delta)
                activity(counts)

    def analyze(source):
        update_counts(1)
        finished = False
        try:
            processed = analyze_source(source)
            finished = options.analysis_only
            return processed
        finally:
            update_counts(-1, int(finished))

    def analyze_source(source):
        if cancellation is not None:
            cancellation.raise_if_cancelled()
        with series_lock:
            root = source.input_root
            if root not in series_options:
                series_options[root] = replace(process_options,
                    defaults=with_series_input(process_options.defaults, source), read_series_input=False,
                    save_sidecar=process_options.save_sidecar and pool is None)
            source_options = series_options[root]
        if not hasattr(thread_state, 'directory_index'):
            thread_state.directory_index = SourceDirectoryIndex()
        return process_source(source, source_options, cancellation=cancellation,
                              directory_index=thread_state.directory_index)

    for index, source in enumerate(source_list, start=1):
        if cancellation is not None:
            cancellation.raise_if_cancelled()
        if progress:
            progress(BatchProgress(index, total, source.display_name, "analysis"))
        exporting = False
        finished = False
        try:
            if pool is None:
                processed = analyze(source)
            else:
                for position in range(index, min(total + 1, index + workers)):
                    if position not in pending:
                        pending[position] = pool.submit(analyze, source_list[position - 1])
                processed = pending.pop(index).result()
                if cancellation is not None:
                    cancellation.raise_if_cancelled()
            if not options.analysis_only:
                exporting = True
                update_counts(1)
            if pool is not None and process_options.save_sidecar:
                save_sidecar(source.sidecar_path, processed.state.to_sidecar(
                    source=source_stamp_to_dict(processed.source_stamp)))
            item = BatchRunItem(processed=processed)
            if progress:
                progress(BatchProgress(index, total, source.display_name, "measured",
                                       state=deepcopy(processed.state)))

            # Analysis-only progress uses existing reduced analysis proxies.
            if progress and processed.preview_pair is not None:
                try:
                    preview_left, preview_right = processed.preview_pair
                    progress(
                        BatchProgress(
                            index,
                            total,
                            source.display_name,
                            "preview",
                            preview_rgb=(np.concatenate([preview_right, preview_left], axis=1)
                                         if options.preview_mode == "Kreuzblick" else
                                         make_anaglyph(preview_left, preview_right, gray=options.preview_mode == "Graustufen")),
                            state=deepcopy(processed.state),
                        )
                    )
                except Exception:
                    pass
            # The reduced arrays are only a transient progress surface.
            processed.preview_pair = None

            if options.analysis_only:
                records.append(processed.analysis_record)
                item.export_skipped_reason = "analysis_only"
                result.items.append(item)
                continue

            if options.favorites_only and not processed.state.favorite:
                records.append(processed.analysis_record)
                item.export_skipped_reason = "not_favorite"
                processed.loaded_pair = None
                finished = True
                result.items.append(item)
                continue

            if options.output_folder is None:
                raise ValueError("Für Bildausgabe ist ein Ausgabeordner erforderlich.")
            if processed.loaded_pair is None:
                raise RuntimeError("Interner Fehler: Masterbild für Ausgabe nicht verfügbar.")

            if progress:
                progress(BatchProgress(index, total, source.display_name, "export",
                                       state=deepcopy(processed.state)))
            left, right, _render_info = render_final_pair(processed.loaded_pair, processed.state)
            if cancellation is not None:
                cancellation.raise_if_cancelled()
            if progress:
                preview_left, preview_right = _export_preview(left, right, getattr(_render_info, 'output_icc_profile', processed.loaded_pair.icc_profile))
                progress(BatchProgress(index, total, source.display_name, "preview",
                    preview_rgb=(np.concatenate([preview_right, preview_left], axis=1)
                                 if options.preview_mode == "Kreuzblick" else
                                 make_anaglyph(preview_left, preview_right, gray=options.preview_mode == "Graustufen")),
                    state=deepcopy(processed.state)))
            item.export = save_pair_outputs(
                left,
                right,
                options.output_folder,
                source.base_name,
                output_mode="both" if options.save_anaglyph else "sbs",
                gray_anaglyph=options.gray_anaglyph,
                save_cross=options.save_cross,
                tiff_sbs=options.tiff_sbs,
                photos=options.photos,
                sbs_suffix=options.sbs_suffix,
                icc_profile=getattr(_render_info, 'output_icc_profile', processed.loaded_pair.icc_profile),
                metadata_source=source.metadata_source,
                filename_deviation_permille=(
                    processed.state.disparity.total_permille
                    if options.append_deviation_to_filename
                    and processed.state.disparity.valid
                    and not processed.state.disparity.stale else None
                ),
                path_guard=path_guard,
                output_owner=source,
                cancellation=cancellation,
            )

            # Rendering may fit/update the symmetric color-transfer parameters.
            # Persist the exact state used for the written output afterwards.
            if process_options.save_sidecar:
                save_sidecar(
                    source.sidecar_path,
                    processed.state.to_sidecar(source=source_stamp_to_dict(processed.source_stamp)),
                )
            processed.loaded_pair = None
            result.items.append(item)
            records.append(processed.analysis_record)
            finished = True
        except JobCancelled:
            # Cancellation is a job state, never a per-image processing error.
            raise
        except Exception as exc:
            from .diagnostics import log_failure
            log_failure("Batch image", exc, source=source.sidecar_path)
            message = str(exc)
            result.failed.append((source, message))
            records.append(_error_record(source, message))
        finally:
            if exporting:
                update_counts(-1, int(finished))

    if cancellation is not None:
        cancellation.raise_if_cancelled()

    report_path = options.report_path
    if report_path is None and options.analysis_only and source_list:
        report_path = source_list[0].input_root / ANALYSIS_REPORT_FILENAME
    if report_path is not None:
        input_description = str(source_list[0].input_root) if source_list else ""
        result.report_path = write_analysis_report(
            report_path, records, input_description=input_description, language=options.language
        )

    return result

