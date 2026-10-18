"""Main delegates alert evaluation to the process owner, never a Qt service."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch
from PyQt5 import sip
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
import main
from controllers import alert_tick_controller as alerts
from tests.test_alert_tick_controller import Fixture


class AlertRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.fixture = Fixture()
        self.controller = alerts.AlertTickController(self.fixture.factory)
        self.window = SimpleNamespace(alert_controller=self.controller)

    def wait(self, predicate):
        deadline = time.monotonic() + 5
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def tearDown(self):
        self.fixture.release.set()
        self.controller.request_exit()
        self.wait(lambda: self.controller.state.closed)
        sip.delete(self.controller)

    def tick(self):
        self.assertTrue(main.AuthenticationWindow._run_alert_tick(self.window))
        self.wait(lambda: not self.controller.state.busy)

    def test_missing_v6_logs_once_and_does_not_tick(self):
        self.fixture.ready = False
        with self.assertLogs(alerts.LOGGER.name, level="WARNING") as captured:
            self.tick()
            self.tick()
        self.assertEqual(len(captured.records), 1)
        self.assertNotIn("tick", [item[0] for item in self.fixture.trace])

    def test_private_error_is_neither_logged_nor_retained(self):
        self.fixture.failure = RuntimeError("synthetic private query")
        with self.assertLogs(alerts.LOGGER.name, level="WARNING") as captured:
            self.tick()
        self.assertNotIn("synthetic private", repr(self.controller.state))
        self.assertNotIn("synthetic private", " ".join(captured.output))
        self.assertFalse(captured.records[0].exc_info)
        self.assertEqual(captured.records[0].args, ())

    def test_varying_private_text_deduplicates_by_type(self):
        with self.assertLogs(alerts.LOGGER.name, level="WARNING") as captured:
            for failure in (RuntimeError("row1"), RuntimeError("row2"), ValueError("row3")):
                self.fixture.failure = failure
                self.tick()
        self.assertEqual(len(captured.records), 2)

    def test_exception_string_is_never_evaluated_in_handler(self):
        class UnrenderableError(Exception):
            def __str__(self):
                raise AssertionError("do not render")
        self.fixture.failure = UnrenderableError()
        self.tick()
        self.assertEqual(self.controller.state.last_result.exception_type, "UnrenderableError")

    def test_schema_read_error_has_same_bounded_boundary(self):
        def factory():
            def ready():
                raise OSError("synthetic private schema")
            return SimpleNamespace(repository=SimpleNamespace(is_schema_ready=ready))
        self.controller._factory = factory
        self.tick()
        self.assertEqual(self.controller.state.last_result.exception_type, "OSError")
        self.assertEqual(self.fixture.trace, [])

    def test_recovery_resets_deduplication_without_changing_summary(self):
        with patch.object(alerts, "log_event") as event:
            self.fixture.failure = RuntimeError("old")
            self.tick()
            self.fixture.failure = None
            self.tick()
            self.fixture.failure = RuntimeError("new")
            self.tick()
        self.assertEqual(event.call_count, 3)
        self.assertEqual(event.call_args_list[1].kwargs,
                         {"component": "alerts", "outcome": "completed", **self.fixture.summary})

    def test_closing_never_starts_schema_read_or_tick(self):
        self.window.control_runtime = SimpleNamespace(controller=SimpleNamespace(
            state=SimpleNamespace(closing=True)))
        self.assertFalse(main.AuthenticationWindow._run_alert_tick(self.window))
        self.assertEqual(self.fixture.trace, [])

    def test_ready_schema_ticks_and_clears_previous_error(self):
        self.fixture.failure = OSError("old")
        self.tick()
        self.fixture.failure = None
        with patch.object(alerts.LOGGER, "info") as info:
            self.tick()
        self.assertEqual(self.controller.state.last_result.outcome, "completed")
        self.assertEqual(self.controller.state.unconfirmed, 1)
        info.assert_called_once_with("Evaluación de alertas reanudada.")
