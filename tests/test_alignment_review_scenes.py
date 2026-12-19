"""Check the SIFT review decision against independent 3D scene controls."""
import unittest

import numpy as np

from experiments.synthetic_vergence import CASES, cameras, controls, measured_render, render_scene, scene
from stereofine.alignment import analyze_pair_features


class AlignmentReviewSceneTests(unittest.TestCase):
    def test_sift_review_matches_the_rendered_alignment(self):
        planes = scene()
        expected = {"01_convergent_0p5": False, "04_convergent_8_stress": True}
        for case in CASES:
            if case["name"] not in expected:
                continue
            with self.subTest(scene=case["name"]):
                pair_cameras = cameras(case)
                (left, a), (right, b) = [render_scene(planes, cam) for cam in pair_cameras]
                _, lp, rp, _ = controls(planes, pair_cameras, [a, b])
                result = analyze_pair_features(left, right, "SIFT", 1500)
                _, p, q, valid = measured_render(left, right, result["correction"], lp, rp)
                self.assertGreater(valid.sum(), 100)
                p95 = np.percentile(np.abs(q[valid, 1] - p[valid, 1]), 95)
                if expected[case["name"]]:
                    # A future fit that actually corrects the stress pair should pass.
                    self.assertEqual(result["alignment_needs_review"], p95 > 5)
                else:
                    self.assertLess(p95, 1)
                    self.assertFalse(result["alignment_needs_review"])
