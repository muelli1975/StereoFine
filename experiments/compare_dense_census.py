"""Research-only comparison of four-direction Census SGM with StereoFine."""
from __future__ import annotations

import json
import math

import cv2
import numpy as np

from experiments.calibrate_uncertainty import WIDTH, synthesize
from experiments.compare_census import census
from experiments.compare_wigglinde_stereo import (
    EYE_WIDTH, FIXTURES, measure, read_public, resize_inputs, synthetic_reference,
)


def search_range(width):
    lower = -min(192, max(32, round(.08 * width)))
    count = math.ceil((1 - 2 * lower) / 16) * 16
    return lower, count


def costs_for(left, right, lower, count):
    h, w = left.shape
    a, b = census(left), census(right)
    volume = np.full((h, w, count), 60, dtype=np.uint8)
    for index, shift in enumerate(range(lower, lower + count)):
        start_a, start_b = max(shift, 0), max(-shift, 0)
        overlap = w - abs(shift)
        volume[:, start_a:start_a + overlap, index] = np.bitwise_count(
            a[:, start_a:start_a + overlap] ^ b[:, start_b:start_b + overlap])
    return volume


def four_path_sgm(costs, p1=3, p2=18):
    combined = np.zeros_like(costs, dtype=np.uint16)
    for axis in (0, 1):
        ordered = np.swapaxes(costs, 0, axis)
        sums = np.swapaxes(combined, 0, axis)
        for step in (1, -1):
            values, totals = ordered[::step], sums[::step]
            previous = values[0].astype(np.uint16)
            totals[0] += previous
            for index in range(1, len(values)):
                best_previous = previous.min(axis=-1, keepdims=True)
                best = np.minimum(previous, best_previous + p2)
                best[:, 1:] = np.minimum(best[:, 1:], previous[:, :-1] + p1)
                best[:, :-1] = np.minimum(best[:, :-1], previous[:, 1:] + p1)
                previous = values[index] + best - best_previous
                totals[index] += previous
    return combined


class DenseCensus:
    @staticmethod
    def predict(left, right):
        gray = lambda image: cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        lower, count = search_range(left.shape[1])
        values = four_path_sgm(costs_for(gray(left), gray(right), lower, count))
        best = values.argmin(axis=-1)
        yy, xx = np.indices(best.shape)
        peak = values[yy, xx, best].astype(np.float32)
        previous = values[yy, xx, np.maximum(best - 1, 0)].astype(np.float32)
        following = values[yy, xx, np.minimum(best + 1, count - 1)].astype(np.float32)
        curvature = previous - 2 * peak + following
        fractions = np.divide(.5 * (previous - following), curvature, out=np.zeros_like(peak),
                              where=(best > 0) & (best < count - 1) & (curvature > 0))
        for delta in (-1, 0, 1):
            values[yy, xx, np.clip(best + delta, 0, count - 1)] = 10000
        gap = values.min(axis=-1) - peak
        disparity = best + lower + np.clip(fractions, -.5, .5)
        valid = (gap >= 5) & (xx - disparity >= 2) & (xx - disparity < best.shape[1] - 2)
        return np.where(valid, disparity, np.nan).astype(np.float32)

    def predict_pair(self, left, right, offset, cancel, progress):
        return self.predict(left, right), self.predict(right[:, ::-1], left[:, ::-1])[:, ::-1]


def main():
    cv2.setNumThreads(2)
    verifier = DenseCensus()
    rng = np.random.default_rng(42)
    gray = cv2.GaussianBlur(rng.integers(30, 226, (192, EYE_WIDTH), dtype=np.uint8), (3, 3), 0)
    left = np.repeat(gray[..., None], 3, axis=2)
    for shift in (-13, 8):
        right = np.roll(left, -shift, axis=1)
        disparity = verifier.predict(left, right)[15:-15, 110:-110]
        cover = np.isfinite(disparity)
        print("DENSE_CONTROL " + json.dumps(dict(
            shift=shift, coverage=float(cover.mean()),
            median=float(np.nanmedian(disparity)),
        )), flush=True)
        assert cover.mean() > .8 and np.nanmedian(np.abs(disparity - shift)) < .6
    for label, index in FIXTURES:
        (left, right), (far, near) = synthesize(label, index)
        truth = synthetic_reference(label, far, near)
        physical = [round(v * 1000 / WIDTH, 3) for v in (far, near)] if label != "textureless_far" else None
        row, _, _ = measure(verifier, *resize_inputs(left, right, truth), physical_ends=physical)
        row.pop("offset")
        print("DENSE_CASE " + json.dumps(dict(group=label, index=index, **row)), flush=True)
    left, right, gt = read_public()
    assert left.shape == right.shape and gt.shape == left.shape[:2] and gt.shape[0] == 1110
    truth = gt.astype(np.float32)
    lo = cv2.erode(truth, np.ones((5, 5), np.uint8))
    hi = cv2.dilate(truth, np.ones((5, 5), np.uint8))
    truth[(lo == 0) | (hi - lo > 3)] = np.nan
    row, _, _ = measure(verifier, *resize_inputs(left, right, truth))
    row.pop("offset")
    print("DENSE_CASE " + json.dumps(dict(group="aloe_reference", **row)), flush=True)


if __name__ == "__main__":
    main()
