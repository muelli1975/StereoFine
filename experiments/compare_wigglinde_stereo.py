"""Compare the published Wigglinde CPU graphs with StereoFine on known disparities."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
from time import perf_counter
from urllib.request import urlopen

import cv2
import numpy as np
from PIL import Image

from experiments.calibrate_uncertainty import HEIGHT, WIDTH, synthesize
from stereofine.disparity import analyze_horizontal_disparity
from wigglinde.igev import IGEVMiddlebury
from wigglinde.las2 import LiteAnyStereo
from wigglinde.stereo import consistency

EYE_WIDTH = 640
FIXTURES = (
    ("clear", 0), ("clear", 4), ("blank_sky_with_landmarks", 3),
    ("low_contrast_far", 4), ("exposure_and_occlusion", 4),
    ("small_near_surface", 4), ("small_far_extension", 6),
    ("textureless_far", 4), ("beyond_search_limit", 0),
)
MODELS = {
    "las2": (LiteAnyStereo, "LAS2_H_dynamic.onnx"),
    "igev": (IGEVMiddlebury, "IGEV_Middlebury_dynamic.onnx"),
}


def read_public():
    base = "https://raw.githubusercontent.com/opencv/opencv/4.13.0/samples/data"

    def read(name, mode):
        with urlopen(f"{base}/{name}", timeout=40) as response:
            with Image.open(io.BytesIO(response.read())) as image:
                return np.array(image.convert(mode))

    return read("aloeL.jpg", "RGB"), read("aloeR.jpg", "RGB"), read("aloeGT.png", "L")


def synthetic_reference(label, far, near):
    truth = np.empty((HEIGHT, WIDTH), dtype=np.float32)
    truth[:168] = far
    truth[168:336] = 0
    truth[336:] = near
    if label in {"blank_sky_with_landmarks", "exposure_and_occlusion", "textureless_far"}:
        truth[:168] = np.nan
        if label == "blank_sky_with_landmarks":
            truth[48:132, 152:269] = far
        if label != "textureless_far":
            truth[32:113, 806:877] = far
    if label == "small_near_surface":
        truth[336:] = 0
        # The foreground and right-eye occlusion margins have different geometry.
        truth[366:435, 115:313] = np.nan
        truth[386:415, 177:287] = near
    if label == "small_far_extension":
        truth[:168] = -19
        truth[53:121, 519:621] = np.nan
        truth[73:101, 548:590] = far
    if label == "exposure_and_occlusion":
        truth[12:144, 136:300] = np.nan
    for y in (168, 336):
        truth[y - 10:y + 10] = np.nan
    return truth


def resize_inputs(left, right, truth):
    h, w = truth.shape
    scale = EYE_WIDTH / w
    size = (EYE_WIDTH, round(h * scale))
    resized = tuple(cv2.resize(image, size, interpolation=cv2.INTER_AREA) for image in (left, right))
    reference = cv2.resize(truth, size, interpolation=cv2.INTER_NEAREST) * scale
    x = np.arange(EYE_WIDTH)[None, :]
    valid = np.isfinite(reference) & (x >= 8) & (x < EYE_WIDTH - 8)
    valid &= (x - reference >= 8) & (x - reference < EYE_WIDTH - 8)
    valid[:8] = valid[-8:] = False
    return *resized, reference, valid


def accuracy(disparity, valid, reference, region):
    count = int(region.sum())
    selected = region & valid & np.isfinite(disparity)
    errors = np.abs(disparity[selected] - reference[selected])
    return dict(reference_pixels=count, covered=int(selected.sum()),
                within_1_px=int((errors <= 1).sum()), over_2_px=int((errors > 2).sum()),
                median_error_px=round(float(np.median(errors)), 3) if errors.size else None,
                p95_error_px=round(float(np.percentile(errors, 95)), 3) if errors.size else None)


def measure(model, left, right, reference, mask, physical_ends=None):
    start = perf_counter()
    offset = min(128, max(1, round(64 * left.shape[1] / 960)))
    dl, dr = model.predict_pair(left, right, offset, lambda: False, lambda *_: None)
    model_seconds = perf_counter() - start
    assert dl.shape == dr.shape == reference.shape
    model_mapped = np.isfinite(dl)
    stable, _ = consistency(dl, dr)
    start = perf_counter()
    baseline = analyze_horizontal_disparity(left, right, EYE_WIDTH)
    baseline_seconds = perf_counter() - start
    assert baseline["ready"] and baseline["analysis_width"] == EYE_WIDTH, baseline.get("message")
    current = baseline["_disp_permille"] * (EYE_WIDTH / 1000)
    current_valid = baseline["_confidence_mask"]
    common = mask & current_valid & stable
    far_region = mask & (reference <= np.percentile(reference[mask], 5))
    out = dict(
        offset=offset, model_s=round(model_seconds, 3), stereofine_s=round(baseline_seconds, 3),
        stereofine=accuracy(current, current_valid, reference, mask),
        model_raw=accuracy(dl, model_mapped, reference, mask),
        model_consistent=accuracy(dl, stable, reference, mask),
        on_common_stereofine=accuracy(current, current_valid, reference, common),
        on_common_model=accuracy(dl, stable, reference, common),
        far_stereofine=accuracy(current, current_valid, reference, far_region),
        far_model=accuracy(dl, stable, reference, far_region),
        reference_robust_ends_permille=(np.percentile(reference[mask], [1, 99]) * (1000 / EYE_WIDTH)).round(3).tolist(),
        physical_ends_permille=physical_ends,
        stereofine_ends_permille=[round(baseline[k], 3) for k in ("low_edge_permille", "high_edge_permille")],
        stereofine_reasons=baseline["uncertain_reasons"],
        model_robust_ends_permille=(np.percentile(dl[stable], [1, 99]) * (1000 / EYE_WIDTH)).round(3).tolist() if stable.any() else None,
    )
    return out, dl, stable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("archive_dir", type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    klass, filename = MODELS[args.model]
    paths = list(args.archive_dir.rglob(filename))
    assert len(paths) == 1, (filename, paths)
    model_path = paths[0]
    with model_path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    start = perf_counter()
    model = klass(model_path, threads=4)
    print("MODEL " + json.dumps(dict(
        name=model.model_name, sha256=digest, provider=model.session.get_providers(),
        load_s=round(perf_counter() - start, 3),
    )), flush=True)
    for label, index in FIXTURES:
        (left, right), (far, near) = synthesize(label, index)
        truth = synthetic_reference(label, far, near)
        arrays = resize_inputs(left, right, truth)
        physical = [round(v * 1000 / WIDTH, 3) for v in (far, near)] if label != "textureless_far" else None
        row, dl, stable = measure(model, *arrays, physical_ends=physical)
        if label == "textureless_far":
            sky = dl[20:70, 30:-30]
            row["unobserved_far"] = dict(consistent_fraction=round(float(stable[20:70, 30:-30].mean()), 3),
                                         median_prediction_px=round(float(np.median(sky)), 3))
        print("MODEL_CASE " + json.dumps(dict(group=label, index=index, **row)), flush=True)
    left, right, gt = read_public()
    assert left.shape == right.shape and gt.shape == left.shape[:2] and gt.shape[0] == 1110
    # Ignore tiny ground-truth islands and depth-discontinuity borders.
    truth = gt.astype(np.float32)
    lo = cv2.erode(truth, np.ones((5, 5), np.uint8))
    hi = cv2.dilate(truth, np.ones((5, 5), np.uint8))
    truth[(lo == 0) | (hi - lo > 3)] = np.nan
    row, _, _ = measure(model, *resize_inputs(left, right, truth))
    print("MODEL_CASE " + json.dumps(dict(group="aloe_reference", **row)), flush=True)


if __name__ == "__main__":
    main()
