"""Check StereoFine's endpoints on public stereo photographs."""
from __future__ import annotations

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from time import sleep
from urllib.request import urlopen

import cv2
import numpy as np
from PIL import Image

from stereofine.disparity import _analyze_horizontal_disparity, analyze_horizontal_disparity

from stereofine import processing
from stereofine.processing import ProcessingOptions
from stereofine.sources import source_from_pair

RAW = "https://raw.githubusercontent.com"
OPENCV = f"{RAW}/opencv/opencv/4.13.0/samples/data"
HIGH_RES = f"{RAW}/gengshan-y/high-res-stereo/bd657d4e855c8dfa3ba1eeb7b894111b9ac14646/data-mbtest"
FOUNDATION = f"{RAW}/NVlabs/FoundationStereo/6e8806816b533e4d13ddbb95ffa907b797060a62/assets"
SCENES = (
    ("Aloe", f"{OPENCV}/aloeL.jpg", f"{OPENCV}/aloeR.jpg"),
    ("CrusadeP", f"{HIGH_RES}/CrusadeP/im0.png", f"{HIGH_RES}/CrusadeP/im1.png"),
    ("DanceA", f"{HIGH_RES}/0593_8_0661_1/im0.png", f"{HIGH_RES}/0593_8_0661_1/im1.png"),
    ("Foundation", f"{FOUNDATION}/left.png", f"{FOUNDATION}/right.png"),
    ("DanceB", f"{HIGH_RES}/0600_4_0641_1/im0.png", f"{HIGH_RES}/0600_4_0641_1/im1.png"),
)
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


def summary(result):
    row = dict(status=result["status"], reasons=result.get("uncertain_reasons", []))
    if result["ready"]:
        low, high = (result[k] for k in ("low_edge_permille", "high_edge_permille"))
        far = result["far_confirmation"]
        row.update(endpoints_permille=[round(low, 3), round(high, 3)],
                   span_permille=round(result["deviation_permille"], 3),
                   width=result["analysis_width"],
                   far_verified_points=len(far["verified_points"]),
                   far_supported_points=far["supported_points"],
                   far_supported_maximum_px=far["maximum_supported_px"],
                   valid_percent=round(result["valid_percent"], 3),
                   recovery=result.get("range_recovery", {}).get("reason"))
    return row


def verify_aloe(left, right):
    with Image.open(io.BytesIO(download(f"{OPENCV}/aloeGT.png"))) as image:
        disparity = np.asarray(image.convert("L"), dtype=np.float32)
    assert disparity.shape == left.shape[:2] == right.shape[:2]
    # The full-size Middlebury 2006 images encode disparity in whole pixels.
    # A zero in this reference is an unknown value.
    assert disparity.shape[0] == 1110
    offset = int(round(np.median(disparity[disparity > 0])))
    overlap = left.shape[1] - offset
    left = left[:, offset:]
    right = right[:, :overlap]
    disparity = disparity[:, offset:]
    right_x = np.arange(overlap)[None, :] - (disparity - offset)
    valid = (disparity > 0) & (right_x >= 0) & (right_x < overlap)
    reference = np.percentile((disparity[valid] - offset) * (1000.0 / overlap), PERCENTILES)
    observations = []
    for width in (1500, 1000):
        variants = dict(
            standard=summary(analyze_horizontal_disparity(left, right, width)),
            extended_search=summary(_analyze_horizontal_disparity(
                left, right, width, search_half_range_permille=160.0
            )),
        )
        for row in variants.values():
            if "endpoints_permille" in row:
                low, high = row["endpoints_permille"]
                row["errors_versus_q01_q99"] = [round(low - reference[1], 3),
                                               round(high - reference[-2], 3)]
        observations.append(variants)
    return dict(reference_quantiles=dict(zip(map(str, PERCENTILES), reference.round(3).tolist())),
                valid_fraction=round(float(valid.mean()), 4), measurements=observations)


def measure(scene, left_url, right_url, root):
    with ThreadPoolExecutor(max_workers=2) as pool:
        left_bytes, right_bytes = pool.map(download, (left_url, right_url))
    images = []
    for side, data in (("L", left_bytes), ("R", right_bytes)):
        path = root / f"{scene}_{side}.png"
        with Image.open(io.BytesIO(data)) as decoded:
            image = decoded.convert("RGB")
            image.save(path)
            images.append(np.asarray(image))
    assert images[0].shape == images[1].shape
    source = source_from_pair(root / f"{scene}_L.png", root / f"{scene}_R.png", root)
    observations = {}
    for detector in ("AKAZE", "SIFT"):
        captured = []

        def observe(*args, **kwargs):
            result = analyze_horizontal_disparity(*args, **kwargs)
            narrow = summary(result)
            wide = summary(_analyze_horizontal_disparity(*args, **kwargs, search_half_range_permille=160.0))
            captured.append({"standard": narrow, "extended_search": wide})
            return result

        with patch.object(processing, "analyze_horizontal_disparity", observe):
            processed = processing.process_source(source, ProcessingOptions(
                analysis_method=detector, save_sidecar=False, force_alignment=True, force_disparity=True
            ))
        assert captured and not processed.disparity_from_cache
        observations[detector] = captured[-1]
    row = dict(scene=scene, dimensions=list(images[0].shape[:2][::-1]), production=observations)
    if scene == "Aloe":
        row["calibrated"] = verify_aloe(*images)
    return row


def known_planes():
    # Three matching textured planes with independently known disparities.
    rng = np.random.default_rng(20261207)
    source = rng.integers(0, 256, (600, 1000), dtype=np.uint8)
    source = cv2.GaussianBlur(source, (3, 3), 0)
    left = np.repeat(source[:, :, None], 3, axis=2)
    rows = []
    for far in (-115, -40):
        right = np.repeat(rng.integers(0, 256, source.shape, dtype=np.uint8)[..., None], 3, axis=2)
        for start, stop, disparity in ((0, 200, far), (200, 400, 0), (400, 600, 32)):
            left_start, right_start = max(disparity, 0), max(-disparity, 0)
            count = left.shape[1] - abs(disparity)
            right[start:stop, right_start:right_start + count] = left[start:stop, left_start:left_start + count]
        standard = summary(_analyze_horizontal_disparity(left, right, 1000))
        extended = summary(_analyze_horizontal_disparity(
            left, right, 1000, search_half_range_permille=160.0
        ))
        row = dict(reference_endpoints_permille=[far, 32], standard=standard, extended_search=extended)
        print("KNOWN " + json.dumps(row), flush=True)
        rows.append(row)
        np.testing.assert_allclose(extended["endpoints_permille"], [far, 32], atol=1.5)
        if far == -40:
            np.testing.assert_allclose(standard["endpoints_permille"], [far, 32], atol=1.5)
    return rows


def main():
    cv2.setNumThreads(2)
    planes = known_planes()
    rows = []
    with TemporaryDirectory() as work:
        for scene, left, right in SCENES:
            row = measure(scene, left, right, Path(work))
            rows.append(row)
            print("MEASUREMENT " + json.dumps(row), flush=True)
    with open("middlebury-endpoints.json", "w", encoding="utf-8") as file:
        json.dump({"cases": rows, "known_planes": planes}, file, indent=2)


if __name__ == "__main__":
    main()
