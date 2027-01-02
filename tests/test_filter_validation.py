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

    def test_local_edge_gain_requires_native_confirmation(self):
        # Both checkerboard folds have a small set of badly displaced rim
        # features, while coarse localisation is noisy in the interior.
        x, y = np.meshgrid(np.arange(12, 1188, 24), np.arange(12, 788, 24))
        left = np.column_stack((x.ravel(), y.ravel())).astype(float)
        shape = (800, 1200)
        right = left + [8., 4.]
        coarse = (left, right, shape, .25)
        native = (left, right, shape, 1.)
        fold = np.floor((left + right) / 128).astype(int).sum(axis=1) % 2
        edge = left[:, 0] < 220
        baseline, candidate = result(), result(-4)
        # Isolate the admission decision from fitting and the point tracker.
        def residual(correction, p, q, shape, scale):
            if scale == 1.:
                return np.full(len(p), 0.1 if correction["vertical_shift_px"] else 4.)
            target = np.where(edge, 5., 1.)
            if correction["vertical_shift_px"]:
                target = np.where(edge, 2., 2.)
            return scale * target

        with patch.object(filter_validation, "corrected_point_residuals", side_effect=residual):
            self.assertFalse(filter_validation.improves_alignment(baseline, candidate, lambda: coarse))
            self.assertTrue(filter_validation.improves_alignment(
                baseline, candidate, lambda: coarse, lambda _: native))
            self.assertFalse(filter_validation.improves_alignment(
                baseline, candidate, lambda: coarse, lambda _: coarse))
            sparse = (left[fold == 0], right[fold == 0], shape, 1.)
            self.assertFalse(filter_validation.improves_alignment(
                baseline, candidate, lambda: coarse, lambda _: sparse))
            edge &= fold == 0
            self.assertFalse(filter_validation.improves_alignment(
                baseline, candidate, lambda: coarse, lambda _: self.fail("one-sided edge gain")))

    def test_analysis_coordinates_match_resized_pixels_at_width_limit(self):
        for width in (2999, 3000, 3001, 3002):
            image = np.zeros((40, width, 3), dtype=np.uint8)
            left, right, scale = alignment.resize_pair_for_analysis(image, image, 3000)
            self.assertEqual(left.shape, right.shape)
            self.assertEqual(left.shape[1], min(width, 3000))
            self.assertAlmostEqual(scale, left.shape[1] / width)

    def test_warning_does_not_change_fit_width(self):
        rng = np.random.default_rng(42)
        image = rng.integers(0, 256, (360, 1800, 3), dtype=np.uint8)
        warned = result(zones=(0, 8))
        with patch.object(alignment, "resize_pair_for_analysis",
                          wraps=alignment.resize_pair_for_analysis) as resize, patch.object(
                    alignment, "_analyze_matched_points", return_value=warned), patch(
                    "stereofine.alignment_refinement.refine_alignment", return_value=warned), patch(
                    "stereofine.lens_refinement.refine_residual_field", return_value=warned):
            with patch("cv2.ORB_create", side_effect=AssertionError("Unexpected detector")):
                chosen = alignment.analyze_pair_features(image, image, "AKAZE", 3000)
        self.assertEqual(chosen["correction"]["filter_selection"]["method"], "AKAZE")
        self.assertTrue(chosen["alignment_needs_review"])
        self.assertEqual(chosen["correction"]["filter_selection"]["width"], 1800)
        self.assertEqual([call.args[2] for call in resize.call_args_list], [3000])

    def test_old_sidecar_recalculates_alignment_with_and_without_manual_geometry(self):
        current = SidecarDocument().pipeline
        for geometry, suffix in ((False, ""), (True, "-geometry-1")):
            saved = dict(current, alignment="sf-align-8" + suffix)
            self.assertIn("alignment", pipeline_mismatches(saved, geometry=geometry))
            saved["alignment"] = current["alignment"] + suffix
            self.assertNotIn("alignment", pipeline_mismatches(saved, geometry=geometry))
