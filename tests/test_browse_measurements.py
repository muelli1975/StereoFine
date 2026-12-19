"""Regression cases for browsing with a completed or in-flight endpoint refresh."""
from copy import deepcopy
from pathlib import Path
import queue
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from stereofine.endpoints import ENDPOINT_MARKER_VERSION
from stereofine.gui import StereoFineApp
from stereofine.session import browse_source, save_browsed_state
from stereofine.worker import WorkerMessage, WorkerMessageKind
from tests.test_manual_deviation import measured_state
from tests import test_restart_alignment as fixtures


class BrowseMeasurementTests(unittest.TestCase):
    def setUp(self):
        self.app = app = object.__new__(StereoFineApp)
        app.current = SimpleNamespace(state=measured_state(), loaded_pair=None)
        app.busy_state = 'idle'
        app.show_deviation_points = Mock()
        app.show_deviation_points.get.return_value = True
        app.after = Mock(return_value='timer')
        app.after_cancel = Mock()
        app._measurement_job_id = app._measurement_running_id = None
        app._measurement_session = app._measurement_after_id = app._measurement_basis = None
        app.measurement_worker = Mock()
        app.measurement_worker.start.return_value.job_id = 'job'
        app.measurement_worker.messages = queue.Queue()
        app._render_status = Mock()
        app._preview_pil = None
        app._schedule_state_save = Mock()

    def queue_result(self, kind, payload=None):
        self.app.measurement_worker.messages.put(WorkerMessage('job', kind, payload))

    def test_hiding_and_reshowing_preserves_timer_then_running_job(self):
        app = self.app
        app._schedule_disparity_refresh()
        app.show_deviation_points.get.return_value = False
        app._schedule_disparity_refresh()
        app.after.assert_called_once()
        app.after_cancel.assert_not_called()
        app._run_disparity_refresh()
        app.show_deviation_points.get.return_value = True
        app._schedule_disparity_refresh()
        self.assertEqual(app._measurement_job_id, 'job')
        app.measurement_worker.start.assert_called_once()
        self.assertEqual(app.measurement_worker.cancel_all.call_count, 1)
        result = deepcopy(app.current.state.disparity)
        result.endpoints = dict(version=ENDPOINT_MARKER_VERSION, coordinate_system='aligned_master',
                                aligned_shape=[100, 200], input_aspect=2., markers={})
        self.queue_result(WorkerMessageKind.RESULT, result)
        app._poll_disparity_refresh()
        self.assertFalse(app._needs_endpoint_refresh())
        app._schedule_disparity_refresh()
        app.after.assert_called_once()
        app._schedule_state_save.assert_called_once_with(create_if_missing=False)

    def test_marker_refresh_failure_preserves_measurement(self):
        app = self.app
        for kind in (WorkerMessageKind.RESULT, WorkerMessageKind.ERROR):
            before = deepcopy(app.current.state.disparity)
            app._schedule_disparity_refresh()
            app._run_disparity_refresh()
            failed = deepcopy(before)
            failed.valid = False
            self.queue_result(kind, failed)
            app._poll_disparity_refresh()
            self.assertEqual(before, app.current.state.disparity)
        app._schedule_state_save.assert_not_called()

    def test_queued_result_cannot_overwrite_changed_crop(self):
        app = self.app
        app._schedule_disparity_refresh()
        app._run_disparity_refresh()
        result = deepcopy(app.current.state.disparity)
        app.current.state.framing.crop_zoom_index += 1
        app.current.state.invalidate_disparity_for_framing()
        self.queue_result(WorkerMessageKind.RESULT, result)
        app._poll_disparity_refresh()
        self.assertTrue(app.current.state.disparity.stale)
        app._schedule_state_save.assert_not_called()

    def test_browse_and_revisit_persist_the_outgoing_result(self):
        app = self.app
        with tempfile.TemporaryDirectory() as td:
            source = fixtures.RestartAlignmentTests().source(Path(td))
            app.current = browse_source(source)
            app.current.state = measured_state()
            save_browsed_state(app.current, save_orientation=True)
            app.current = browse_source(source)
            app.sources = [source]
            app._schedule_disparity_refresh()
            app._run_disparity_refresh()
            result = deepcopy(app.current.state.disparity)
            result.endpoints = dict(version=ENDPOINT_MARKER_VERSION, coordinate_system='aligned_master',
                                    aligned_shape=[100, 200], input_aspect=2., markers={})
            self.queue_result(WorkerMessageKind.RESULT, result)
            app._schedule_state_save = StereoFineApp._schedule_state_save.__get__(app)
            app._flush_state_save = StereoFineApp._flush_state_save.__get__(app)
            app._state_dirty = app._state_dirty_can_create_sidecar = False
            app._save_after_id = None
            # Stop once the normal loader has flushed the outgoing session.
            with patch.object(StereoFineApp, '_take_geometry_draft', side_effect=StopIteration):
                with self.assertRaises(StopIteration):
                    app._load_source_index(0)
            app.current = browse_source(source)
            self.assertEqual(app.current.state.disparity.endpoints, result.endpoints)
            self.assertFalse(app._needs_endpoint_refresh())
