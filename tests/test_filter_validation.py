import unittest
from unittest.mock import patch

import numpy as np

from stereofine import alignment, filter_validation
from stereofine.sidecar import SidecarDocument, pipeline_mismatches


def result(shift=0, zones=()):
    return {"correction": {"scale": 1., "rotation_deg": 0., "vertical_shift_px": shift,
                           "filter_selection": {"filter": "plane"}},
            "alignment_needs_review": len(zones) >= 2, "review_zones": list(zones)}


class FilterValidationTests(unittest.TestCase):
    def test_requires_improvement_on_both_groups_and_in_warned_regions(self):
        x, y = np.meshgrid(np.arange(12, 1188, 24), np.arange(12, 788, 24))
        left = np.column_stack((x.ravel(), y.ravel())).astype(float)
        right = left + [8, 9]
        shape = (800, 1200)
        baseline = result(zones=(0, 8))
        corrected = result(-9)
        probe = lambda: (left, right, shape, 1.)
        self.assertTrue(filter_validation.improves_alignment(baseline, corrected, probe))
        self.assertFalse(filter_validation.improves_alignment(corrected, result(), probe))
        # A fit that only works on alternate blocks must be rejected.
        split = np.floor((left + right) / 128).astype(int).sum(axis=1) % 2
        right[split == 1, 1] = left[split == 1, 1]
        self.assertFalse(filter_validation.improves_alignment(baseline, corrected, probe))
        empty = lambda: (left[:0], right[:0], shape, 1.)
        self.assertFalse(filter_validation.improves_alignment(baseline, corrected, empty))

    def test_retry_uses_the_same_method_once_only_when_warned(self):
        image = np.zeros((2, 2000, 3), np.uint8)
        for retry, accepted in ((False, False), (True, False), (True, True)):
            first = result(zones=(0, 8) if retry else ())
            second = result(-9)
            with self.subTest(retry=retry, accepted=accepted), patch.object(
                    alignment, "_analyze_at_width", side_effect=[first, second]) as fit, patch.object(
                    filter_validation, "improves_alignment", return_value=accepted):
                chosen = alignment.analyze_pair_features(image, image, "SIFT", 3000)
                self.assertIs(chosen, second if accepted else first)
                calls = [(call.args[2], call.args[3]) for call in fit.call_args_list]
                self.assertEqual(calls, [("SIFT", 3000)] + ([("SIFT", 1500)] if retry else []))

    def test_reserve_failure_keeps_first_fit_and_warning(self):
        image = np.zeros((2, 2000, 3), np.uint8)
        first = result(zones=(0, 8))
        with patch.object(alignment, "_analyze_at_width", side_effect=[first, RuntimeError("no matches")]):
            chosen = alignment.analyze_pair_features(image, image, "AKAZE", 3000)
        self.assertTrue(chosen["alignment_needs_review"])
        self.assertEqual(chosen["correction"]["filter_selection"]["retry"], "fit_unavailable")

    def test_old_sidecar_recalculates_alignment_with_and_without_manual_geometry(self):
        current = SidecarDocument().pipeline
        for geometry, suffix in ((False, ""), (True, "-geometry-1")):
            saved = dict(current, alignment="sf-align-6" + suffix)
            self.assertIn("alignment", pipeline_mismatches(saved, geometry=geometry))
            saved["alignment"] = current["alignment"] + suffix
            self.assertNotIn("alignment", pipeline_mismatches(saved, geometry=geometry))
