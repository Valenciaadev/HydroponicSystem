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

        with patch.object(main.LOGGER, "warning") as warning:
            self._tick(window)
            self._tick(window)

        service.tick.assert_not_called()
        warning.assert_called_once()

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
