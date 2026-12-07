"""Exercise the presentation rules using the frozen 1.4 calibration scenes."""
import json
import runpy
import sys
from collections import Counter

import cv2

from stereofine.disparity import analyze_horizontal_disparity
from stereofine.disparity_review import needs_disparity_review

reference = runpy.run_path(sys.argv[1])
synthesize = reference["synthesize"]
cv2.setNumThreads(2)
summary = Counter()
for condition in reference["CONDITIONS"]:
    for index in range(len(reference["REGULAR_SPANS_PX"])):
        (left, right), _ = synthesize(condition, index)
        result = analyze_horizontal_disparity(left, right, 1000)
        review = needs_disparity_review(result)
        if result.get("status") == "uncertain" and not review:
            summary["removed_warnings"] += 1
        if review:
            summary["requires_review"] += 1
        print("REVIEW " + json.dumps(dict(
            condition=condition, index=index, span=result.get("deviation_permille"),
            reasons=result.get("uncertain_reasons"), review=review)), flush=True)
        if condition == "low_contrast_far":
            assert not review, (condition, index, result["uncertain_reasons"])
        if condition == "beyond_search_limit" or (condition == "small_far_extension" and index == 2):
            assert review, (condition, index, result["uncertain_reasons"])
print("REVIEW_SUMMARY " + json.dumps(summary), flush=True)
