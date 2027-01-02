from __future__ import annotations

import unittest
import tempfile
from pathlib import Path
import cv2
import numpy as np

from stereofine.disparity import analyze_horizontal_disparity
from stereofine.endpoints import current_markers, locate_endpoints, to_master
from stereofine.framing import compute_auto_near_framing
from stereofine.geometry import crop_shifted_pair_to_overlap
from stereofine.near_point import supported_near_edge, verify_patch
from stereofine.state import PairState


class NearPointTests(unittest.TestCase):
    def test_marker_prefers_spatially_supported_matches_near_the_measurement(self):
        width, height = 1000, 180
        near = supported_near_edge([
            dict(x=400, y=130, disparity_px=32.0),
            dict(x=410, y=132, disparity_px=32.0),
            dict(x=720, y=22, disparity_px=32.5),
        ], 32.5, width)
        self.assertTrue(near['confirmed'])
        endpoints = locate_endpoints((height, width), near, {}, -20.0, near['edge_permille'])
        marker = endpoints['markers']['near']
        self.assertGreater(marker['left'][1], 0.7)
        self.assertFalse(marker['tentative'])
        self.assertEqual(marker['target_permille'], 32.5)

        state = PairState()
        state.disparity.valid = True
        state.disparity.endpoints = to_master(endpoints, state, (height, width), width / height)
        self.assertIn('near', current_markers(state))
        state.disparity.endpoints['version'] = 2
        self.assertEqual(current_markers(state), {})

        unconfirmed = supported_near_edge([dict(x=720, y=22, disparity_px=32.5)], 32.5, width)
        empty = locate_endpoints((height, width), unconfirmed, {}, -20.0, 32.5)
        state.disparity.endpoints = to_master(empty, state, (height, width), width / height)
        self.assertGreater(state.disparity.endpoints['version'], 2)
        self.assertEqual(current_markers(state), {})

    def test_single_extreme_does_not_override_corroborated_surface(self):
        points = [dict(x=100, y=100, disparity_px=10.), dict(x=110, y=100, disparity_px=10.),
                  dict(x=400, y=300, disparity_px=100.)]
        result = supported_near_edge(points, 10, 1000)
        self.assertEqual(result["edge_permille"], 10)
        self.assertTrue(result["unsupported_extreme"])

    def test_small_confirmed_surface_gets_measurement_margin(self):
        result = supported_near_edge([dict(x=100, y=100, disparity_px=30.),
                                      dict(x=110, y=100, disparity_px=30.)], 10, 1000)
        self.assertEqual(result["edge_permille"], 30.5)

    def test_flat_or_repeating_ambiguous_patch_is_rejected(self):
        flat = np.zeros((80, 160), np.uint8)
        self.assertIsNone(verify_patch(flat, flat, 80, 40))
        repeated = np.tile(np.array([0, 80, 190, 255, 190, 80, 0, 20], np.uint8), (80, 20))
        self.assertIsNone(verify_patch(repeated, repeated, 80, 40))

    @staticmethod
    def layered_scene(width, *, weak=False, periodic=False, disparity=40):
        # Independent foreground and middle plane. The middle plane alone
        # yields a plausible yet falsely green range if the front is lost.
        rng = np.random.default_rng(width+350)
        left = cv2.GaussianBlur(rng.integers(0, 256, (480, 720), dtype=np.uint8), (3, 3), 0)
        right = cv2.warpAffine(left, np.float32([[1, 0, -8], [0, 1, 0]]), (720, 480))
        patch = rng.integers(0, 256, (32, width), dtype=np.uint8)
        if weak:
            patch = 120 + patch//16
        if periodic:
            patch[:] = (np.arange(width) % 6 < 3)*215 + 20
        middle = np.random.default_rng(6350+width).integers(0, 256, (116, 160), dtype=np.uint8)
        for image, dx, shift in ((left, 0, 0), (right, disparity, 16)):
            image[225:257, 350-dx:350+width-dx] = patch
            image[70:186, 270-shift:430-shift] = middle
        return tuple(np.repeat(a[..., None], 3, axis=2) for a in (left, right))

    def test_thin_foreground_survives_framing_and_final_measurement(self):
        pair = self.layered_scene(6)
        result = analyze_horizontal_disparity(*pair, 1500)
        self.assertAlmostEqual(result['high_edge_permille']*.72, 40.5, delta=.6)
        self.assertEqual(result['traffic'], 'red')
        self.assertTrue(result['endpoint_assessment']['near_supported'])
        near = compute_auto_near_framing(high_edge_permille=result['high_edge_permille'],
                                         base_width_px=720, ready=True)
        left, right, _ = crop_shifted_pair_to_overlap(*pair, near.offset_x_px, 0)
        self.assertGreaterEqual(near.offset_x_px-40, .003*left.shape[1])
        final = analyze_horizontal_disparity(left, right, 1500)
        self.assertEqual(final['traffic'], 'red')
        self.assertAlmostEqual(final['deviation_permille'], 32000/left.shape[1], delta=1.5)

    def test_weak_texture_recovers_detail_without_moving_percentiles(self):
        result = analyze_horizontal_disparity(*self.layered_scene(34, weak=True), 1500)
        self.assertAlmostEqual(result['high_edge_permille']*.72, 40.5, delta=.6)
        self.assertAlmostEqual(result['disparity_percentiles_permille']['99']*.72, 16., delta=.5)
        self.assertAlmostEqual(result['disparity_percentiles_permille']['1']*.72, 8., delta=.5)

    def test_large_weak_foreground_is_checked_even_when_absent_from_p99(self):
        rng = np.random.default_rng(100)
        background = cv2.GaussianBlur(rng.integers(10, 246, (480, 860), np.uint8), (3, 3), 0)
        left, right = background[:, 70:790].copy(), background[:, 55:775].copy()
        # A low-contrast surface covers 5% of the view at +15 px, background at -15 px.
        patch = 120 + rng.integers(0, 256, (131, 131), np.uint8) // 16
        left[175:306, 295:426] = right[175:306, 280:411] = patch
        right = np.clip(right * .95 + 3 + rng.normal(0, 1.3, right.shape), 0, 255).astype(np.uint8)
        pair = [np.repeat(image[..., None], 3, axis=2) for image in (left, right)]
        result = analyze_horizontal_disparity(*pair, 1500)
        self.assertAlmostEqual(result['disparity_percentiles_permille']['99'] * .72, -15, delta=.5)
        self.assertAlmostEqual(result['high_edge_permille'] * .72, 15, delta=1)

    def test_periodic_surface_requires_review_without_forcing_a_new_shift(self):
        from stereofine.disparity_review import needs_disparity_review
        q = analyze_horizontal_disparity(*self.layered_scene(6, periodic=True, disparity=30), 1500)
        self.assertTrue(needs_disparity_review(q))
        self.assertIn('nearer_surface_unresolved', q['uncertain_reasons'])
        self.assertAlmostEqual(q['high_edge_permille']*.72, 16., delta=.5)
        self.assertFalse(q['endpoint_assessment']['near_supported'])
        self.assertTrue(q['endpoint_assessment']['far_supported'])
        self.assertFalse(q['endpoint_assessment']['range_confirmed'])

    def test_inconsistent_native_evidence_cannot_extend_the_near_edge(self):
        from stereofine.near_point import audit_nearer_surfaces
        left, right = (a[..., 0] for a in self.layered_scene(6))
        field = np.zeros_like(left, dtype=np.float32)
        field[225:257, 350:356] = 40
        baseline = supported_near_edge([], 16., 720)
        native = [cv2.resize(a, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST) for a in (left, right)]
        def check(pair):
            return audit_nearer_surfaces(left, right, field, field > 0, baseline, *pair)[0]
        self.assertGreater(check(native)['edge_permille']*.72, 39.)
        self.assertIs(check((native[0], np.zeros_like(native[1]))), baseline)
        self.assertIs(check([np.full_like(a, 128) for a in native]), baseline)
        self.assertAlmostEqual(baseline['edge_permille']*.72, 16.)

    @staticmethod
    def scene(near_disparity=30):
        rng = np.random.default_rng(236)
        h, w = 480, 720
        left = cv2.GaussianBlur(rng.integers(0, 256, (h, w), dtype=np.uint8), (3, 3), 0)
        right = cv2.warpAffine(left, np.float32([[1, 0, -8], [0, 1, 0]]), (w, h))
        patch = rng.integers(0, 256, (32, 34), dtype=np.uint8)
        left[420:452, 650:684] = patch
        right[420:452, 650-near_disparity:684-near_disparity] = patch
        return left, right

    def test_tiny_near_object_in_former_search_rim_is_framed_behind_window(self):
        # This object occupies 0.32% of the image: a global P99 cannot select it.
        left, right = self.scene()
        result = analyze_horizontal_disparity(np.repeat(left[..., None], 3, axis=2),
                                              np.repeat(right[..., None], 3, axis=2), 720)
        self.assertTrue(result["ready"])
        self.assertGreater(result["high_edge_permille"], 40)
        self.assertLess(result["high_edge_permille"], 44)
        near = compute_auto_near_framing(high_edge_permille=result["high_edge_permille"],
                                         base_width_px=720, ready=True)
        l, r, _ = crop_shifted_pair_to_overlap(left, right, near.offset_x_px, 0)
        point = verify_patch(l, r, 666-near.offset_x_px, 436)
        self.assertIsNotNone(point)
        self.assertLessEqual(point["disparity_px"] * 1000 / l.shape[1], -3.)

    def test_dense_search_and_boundary_warnings_cover_both_directions(self):
        left = cv2.GaussianBlur(np.random.default_rng(411).integers(
            10, 246, (360, 1000), np.uint8), (3, 3), 0)
        right = np.empty_like(left)
        for offset in (70, 90):
            for i, shift in enumerate((-offset, 0, offset)):
                rows = slice(i*120, (i+1)*120)
                right[rows] = cv2.warpAffine(left[rows],
                    np.float32([[1, 0, -shift], [0, 1, 0]]), (1000, 120), borderValue=127)
            result = analyze_horizontal_disparity(
                *(np.repeat(a[..., None], 3, axis=2) for a in (left, right)), 1500)
            if offset == 70:
                self.assertEqual(result['search_limit_edges'], [])
                self.assertAlmostEqual(result['low_edge_permille'], -70., delta=.5)
                self.assertAlmostEqual(result['high_edge_permille'], 70., delta=.5)
            else:
                self.assertEqual(set(result['search_limit_edges']), {'near', 'far'})
                self.assertIn('disparity_search_limit', result['uncertain_reasons'])
                self.assertFalse(any(result['endpoint_assessment'].values()))

    def test_large_verified_disparity_exposes_search_limit(self):
        left, right = self.scene(80)
        result = analyze_horizontal_disparity(np.repeat(left[..., None], 3, axis=2),
                                              np.repeat(right[..., None], 3, axis=2), 720)
        self.assertIn("disparity_search_limit", result["uncertain_reasons"])
        self.assertGreater(result["high_edge_permille"], 100)

    def test_confirmed_near_framing_survives_real_sidecar_cache_roundtrip(self):
        from stereofine.processing import process_source
        from stereofine.sources import source_from_pair
        left, right = self.scene()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = [root / "scene_l.png", root / "scene_r.png"]
            for path, pixels in zip(paths, (left, right)):
                cv2.imwrite(str(path), pixels)
            source = source_from_pair(*paths, root)
            first = process_source(source)
            second = process_source(source)
            self.assertTrue(second.alignment_from_cache)
            self.assertTrue(second.disparity_from_cache)
            # Cached endpoints now describe the final framed crop, rather than
            # its raw pre-framing disparity. The small near object stays behind
            # the window and the automatic placement survives unchanged.
            self.assertLessEqual(second.state.current_scene_positions_permille()[0], -3.)
            self.assertGreater(second.state.framing.auto_near_shift_permille, 40)
            self.assertEqual(first.state.framing.auto_near_offset_x_px, second.state.framing.auto_near_offset_x_px)

    def test_disparity_pipeline_change_discards_old_auto_shift_but_keeps_edits(self):
        from stereofine.processing import process_source
        from stereofine.sources import source_from_pair
        from stereofine.session import browse_source
        import json
        left, right = self.scene()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = [root / "scene_l.png", root / "scene_r.png"]
            for path, pixels in zip(paths, (left, right)):
                cv2.imwrite(str(path), pixels)
            source = source_from_pair(*paths, root)
            process_source(source)
            payload = json.loads(source.sidecar_path.read_text())
            payload["pipeline"]["disparity"] = "sf-disparity-2"
            payload["manual"] = {"delta_x_px": 7}
            payload["favorite"] = True
            payload["floating_window"] = {"right_permille": 4}
            payload["framing"]["auto_near_offset_x_px"] = 9999
            source.sidecar_path.write_text(json.dumps(payload))
            browsed = browse_source(source)
            self.assertTrue(browsed.state.alignment.valid)
            self.assertFalse(browsed.state.disparity.valid)
            self.assertIsNone(browsed.state.framing.auto_near_offset_x_px)
            self.assertEqual(browsed.state.manual.delta_x_px, 7)
            self.assertTrue(browsed.state.favorite)
            refreshed = process_source(source)
            self.assertTrue(refreshed.alignment_from_cache)
            self.assertFalse(refreshed.disparity_from_cache)
            self.assertTrue(refreshed.state.favorite)
            self.assertEqual(refreshed.state.manual.delta_x_px, 7)
            self.assertEqual(refreshed.state.floating_window.right_permille, 4)
            self.assertNotEqual(refreshed.state.framing.auto_near_offset_x_px, 9999)
            cached = process_source(source)
            self.assertTrue(cached.alignment_from_cache)
            self.assertTrue(cached.disparity_from_cache)


if __name__ == "__main__":
    unittest.main()
