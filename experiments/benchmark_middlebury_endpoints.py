"""Measure StereoFine's published estimator on rectified Middlebury image pairs."""
from __future__ import annotations

import io
import json
from concurrent.futures import ThreadPoolExecutor
from time import sleep
from urllib.request import urlopen

import cv2
import numpy as np
from PIL import Image

from stereofine.disparity import analyze_horizontal_disparity

ROOT = "https://vision.middlebury.edu/stereo/data/scenes2014/datasets"
SCENES = ("Adirondack", "Motorcycle", "Piano", "Pipes", "Playtable", "Recycle")
PERCENTILES = (0.1, 1, 50, 99, 99.9)


def download(url):
    for attempt in range(3):
        try:
            with urlopen(url, timeout=40) as response:
                return response.read()
        except OSError:
            if attempt == 2:
                raise
            sleep(2 ** attempt)


def read_pfm(data):
    with io.BytesIO(data) as stream:
        assert stream.readline().strip() == b"Pf"
        width, height = map(int, stream.readline().split())
        scale = float(stream.readline())
        values = np.frombuffer(stream.read(), dtype="<f4" if scale < 0 else ">f4")
        return values.reshape(height, width)[::-1] * abs(scale)


def load_scene(scene):
    base = f"{ROOT}/{scene}-perfect"
    image_names = ("im0.png", "im1.png", "disp0.pfm")
    with ThreadPoolExecutor(max_workers=3) as pool:
        left_bytes, right_bytes, disparity_bytes = pool.map(
            download, (f"{base}/{name}" for name in image_names)
        )
    with Image.open(io.BytesIO(left_bytes)) as image:
        left = np.asarray(image.convert("RGB"))
    with Image.open(io.BytesIO(right_bytes)) as image:
        right = np.asarray(image.convert("RGB"))
    disparity = read_pfm(disparity_bytes)
    assert disparity.shape == left.shape[:2] == right.shape[:2]
    return left, right, disparity


def measure(scene):
    left, right, disparity = load_scene(scene)
    height, width = disparity.shape
    # Change only stereo convergence, preserving the original pixels and
    # geometry. The maps use disparity x_left - x_right.
    offset = int(round(np.median(disparity[np.isfinite(disparity)])))
    left_start, right_start = max(offset, 0), max(-offset, 0)
    overlap = width - abs(offset)
    left = left[:, left_start:left_start + overlap]
    right = right[:, right_start:right_start + overlap]
    disparity = disparity[:, left_start:left_start + overlap] - offset
    right_x = np.arange(overlap)[None, :] - disparity
    plausible = np.isfinite(disparity) & (right_x >= 0) & (right_x < overlap)
    reference = np.percentile(disparity[plausible] * (1000.0 / overlap), PERCENTILES)
    measurements = []
    for width in (1500, 1000):
        result = analyze_horizontal_disparity(left, right, width)
        row = dict(width=width, status=result["status"],
                   reasons=result.get("uncertain_reasons", []))
        if result["ready"]:
            low, high = (result[k] for k in ("low_edge_permille", "high_edge_permille"))
            row.update(
                endpoints_permille=[round(low, 3), round(high, 3)],
                span_permille=round(result["deviation_permille"], 3),
                errors_versus_q01_q99=[round(low - reference[1], 3),
                                      round(high - reference[-2], 3)],
                far_supported_maximum_px=result["far_confirmation"]["maximum_supported_px"],
                recovery=result.get("range_recovery", {}).get("reason"),
            )
        measurements.append(row)
    return dict(scene=scene, overlap_width=overlap, height=height, shift_px=offset,
                reference_valid_fraction=round(float(plausible.mean()), 4),
                reference_quantiles=dict(zip(map(str, PERCENTILES), reference.round(3).tolist())),
                measurements=measurements)


def main():
    cv2.setNumThreads(2)
    rows = []
    failures = []
    for scene in SCENES:
        try:
            row = measure(scene)
        except OSError as exc:
            failures.append(scene)
            print(f"DATA_ERROR {scene}: {exc}", flush=True)
            continue
        rows.append(row)
        print("MEASUREMENT " + json.dumps(row), flush=True)
    with open("middlebury-endpoints.json", "w", encoding="utf-8") as file:
        json.dump({"cases": rows, "unavailable": failures}, file, indent=2)
    if failures:
        raise SystemExit(f"Unavailable fixtures: {', '.join(failures)}")


if __name__ == "__main__":
    main()
