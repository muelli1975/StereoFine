"""Research-only Census cross-check against the released StereoFine matcher."""
from __future__ import annotations

import io
import json
from collections import Counter
from time import perf_counter
from unittest.mock import patch
from urllib.request import urlopen
import weakref

import cv2
import numpy as np
from PIL import Image

from experiments.calibrate_uncertainty import CONDITIONS, HEIGHT, REGULAR_SPANS_PX, WIDTH, synthesize
from stereofine import near_point, range_evidence
from stereofine.disparity import analyze_horizontal_disparity

CENSUS_RADIUS = 2
SUPPORT_RADIUS = 3
BORDER = CENSUS_RADIUS + SUPPORT_RADIUS
VERTICAL = 2
BITS = (CENSUS_RADIUS * 2 + 1) ** 2 - 1
MAX_COST = .24
MIN_GAP = .035
MIN_STD = 1.5
BASELINE = near_point.verify_patch


def census(image):
    padded = np.pad(image, CENSUS_RADIUS, mode="edge")
    h, w = image.shape
    signature = np.zeros_like(image, dtype=np.uint32)
    for dy in range(CENSUS_RADIUS * 2 + 1):
        for dx in range(CENSUS_RADIUS * 2 + 1):
            if (dy, dx) == (CENSUS_RADIUS, CENSUS_RADIUS):
                continue
            signature <<= 1
            signature |= padded[dy:dy + h, dx:dx + w] < image
    return signature


class CensusVerifier:
    def __init__(self):
        self.cache = {}
        self.counts = Counter()

    def signatures(self, image):
        key = id(image)
        found = self.cache.get(key)
        if found is not None and found[0]() is image:
            return found[1]
        if len(self.cache) >= 8:
            del self.cache[next(iter(self.cache))]
        signatures = census(image)
        self.cache[key] = (weakref.ref(image), signatures)
        return signatures

    def match(self, source, target, x, y):
        h, w = source.shape
        if not (BORDER <= x < w - BORDER and BORDER + VERTICAL <= y < h - BORDER - VERTICAL):
            return None
        radius = SUPPORT_RADIUS
        if source[y - radius:y + radius + 1, x - radius:x + radius + 1].std() < MIN_STD:
            return None
        template = self.signatures(source)[y - radius:y + radius + 1, x - radius:x + radius + 1]
        strip = self.signatures(target)[y - radius - VERTICAL:y + radius + VERTICAL + 1,
                                         CENSUS_RADIUS:w - CENSUS_RADIUS]
        windows = np.lib.stride_tricks.sliding_window_view(strip, template.shape)
        differences = np.bitwise_count(windows ^ template).sum(axis=(-1, -2))
        costs = differences / (template.size * BITS)
        py, px = np.unravel_index(costs.argmin(), costs.shape)
        peak = costs[py, px]
        if peak > MAX_COST:
            return None
        alternatives = costs.copy()
        alternatives[max(0, py - 1):py + 2, max(0, px - 3):px + 4] = np.inf
        gap = alternatives.min() - peak
        if gap < MIN_GAP:
            return None
        subpixel = 0.0
        if 0 < px < costs.shape[1] - 1:
            lo, mid, hi = costs[py, px - 1:px + 2]
            curvature = lo - 2 * mid + hi
            if curvature > 1e-6:
                subpixel = float(np.clip(.5 * (lo - hi) / curvature, -.5, .5))
        return int(px + BORDER), int(y - VERTICAL + py), subpixel, float(peak), float(gap)

    def verify(self, left, right, x, y):
        forward = self.match(left, right, x, y)
        if forward is None:
            return None
        rx, ry, fractional, cost, gap = forward
        backward = self.match(right, left, rx, ry)
        if backward is None or np.hypot(backward[0] - x, backward[1] - y) > 1:
            return None
        return dict(x=int(x), y=int(y), disparity_px=float(x - rx - fractional),
                    vertical_px=int(y - ry), census_cost=cost, census_gap=gap)

    def fallback(self, left, right, x, y):
        old = BASELINE(left, right, x, y)
        if old is not None:
            self.counts["baseline_accepted"] += 1
            return old
        candidate = self.verify(left, right, x, y)
        self.counts["census_accepted" if candidate is not None else "both_declined"] += 1
        return candidate


def ncc_with_same_texture_floor(left, right, x, y, baseline):
    if baseline is not None:
        return baseline
    radius = 8
    patch = left[y - radius:y + radius + 1, x - radius:x + radius + 1]
    if not MIN_STD <= patch.std() < 6:
        return None
    # NCC is invariant to positive linear intensity rescaling. Float inputs
    # avoid clipping, so this changes the production texture admission floor
    # from 6 to 1.5 without editing its correlation and reciprocity checks.
    amplified_left = (left.astype(np.float32) - 128) * (6 / MIN_STD)
    amplified_right = (right.astype(np.float32) - 128) * (6 / MIN_STD)
    return value(BASELINE(amplified_left, amplified_right, x, y))


def value(result):
    return result["disparity_px"] if result is not None else None


def add_probe(rows, label, left, right, x, y, expected, tolerance=.6, matcher=None):
    if matcher is None:
        matcher = CensusVerifier()
    baseline = value(BASELINE(left, right, x, y))
    extra = value(matcher.verify(left, right, x, y))
    row = dict(condition=label, x=int(x), y=int(y), reference=expected, tolerance=tolerance,
               ncc=baseline, census=extra, on_decline=baseline if baseline is not None else extra,
               ncc_same_texture_floor=ncc_with_same_texture_floor(left, right, x, y, baseline))
    rows.append(row)


def checked_points():
    rows = []
    rng = np.random.default_rng(20261208)
    for index in range(len(REGULAR_SPANS_PX)):
        for label in CONDITIONS:
            (left, right), (far, near) = synthesize(label, index)
            left, right = left[..., 0].copy(), right[..., 0].copy()
            if label == "textureless_far":
                probes = [(210, 85, None), (600, 85, None), (823, 85, None)]
            elif label in {"blank_sky_with_landmarks", "exposure_and_occlusion"}:
                probes = [(210, 85, None if label == "exposure_and_occlusion" else far),
                          (826, 85, far), (500, 247, 0), (401, 405, near)]
            elif label == "small_far_extension":
                probes = [(555, 82, far), (575, 92, far), (497, 85, -19), (401, 405, near)]
            elif label == "small_near_surface":
                probes = [(193, 399, near), (249, 413, near), (400, 407, 0), (415, 85, far)]
            else:
                probes = [(210, 85, far), (610, 85, far), (826, 85, far), (401, 405, near)]
            matcher = CensusVerifier()
            for x, y, expected in probes:
                add_probe(rows, label, left, right, x, y, expected, matcher=matcher)
            if label == "low_contrast_far":
                def noisy(image):
                    return np.clip(image.astype(float) + rng.normal(0, 3, image.shape), 0, 255).astype(np.uint8)
                noisy_left, noisy_right = noisy(left), noisy(right)
                matcher = CensusVerifier()
                for x, y, expected in probes[:3]:
                    add_probe(rows, "low_contrast_independent_noise", noisy_left, noisy_right,
                              x, y, expected, matcher=matcher)
    # A perfectly periodic pattern supplies many equally good shifts.
    tile = rng.integers(30, 226, (HEIGHT, 25), dtype=np.uint8)
    left = np.tile(tile, (1, WIDTH // 25))
    right = np.roll(left, -7, axis=1)
    matcher = CensusVerifier()
    for x, y in ((210, 85), (555, 235), (820, 402)):
        add_probe(rows, "repeated_texture", left, right, x, y, None, matcher=matcher)
    return rows


def real_reference():
    base = "https://raw.githubusercontent.com/opencv/opencv/4.13.0/samples/data"

    def read(name):
        with urlopen(f"{base}/{name}", timeout=40) as response:
            with Image.open(io.BytesIO(response.read())) as image:
                return np.array(image.convert("L"))

    left, right, disparity = (read(name) for name in ("aloeL.jpg", "aloeR.jpg", "aloeGT.png"))
    assert left.shape == right.shape == disparity.shape and left.shape[0] == 1110
    rows = []
    matcher = CensusVerifier()
    h, w = left.shape
    for y in range(80, h - 80, 63):
        for x in range(120, w - 80, 71):
            area = disparity[y - 8:y + 9, x - 8:x + 9].astype(np.int16)
            d = int(disparity[y, x])
            if area.min() > 0 and np.abs(area - d).max() <= 2 and x - d > 16:
                add_probe(rows, "aloe_reference", left, right, x, y, d, 2.0, matcher)
    assert rows, "No usable physical reference positions"
    return rows


def classify(rows, method):
    counts = Counter()
    for row in rows:
        result, expected = row[method], row["reference"]
        if expected is None:
            key = "ambiguous_rejected" if result is None else "ambiguous_accepted"
        elif result is None:
            key = "missed"
        else:
            key = "correct" if abs(result - expected) <= row["tolerance"] else "wrong"
        counts[key] += 1
    return dict(counts)


def print_probes(rows):
    for group in dict.fromkeys(row["condition"] for row in rows):
        selected = [row for row in rows if row["condition"] == group]
        print("POINTS " + json.dumps(dict(
            group=group, n=len(selected), **{key: classify(selected, key)
            for key in ("ncc", "census", "on_decline", "ncc_same_texture_floor")},
        )), flush=True)
    for row in rows:
        if row["ncc"] is None and row["census"] is not None:
            print("FALLBACK " + json.dumps(row), flush=True)


def endpoints(result, reference):
    if not result["ready"]:
        return dict(ready=False, status=result["status"])
    expected = [n * 1000 / WIDTH for n in reference]
    measured = [result["low_edge_permille"], result["high_edge_permille"]]
    return dict(ready=True, status=result["status"], reasons=result["uncertain_reasons"],
                range=[round(x, 4) for x in measured],
                endpoint_errors=[round(a - b, 4) for a, b in zip(measured, expected)],
                span_error=round((measured[1] - measured[0]) - (expected[1] - expected[0]), 4))


def test_endpoint_pipeline():
    for label in CONDITIONS:
        for index in range(len(REGULAR_SPANS_PX)):
            (left, right), reference = synthesize(label, index)
            start = perf_counter()
            old = endpoints(analyze_horizontal_disparity(left, right, 1000), reference)
            elapsed = perf_counter() - start
            candidate = CensusVerifier()
            start = perf_counter()
            with (patch.object(near_point, "verify_patch", candidate.fallback),
                  patch.object(range_evidence, "verify_patch", candidate.fallback)):
                trial = endpoints(analyze_horizontal_disparity(left, right, 1000), reference)
            print("PAIR " + json.dumps(dict(
                group=label, index=index, assessable_far=label != "textureless_far",
                baseline=old, experiment=trial, attempts=dict(candidate.counts),
                baseline_s=round(elapsed, 3), experiment_s=round(perf_counter() - start, 3),
            )), flush=True)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=("synthetic", "public", "pipeline"))
    args = parser.parse_args()
    cv2.setNumThreads(2)
    if args.suite == "pipeline":
        test_endpoint_pipeline()
    else:
        print_probes(checked_points() if args.suite == "synthetic" else real_reference())


if __name__ == "__main__":
    main()
