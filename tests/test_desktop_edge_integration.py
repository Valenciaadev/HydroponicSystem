import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QWidget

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
        gateway = SimulatedEdgeCommandGateway()
        telemetry = []
        measurements = []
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
                edge_gateway=gateway,
                edge_telemetry_service=StubTelemetryService(),
            )

        self.addCleanup(window.deleteLater)
        self.addCleanup(window.automation_timer.stop)
        self.addCleanup(window.alert_timer.stop)
        window.edge_telemetry_received.connect(telemetry.append)
        window.edge_measurement_saved.connect(measurements.append)

        gateway.publish_telemetry(
            {
                "air_temperature": 23.4,
                "event_uuid": "22222222-2222-4222-8222-222222222222",
            }
        )

        self.assertTrue(window.edge_available())
        self.assertEqual(
            telemetry,
            [
                {
                    "air_temperature": 23.4,
                    "event_uuid": "22222222-2222-4222-8222-222222222222",
                }
            ],
        )
        self.assertEqual(
            measurements,
            [
                {
                    "event_uuid": "22222222-2222-4222-8222-222222222222"
                }
            ],
        )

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
