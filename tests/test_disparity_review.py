"""Regression checks for the same warning in preview, reports and saved pairs."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from stereofine.disparity_review import needs_disparity_review
from stereofine.processing import ProcessedSource, _store_disparity_result
from stereofine.reports import write_analysis_report
from stereofine.state import DisparityState, PairState
from stereofine.status import build_status_sections


def measurement(span=33.0, *, extension=None):
    reasons = ["far_edge_unconfirmed"] if extension is None else ["far_edge_outside_estimate"]
    far = {"confirmed": extension is not None, "unsupported_extreme": False,
           "maximum_supported_px": None if extension is None else 10 + extension}
    return dict(ready=True, status="uncertain", traffic="gray", analysis_width=1000,
                low_edge_permille=-10., high_edge_permille=span - 10., deviation_permille=span,
                deviation_permille_0_5_99_5=span, uncertain_reasons=reasons,
                near_confirmation={"confirmed": True, "unsupported_extreme": False},
                far_confirmation=far)


class DisparityReviewTests(unittest.TestCase):
    def test_confirmed_contradiction_depends_on_magnitude_and_traffic_boundary(self):
        for span, extension, review in ((33, 2, True), (39, 2, True), (46, 2, False),
                                        (24, 1, False), (50, 5.5, True)):
            with self.subTest(span=span, extension=extension):
                self.assertEqual(needs_disparity_review(measurement(span, extension=extension)), review)

    def test_evidence_gaps_and_legacy_results_remain_conservative(self):
        weak = measurement(28)
        self.assertFalse(needs_disparity_review(weak))
        for changes in ({"far_confirmation": {"confirmed": False, "unsupported_extreme": True}},
                        {"near_confirmation": {"confirmed": False}},
                        {"warning_reasons": ["low_valid_area_warning"]},
                        {"uncertain_reasons": ["disparity_search_limit"]},
                        {"deviation_permille_0_5_99_5": 35}):
            with self.subTest(changes=changes):
                self.assertTrue(needs_disparity_review(dict(weak, **changes)))
        legacy = DisparityState(total_permille=28, valid=True, uncertain=True,
                                traffic="gray", status="uncertain")
        self.assertTrue(legacy.needs_review)
        self.assertEqual(legacy.displayed_classification, ("uncertain", "gray"))

    def test_preview_report_and_sidecar_share_the_review_decision(self):
        for result, expected in ((measurement(28), ("ok", "green")),
                                 (measurement(33, extension=2), ("uncertain", "gray"))):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as work:
                source = SimpleNamespace(display_name="pair.jpg")
                state = PairState()
                _store_disparity_result(state, result, basis={}, base_width_px=1000,
                                        update_framing=False)
                saved = state.to_sidecar(source={})
                reopened = PairState.from_sidecar(saved)
                for current in (state, reopened):
                    record = ProcessedSource(source, None, current, None, False, False).analysis_record
                    self.assertTrue(current.disparity.uncertain)
                    self.assertEqual(current.disparity.total_permille, result["deviation_permille"])
                    self.assertEqual((record.status, record.traffic), expected)
                    sections = build_status_sections(current, input_text="pair.jpg")
                    shown = any(row.role == "warning" for section in sections for row in section.rows)
                    self.assertEqual(shown, record.uncertain)
                    report = write_analysis_report(Path(work) / "report.txt", [record], language="de")
                    self.assertEqual("bitte mit M prüfen" in report.read_text(encoding="utf-8-sig"), shown)

    def test_alignment_warning_survives_reload_independently_of_deviation(self):
        state = PairState()
        state.alignment.valid = state.alignment.needs_review = True
        _store_disparity_result(state, measurement(28), basis={}, base_width_px=1000,
                                update_framing=False)
        reopened = PairState.from_sidecar(state.to_sidecar(source={}))
        source = SimpleNamespace(display_name="pair.jpg")
        record = ProcessedSource(source, None, reopened, None, False, False).analysis_record
        self.assertTrue(record.alignment_needs_review)
        self.assertFalse(record.uncertain)
        self.assertEqual(record.traffic, "green")
        with tempfile.TemporaryDirectory() as work:
            for language, warning in (("de", "Höhenversatz"), ("en", "Vertical mismatch")):
                sections = build_status_sections(reopened, input_text="pair.jpg", language=language)
                self.assertIn(warning, sections[1].rows[0].value)
                report = write_analysis_report(Path(work) / "report.txt", [record], language=language)
                self.assertIn(warning, report.read_text(encoding="utf-8-sig"))
