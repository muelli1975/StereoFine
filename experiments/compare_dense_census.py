"""Research-only comparison of OpenCV's dense Census SGBM with StereoFine."""
from __future__ import annotations

import json
import math

import cv2
import numpy as np

from experiments.calibrate_uncertainty import WIDTH, synthesize
from experiments.compare_wigglinde_stereo import (
    EYE_WIDTH, FIXTURES, measure, read_public, resize_inputs, synthetic_reference,
)


class DenseCensus:
    @staticmethod
    def predict(left, right):
        width = left.shape[1]
        # Follow StereoFine's signed search budget. Translate temporarily
        # because this OpenCV contrib implementation computes positive costs.
        offset = min(192, max(32, round(.08 * width)))
        candidates = math.ceil((2 * offset + 1) / 16) * 16
        padding = candidates + 6
        left_gray = cv2.cvtColor(left, cv2.COLOR_RGB2GRAY)
        right_gray = cv2.cvtColor(right, cv2.COLOR_RGB2GRAY)
        left_pad = cv2.copyMakeBorder(left_gray, 0, 0, padding + offset, padding,
                                      cv2.BORDER_REFLECT_101)
        right_pad = cv2.copyMakeBorder(right_gray, 0, 0, padding, padding + offset,
                                       cv2.BORDER_REFLECT_101)
        matcher = cv2.stereo.StereoBinarySGBM_create(0, candidates, 5, 24, 96, 2, 0, 8, 80, 2)
        matcher.setBinaryKernelType(cv2.stereo.CV_DENSE_CENSUS)
        raw = matcher.compute(left_pad, right_pad)[:, padding + offset:padding + offset + width]
        return np.where(raw >= 0, raw.astype(np.float32) / 16 - offset, np.nan)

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
        print("DENSE_CASE " + json.dumps(dict(group=label, index=index, **row)), flush=True)
    left, right, gt = read_public()
    assert left.shape == right.shape and gt.shape == left.shape[:2] and gt.shape[0] == 1110
    truth = gt.astype(np.float32)
    lo = cv2.erode(truth, np.ones((5, 5), np.uint8))
    hi = cv2.dilate(truth, np.ones((5, 5), np.uint8))
    truth[(lo == 0) | (hi - lo > 3)] = np.nan
    row, _, _ = measure(verifier, *resize_inputs(left, right, truth))
    print("DENSE_CASE " + json.dumps(dict(group="aloe_reference", **row)), flush=True)


if __name__ == "__main__":
    main()
