import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QWidget
from PyQt5 import sip
from PyQt5.QtTest import QTest
import time

import main
from services.edge_command_gateway import (
    DisabledEdgeCommandGateway,
    SimulatedEdgeCommandGateway,
)


class StubWidget(QWidget):
    def __init__(self, *args, **kwargs):
        del args, kwargs
        super().__init__()


class StubTelemetryService:
    def ingest(self, payload):
        return {
            "disposition": "inserted",
            "measurement": {"event_uuid": payload["event_uuid"]},
            "view_payload": {
                "air_temperature": payload["air_temperature"],
                "event_uuid": payload["event_uuid"],
            },
        }


class DesktopEdgeIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_default_gateway_is_simulated_only_in_development(self):
        with patch.object(main, "DEVELOPMENT_MODE", True):
            self.assertIsInstance(
                main._create_default_edge_gateway(),
                SimulatedEdgeCommandGateway,
            )
        with patch.object(main, "DEVELOPMENT_MODE", False):
            self.assertIsInstance(
                main._create_default_edge_gateway(),
                DisabledEdgeCommandGateway,
            )

    def test_window_starts_injected_gateway_and_bridges_events(self):
        from tests.test_application_control import RuntimeFixture
        fixture = RuntimeFixture()
        with (
            patch.multiple(
                main,
                WorkerLoginView=StubWidget,
                UserSelectionView=StubWidget,
                AdminLoginView=StubWidget,
                TitleBar=StubWidget,
            ),
            patch.object(main.QTimer, "singleShot"),
        ):
            window = main.AuthenticationWindow(
                control_ports_factory=fixture.ports_factory,
                control_repository_factory=fixture.repository_factory,
                alert_service_factory=Mock,
            )
        window.alert_controller.stop_scheduler()
        try:
            deadline = time.monotonic() + 3
            while not window.edge_available() and time.monotonic() < deadline:
                QTest.qWait(5)
            self.assertTrue(window.edge_available())
            self.assertIsNotNone(fixture.callback)
            self.assertFalse(hasattr(window, "edge_gateway"))
            self.assertFalse(hasattr(window, "automation_engine"))
        finally:
            window.alert_controller.stop_scheduler()
            window.control_controller.request_exit()
            deadline = time.monotonic() + 3
            while not window.control_controller.state.closed and time.monotonic() < deadline:
                QTest.qWait(5)
            self.assertTrue(window.control_controller.state.closed)
            sip.delete(window)

    def test_safe_off_uses_six_core_commands_without_restoring_intent(self):
        service = Mock()
        gateway = SimulatedEdgeCommandGateway()
        gateway.start()

        with patch.object(main, "ACTUATOR_COMMAND_SERVICE", service):
            accepted = main.request_safe_off(gateway, reason="test")

        self.assertTrue(accepted)
        self.assertEqual(service.request_set_state.call_count, 6)
        self.assertEqual(
            [
                call.args[:2]
                for call in service.request_set_state.call_args_list
            ],
            [(key, 0) for key in main.SAFE_OFF_ACTUATOR_KEYS],
        )
        for call in service.request_set_state.call_args_list:
            self.assertIs(call.args[2], gateway)
            self.assertFalse(
                call.kwargs["restore_desired_state_on_failure"]
            )

    def test_unavailable_edge_does_not_create_shutdown_commands(self):
        service = Mock()
        with patch.object(main, "ACTUATOR_COMMAND_SERVICE", service):
            accepted = main.request_safe_off(
                DisabledEdgeCommandGateway(),
                reason="test",
            )

        self.assertFalse(accepted)
        service.request_set_state.assert_not_called()

    def test_active_desktop_modules_do_not_import_physical_legacy(self):
        root = Path(main.__file__).resolve().parent
        active_files = (
            root / "main.py",
            root / "views" / "actuator_view.py",
            root / "views" / "actuator_management_dialog.py",
            root / "views" / "history_view.py",
        )
        forbidden = (
            "HydroBoxHardwareThread",
            "models.hardware_thread",
            "hardware_thread",
            "import serial",
            "/dev/tty",
        )

        for path in active_files:
            source = path.read_text(encoding="utf-8")
            for token in forbidden:
                self.assertNotIn(token, source, f"{token!r} en {path.name}")


if __name__ == "__main__":
    unittest.main()
