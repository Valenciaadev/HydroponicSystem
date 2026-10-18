import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

import main


class AlertRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    @staticmethod
    def _window(service):
        return SimpleNamespace(
            alert_service=service,
            _alert_runtime_error=None,
        )

    @staticmethod
    def _tick(window):
        main.AuthenticationWindow._run_alert_tick(window)

    def test_missing_v6_logs_once_and_does_not_tick(self):
        service = Mock()
        service.repository.is_schema_ready.return_value = False
        window = self._window(service)

        with self.assertLogs(main.LOGGER.name, level="WARNING") as captured:
            self._tick(window)
            self._tick(window)

        service.tick.assert_not_called()
        self.assertEqual(len(captured.records), 1)

    def test_private_error_is_neither_logged_nor_retained(self):
        service = Mock()
        service.repository.is_schema_ready.return_value = True
        private = "synthetic SQL SELECT private_email FROM users / private-host"
        service.tick.side_effect = RuntimeError(private)
        window = self._window(service)

        with self.assertLogs(main.LOGGER.name, level="WARNING") as captured:
            self._tick(window)

        self.assertNotIn(private, repr(window._alert_runtime_error))
        self.assertNotIn(private, " ".join(captured.output))
        self.assertEqual(window._alert_runtime_error, "RuntimeError")
        self.assertEqual(captured.records[0].msg, {
            "event": "alerts.runtime.suspended", "component": "alerts",
            "operation": "tick", "exception_type": "RuntimeError",
            "outcome": "suspended",
        })
        self.assertFalse(captured.records[0].exc_info)
        self.assertEqual(captured.records[0].args, ())

    def test_varying_private_text_deduplicates_by_type(self):
        service = Mock()
        service.repository.is_schema_ready.return_value = True
        service.tick.side_effect = [RuntimeError("synthetic row1"),
                                   RuntimeError("synthetic row2"),
                                   ValueError("synthetic row3")]
        window = self._window(service)
        with self.assertLogs(main.LOGGER.name, level="WARNING") as captured:
            for _ in range(3):
                self._tick(window)
        self.assertEqual(len(captured.records), 2)
        self.assertEqual(window._alert_runtime_error, "ValueError")

    def test_exception_string_is_never_evaluated_in_handler(self):
        class UnrenderableError(Exception):
            def __str__(self):
                raise AssertionError("diagnostic must not render exceptions")

        service = Mock()
        service.repository.is_schema_ready.return_value = True
        service.tick.side_effect = UnrenderableError()
        window = self._window(service)
        with self.assertLogs(main.LOGGER.name, level="WARNING"):
            self._tick(window)
        self.assertEqual(window._alert_runtime_error, "UnrenderableError")

    def test_schema_read_error_has_same_bounded_boundary(self):
        service = Mock()
        service.repository.is_schema_ready.side_effect = OSError("synthetic private endpoint")
        window = self._window(service)
        with self.assertLogs(main.LOGGER.name, level="WARNING") as captured:
            self._tick(window)
        service.tick.assert_not_called()
        self.assertEqual(window._alert_runtime_error, "OSError")
        self.assertNotIn("synthetic private endpoint", " ".join(captured.output))

    def test_recovery_resets_deduplication_without_changing_summary(self):
        service = Mock()
        service.repository.is_schema_ready.return_value = True
        summary = {"opened": 1, "repeated": 0, "resolved": 0,
                   "notified": 1, "notification_failed": 0}
        service.tick.side_effect = [RuntimeError("synthetic first"), summary,
                                   RuntimeError("synthetic second")]
        window = self._window(service)
        with patch.object(main, "log_event") as event, patch.object(main.LOGGER, "info") as info:
            self._tick(window)
            self._tick(window)
            self.assertIsNone(window._alert_runtime_error)
            self._tick(window)
        self.assertEqual(event.call_count, 3)
        self.assertEqual(event.call_args_list[1].kwargs, {
            "component": "alerts", "outcome": "completed", **summary,
        })
        info.assert_called_once_with("Evaluación de alertas reanudada.")
        self.assertEqual(service.tick.call_count, 3)

    def test_closing_never_starts_schema_read_or_tick(self):
        service = Mock()
        window = self._window(service)
        window.control_runtime = SimpleNamespace(controller=SimpleNamespace(
            state=SimpleNamespace(closing=True)))
        with patch.object(main, "log_event") as event:
            self._tick(window)
        service.repository.is_schema_ready.assert_not_called()
        service.tick.assert_not_called()
        event.assert_not_called()

    def test_ready_schema_ticks_and_clears_previous_error(self):
        service = Mock()
        service.repository.is_schema_ready.return_value = True
        service.tick.return_value = {
            "opened": 0, "repeated": 0, "resolved": 0,
            "notified": 0, "notification_failed": 0,
        }
        window = self._window(service)
        window._alert_runtime_error = ("RuntimeError", "old")

        with patch.object(main.LOGGER, "info") as info:
            self._tick(window)

        service.tick.assert_called_once_with()
        self.assertIsNone(window._alert_runtime_error)
        info.assert_called_once_with("Evaluación de alertas reanudada.")


if __name__ == "__main__":
    unittest.main()
