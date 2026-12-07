"""Compare SIFT, RootSIFT, AKAZE and XFeat on the same StereoFine renderer."""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import sys
from time import perf_counter
from urllib.request import urlopen

import cv2
import numpy as np
from PIL import Image

# Reuse the published, spatially held-out alignment measurement protocol.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_rectification import training_mask, withheld
from select_neural_candidate import control_points
from synthetic_vergence import CASES, BASELINE_M, FOCAL, cameras, controls, measured_render, render_scene, scene, stats

from stereofine import alignment
from stereofine.alignment_refinement import refine_alignment
from stereofine.feature_matching import sift_ratio_matches
from stereofine.lens_refinement import refine_residual_field

DETECTOR_WIDTH = 1500
METHODS = ("AKAZE", "SIFT", "RootSIFT", "XFeat")
RAW = "https://raw.githubusercontent.com"
OPENCV = f"{RAW}/opencv/opencv/4.13.0/samples/data"
HIGH_RES = f"{RAW}/gengshan-y/high-res-stereo/bd657d4e855c8dfa3ba1eeb7b894111b9ac14646/data-mbtest"
FOUNDATION = f"{RAW}/NVlabs/FoundationStereo/6e8806816b533e4d13ddbb95ffa907b797060a62/assets"
PUBLIC = (
    ("Aloe", f"{OPENCV}/aloeL.jpg", f"{OPENCV}/aloeR.jpg"),
    ("CrusadeP", f"{HIGH_RES}/CrusadeP/im0.png", f"{HIGH_RES}/CrusadeP/im1.png"),
    ("DanceA", f"{HIGH_RES}/0593_8_0661_1/im0.png", f"{HIGH_RES}/0593_8_0661_1/im1.png"),
    ("Foundation", f"{FOUNDATION}/left.png", f"{FOUNDATION}/right.png"),
    ("DanceB", f"{HIGH_RES}/0600_4_0641_1/im0.png", f"{HIGH_RES}/0600_4_0641_1/im1.png"),
)


def root_sift(descriptors):
    totals = descriptors.sum(axis=1, keepdims=True)
    return np.sqrt(np.divide(descriptors, totals, out=np.zeros_like(descriptors), where=totals > 0))


def points_for(left, right, method, xfeat):
    if method == "XFeat":
        a, b = [np.ascontiguousarray(image[..., None]) for image in (left, right)]
        return xfeat.match_xfeat(a, b)
    akaze = method == "AKAZE"
    detector = cv2.AKAZE_create() if akaze else cv2.SIFT_create()
    a, da = detector.detectAndCompute(left, None)
    b, db = detector.detectAndCompute(right, None)
    if da is None or db is None or min(len(da), len(db)) < 2:
        raise RuntimeError("Insufficient features")
    if method == "RootSIFT":
        da, db = root_sift(da), root_sift(db)
    if akaze:
        raw = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(db, da, k=2)
        matches = [pair[0] for pair in raw if len(pair) == 2 and pair[0].distance < .75 * pair[1].distance]
    else:
        matches = sift_ratio_matches(db, da)
    return (np.asarray([a[m.trainIdx].pt for m in matches], dtype=float).reshape(-1, 2),
            np.asarray([b[m.queryIdx].pt for m in matches], dtype=float).reshape(-1, 2))


def fit(left, right, scale, method, xfeat):
    cv2.setRNGSeed(1337)
    started = perf_counter()
    lp, rp = (np.asarray(p, dtype=np.float64) for p in points_for(left, right, method, xfeat))
    matching_seconds = perf_counter() - started
    train = training_mask(lp, rp)
    p, q = lp[train], rp[train]
    if len(p) < 8:
        raise RuntimeError("Insufficient matches outside reserved blocks")
    baseline_method = "AKAZE" if method == "AKAZE" else "SIFT"
    mask = np.asarray(alignment._fit_vertical_ransac_filter(.5 * (p + q), q, p, left.shape,
                                                          threshold_analysis_px=3.0)["mask"], dtype=bool)
    result = alignment._analyze_matched_points(p, q, left.shape, scale, baseline_method, inlier_mask=mask)
    result = refine_alignment(result, p, q, mask, left, right, scale, baseline_method)
    result = refine_residual_field(result, p, q, left, right, scale)
    return result, dict(raw_matches=len(lp), training_matches=len(p), matching_s=round(matching_seconds, 4),
                        analysis_s=round(perf_counter() - started, 4))


def evaluate(name, left, right, xfeat, control_left=None, control_right=None, world=None):
    a, b, scale = alignment.resize_pair_for_analysis(left, right, DETECTOR_WIDTH)
    if control_left is None:
        p, q, _ = control_points(a, b)
        native = np.array(left.shape[:2][::-1]) / np.array(a.shape[::-1])
        subset = withheld(p)
        lp, rp = ((v[subset] + .5) * native - .5 for v in (p, q))
    else:
        ratio = np.array(a.shape[::-1]) / np.array(left.shape[:2][::-1])
        subset = withheld((control_left + .5) * ratio - .5)
        lp, rp = control_left[subset], control_right[subset]
        world = world[subset]
    w, h = left.shape[1], left.shape[0]
    anchor = (lp + rp) / 2
    edges = ((anchor[:, 0] < .15 * w) | (anchor[:, 0] > .85 * w)
             | (anchor[:, 1] < .15 * h) | (anchor[:, 1] > .85 * h))
    assert len(lp) >= 8, (name, len(lp))
    variants = {}
    measurements = {}
    for method in METHODS:
        try:
            result, recorded = fit(a, b, scale, method, xfeat)
            warped, p, q, valid = measured_render(left, right, result["correction"], lp, rp)
            variants[method] = dict(recorded, outcome="ok", geometry=result["model"],
                                    retained=int(valid.sum()),
                                    output_area=round(float(np.prod(warped[0].shape[:2]) / (w * h)), 4))
            del warped
            measurements[method] = (q[:, 1] - p[:, 1], p[:, 0] - q[:, 0], valid)
        except (RuntimeError, ValueError, np.linalg.LinAlgError, cv2.error) as error:
            variants[method] = dict(outcome="failed", reason=str(error))
    assert measurements, (name, variants)
    common = np.logical_and.reduce([row[2] for row in measurements.values()])
    for method, (dy, disparity, valid) in measurements.items():
        row = variants[method]
        row.update(own=stats(dy[valid]), common=stats(dy[common]), common_edges=stats(dy[common & edges]))
        if world is not None and common.any():
            error = disparity[common] - FOCAL * BASELINE_M / world[common, 2]
            row["centered_disparity_error"] = stats(error - np.median(error))
    print("MATCHING " + json.dumps(dict(
        scene=name, reference_points=len(lp), common_points=int(common.sum()), variants=variants,
    )), flush=True)


def read_view(source):
    if str(source).startswith("https://"):
        with urlopen(source, timeout=40) as response:
            with Image.open(io.BytesIO(response.read())) as image:
                return np.array(image.convert("RGB"))
    with Image.open(source) as image:
        return np.array(image.convert("RGB"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=["synthetic", "public", "private"])
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--xfeat-source", required=True, type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    if hasattr(cv2, "setUseOptimized"):
        cv2.setUseOptimized(True)
    sys.path.append(str(args.xfeat_source.resolve()))
    import torch
    from modules.xfeat import XFeat
    torch.set_num_threads(2)
    assert not torch.cuda.is_available(), "The benchmark expects the CPU build of PyTorch"
    xfeat = XFeat(weights=str(args.xfeat_source.resolve() / "weights" / "xfeat.pt"))
    # Exclude first-use graph and BLAS startup costs from all algorithm timings.
    sample = np.random.default_rng(42).integers(0, 256, (256, 384), dtype=np.uint8)
    for method in METHODS:
        points_for(sample, sample, method, xfeat)
    if args.suite == "synthetic":
        planes = scene()
        for case in CASES:
            pair_cameras = cameras(case)
            (left, a), (right, b) = [render_scene(planes, cam) for cam in pair_cameras]
            world, lp, rp, _ = controls(planes, pair_cameras, [a, b])
            evaluate(case["name"], left, right, xfeat, lp, rp, world)
    else:
        pairs = PUBLIC
        if args.suite == "private":
            if args.manifest is None:
                parser.error("--manifest is required for private input pairs")
            pairs = [(item["name"], item["left"], item["right"])
                     for item in json.loads(args.manifest.read_text(encoding="utf-8"))]
        for name, left, right in pairs:
            try:
                evaluate(name, read_view(left), read_view(right), xfeat)
            except (OSError, RuntimeError, AssertionError, cv2.error) as error:
                print("CASE_UNAVAILABLE " + json.dumps(dict(scene=name, reason=str(error))), flush=True)


if __name__ == "__main__":
    main()
