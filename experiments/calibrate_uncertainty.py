"""Evaluate the uncertainty signal on geometry with known disparity."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from stereofine.config import DEVIATION_GREEN_MAX_PERMILLE, DEVIATION_ORANGE_MAX_PERMILLE
from stereofine.disparity import analyze_horizontal_disparity

WIDTH, HEIGHT = 1200, 504
REGULAR_SPANS_PX = (29, 37, 39, 43, 47, 51, 62)
CONDITIONS = ("clear", "blank_sky_with_landmarks", "low_contrast_far", "exposure_and_occlusion",
              "small_near_surface", "small_far_extension", "textureless_far", "beyond_search_limit")


def texture(rng, shape):
    pixels = rng.integers(30, 225, shape, dtype=np.uint8)
    return cv2.GaussianBlur(pixels, (3, 3), 0)


def synthesize(condition, index):
    rng = np.random.default_rng(20261207 + index)
    far, middle = -19, 0
    if condition == "beyond_search_limit":
        far = -127 - 3 * index
    near = -19 + REGULAR_SPANS_PX[index]
    left = texture(rng, (HEIGHT, WIDTH))
    right = texture(rng, (HEIGHT, WIDTH))
    for band, disparity in enumerate((far, middle, near)):
        start, stop = band * (HEIGHT // 3), (band + 1) * (HEIGHT // 3)
        if band == 0:
            if condition in {"blank_sky_with_landmarks", "exposure_and_occlusion", "textureless_far"}:
                original = left[start:stop].copy()
                left[start:stop] = 146
                if condition != "textureless_far":
                    left[start + 38:stop - 26, 142:279] = original[38:-26, 142:279]
                    left[start + 22:stop - 45, 796:887] = original[22:-45, 796:887]
            elif condition == "low_contrast_far":
                left[start:stop] = np.rint(146 + (left[start:stop].astype(float) - 128) * 0.18)
        if band == 2 and condition == "small_near_surface":
            # Use middle-plane correspondence across the band, then insert
            # one small near surface visible in both views.
            right[start:stop] = left[start:stop]
            start, stop = start + 40, start + 89
            left_start, count = 167, 130
            right_start = left_start - disparity
            left[start:stop, left_start:left_start + count] = texture(rng, (stop - start, count))
        else:
            left_start, right_start = max(disparity, 0), max(-disparity, 0)
            count = WIDTH - abs(disparity)
        right[start:stop, right_start:right_start + count] = left[start:stop, left_start:left_start + count]
    if condition == "small_far_extension":
        # A visible, independently textured patch is farther away than
        # the surrounding background and occupies less than 1% of the frame.
        far -= index + 1
        x, y = 538, 63
        patch = texture(rng, (48, 62))
        left[y:y + 48, x:x + 62] = patch
        target = x - far
        right[y:y + 48, target:target + 62] = patch
    if condition == "exposure_and_occlusion":
        right[24:132, 160:306] = texture(rng, (108, 146))
        right = np.rint(right.astype(float) * 0.73 + 27).astype(np.uint8)
    return tuple(np.repeat(image[:, :, None], 3, axis=2) for image in (left, right)), (far, near)


def traffic(span):
    if span <= DEVIATION_GREEN_MAX_PERMILLE:
        return "green"
    if span <= DEVIATION_ORANGE_MAX_PERMILLE:
        return "orange"
    return "red"


def assess(condition, index):
    (left, right), endpoints = synthesize(condition, index)
    expected_far, expected_near = (value * 1000 / WIDTH for value in endpoints)
    expected_span = expected_near - expected_far
    result = analyze_horizontal_disparity(left, right, 1000)
    row = dict(condition=condition, index=index,
               reference=[round(expected_far, 4), round(expected_near, 4)],
               reference_span=round(expected_span, 4), reference_traffic=traffic(expected_span),
               assessable_far=condition != "textureless_far",
               uncertain=result["status"] == "uncertain",
               reasons=result.get("uncertain_reasons", []))
    if result["ready"]:
        far, near, span = (result[k] for k in ("low_edge_permille", "high_edge_permille", "deviation_permille"))
        row.update(estimated=[round(far, 4), round(near, 4)], span=round(span, 4),
                   far_error=round(abs(far - expected_far), 4), near_error=round(abs(near - expected_near), 4),
                   span_error=round(abs(span - expected_span), 4), numeric_traffic=traffic(span))
    return row


def summarize(rows):
    comparable = [row for row in rows if "span" in row and row["assessable_far"]]
    warned = [row for row in comparable if row["uncertain"]]
    routine = [row for row in comparable if row["condition"] != "beyond_search_limit"]
    unknown = [row for row in rows if not row["assessable_far"]]
    reason_summary = {}
    for reason in sorted({reason for row in comparable for reason in row["reasons"]}):
        matching = [row for row in comparable if reason in row["reasons"]]
        reason_summary[reason] = dict(
            cases=len(matching),
            spans_within_2=sum(row["span_error"] <= 2 for row in matching),
            spans_over_5=sum(row["span_error"] > 5 for row in matching),
            differing_traffic=sum(row["reference_traffic"] != row["numeric_traffic"] for row in matching),
        )
    return dict(
        total=len(rows), known_geometry=len(comparable), known_geometry_routine=len(routine),
        known_geometry_warned=len(warned),
        known_geometry_routine_warned=sum(row["uncertain"] for row in routine),
        known_within_span={tol: sum(row["span_error"] <= tol for row in comparable) for tol in (1, 2, 5)},
        warned_within_span={tol: sum(row["span_error"] <= tol for row in warned) for tol in (1, 2, 5)},
        warned_within_both_endpoints_2=sum(max(row["far_error"], row["near_error"]) <= 2 for row in warned),
        warned_within_span_2_and_same_traffic=sum(
            row["span_error"] <= 2 and row["reference_traffic"] == row["numeric_traffic"] for row in warned),
        large_error_without_warning=sum(row["span_error"] > 5 and not row["uncertain"] for row in comparable),
        traffic_disagreement=sum(row["reference_traffic"] != row["numeric_traffic"] for row in comparable),
        traffic_disagreement_with_warning=sum(row["reference_traffic"] != row["numeric_traffic"] for row in warned),
        unmeasurable_far_cases=len(unknown),
        unmeasurable_far_warned=sum(row["uncertain"] for row in unknown),
        group_counts=dict(Counter(row["condition"] for row in rows)),
        by_reason=reason_summary,
    )


def main():
    cv2.setNumThreads(2)
    rows = []
    for condition in CONDITIONS:
        for index in range(len(REGULAR_SPANS_PX)):
            row = assess(condition, index)
            rows.append(row)
            print("CASE " + json.dumps(row), flush=True)
    summary = summarize(rows)
    print("SUMMARY " + json.dumps(summary), flush=True)
    Path("warning-calibration.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n",
                                                encoding="utf-8")


if __name__ == "__main__":
    main()
