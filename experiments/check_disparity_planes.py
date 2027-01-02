"""Reproducible two-plane benchmark with real occlusion, no photo or sidecar I/O.

Run from a source checkout with PYTHONPATH=src. Each line is a separate
measurement, with the analytical ground truth in whole-image permille.
"""
import argparse
import json

import cv2
import numpy as np

from stereofine.disparity import analyze_horizontal_disparity
from stereofine.disparity_review import needs_disparity_review


def cases(native):
    rng = np.random.default_rng(413)
    if native:
        w, h, extra, start = 3000, 1300, 500, 200
        near, far, x, top, bottom = 75, -23, 1750, 200, 1075
        kernel, sigma, gain = 7, 1.6, 4
        widths, shifts, caps = (20, 12, 8, 80), (0, 83, 84, 85, 86), (1500,)
    else:
        w, h, extra, start = 1200, 520, 250, 100
        near, far, x, top, bottom = 30, -9, 700, 80, 430
        kernel, sigma, gain = 5, .95, 2.5
        widths, shifts, caps = (285, 32, 8), (0, 34, 35, 36), (800, 1000, 1200)

    def texture():
        noise = rng.uniform(0, 255, (h, w+extra)).astype(np.float32)
        blurred = cv2.GaussianBlur(noise, (kernel, kernel), sigma)
        gray = np.clip((blurred-128)*gain+128, 0, 255).astype('uint8')
        return cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)

    background, foreground = texture(), texture()
    for width in widths:
        for shift in shifts:
            origin = start+far-shift
            left = background[:, start:start+w].copy()
            right = background[:, origin:origin+w].copy()
            xr = x-near+shift
            left[top:bottom, x:x+width] = foreground[top:bottom, x:x+width]
            right[top:bottom, xr:xr+width] = foreground[top:bottom, x:x+width]
            for cap in caps:
                yield left, right, dict(width=width, dx=shift, k=cap,
                    expectedN=(near-shift)*1000/w, expectedF=(far-shift)*1000/w,
                    expectedD=(near-far)*1000/w)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native', action='store_true', help='3000 px input, 1500 px analysis')
    args = parser.parse_args()
    cv2.setNumThreads(3)
    for left, right, record in cases(args.native):
        result = analyze_horizontal_disparity(left, right, record['k'])
        if not result.get('ready'):
            raise RuntimeError(f'Measurement failed for {record}')
        record.update(n=float(result['high_edge_permille']), f=float(result['low_edge_permille']),
                      d=float(result['deviation_permille']), review=bool(needs_disparity_review(result)),
                      flags=result['uncertain_reasons'])
        print(json.dumps(record, allow_nan=False), flush=True)


if __name__ == '__main__':
    main()
