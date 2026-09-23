import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("HYDROBOX_MODE", "development")
os.environ.setdefault("HYDROBOX_CAMERA_ENABLED", "0")

from PyQt5.QtWidgets import QApplication, QLabel, QWidget

from services.operational_status import OperationalStatusService
from views.actuator_view import ActuatorView
from views.sensor_view import SensorView
from views.summary_view import SummaryView


NOW = datetime(2026, 9, 23, 18, 0, tzinfo=timezone.utc)


class Parent(QWidget):
    def __init__(self):
        super().__init__()
        self.snapshot = {
            "connection_state": "online",
            "mode": "simulation",
            "observed_at": NOW,
        }

    def edge_status(self):
        return dict(self.snapshot)

    def edge_available(self):
        return self.snapshot["connection_state"] == "online"


class FakeActuators:
    def __init__(self):
        self.rows = [
            {
                "actuator_id": 6,
                "actuator_key": "fan",
                "name": "Ventilador",
                "actuator_type": "fan",
                "desired_state": 1,
                "reported_state": 0,
                "availability_key": "online",
                "last_seen_at": NOW - timedelta(minutes=1),
                "reported_at": NOW - timedelta(minutes=1),
            }
        ]
        self.commands = {
            "fan": {
                "status_key": "sent",
                "requested_at": NOW - timedelta(seconds=10),
                "sent_at": NOW - timedelta(seconds=9),
            }
        }

    def list_actuators(self, active_only=True):
        return list(self.rows)

    def list_latest_commands_by_actuator(self):
        return dict(self.commands)


class FakeMeasurements:
    def __init__(self):
        self.readings = {
            "ph": {
                "value": 0,
                "captured_at": NOW - timedelta(minutes=1),
                "event_uuid": "11111111-1111-4111-8111-111111111111",
            }
        }

    def get_latest_readings(self):
        return dict(self.readings)


class OperationalStatusViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def status_service(self):
        return OperationalStatusService(now_utc=lambda: NOW)

    def test_operator_sees_lifecycle_but_cannot_start_physical_command(self):
        parent = Parent()
        view = ActuatorView(
            parent,
            can_control=False,
            actuator_repository=FakeActuators(),
            status_service=self.status_service(),
        )
        self.addCleanup(parent.deleteLater)
        self.addCleanup(view.deleteLater)

        self.assertEqual(view.edge_status_banner.state_label.text(), "Gateway disponible")
        self.assertIn(
            "Enviado al Edge",
            view._actuator_widgets["fan"]["command"].text(),
        )
        self.assertIn(
            "Reportado: apagado",
            view._actuator_widgets["fan"]["state"].text(),
        )
        self.assertTrue(view._edge_controls)
        self.assertTrue(all(not widget.isEnabled() for widget in view._edge_controls))
        self.assertTrue(
            all("rol" in widget.toolTip() for widget in view._edge_controls)
        )

    def test_gateway_disconnect_and_reconnect_refresh_without_modal(self):
        parent = Parent()
        view = ActuatorView(
            parent,
            can_control=True,
            actuator_repository=FakeActuators(),
            status_service=self.status_service(),
        )
        self.addCleanup(parent.deleteLater)
        self.addCleanup(view.deleteLater)

        self.assertTrue(all(widget.isEnabled() for widget in view._edge_controls))
        parent.snapshot["connection_state"] = "offline"
        view._refresh_edge_controls()
        view.refresh_operational_status()
        self.assertTrue(all(not widget.isEnabled() for widget in view._edge_controls))
        self.assertEqual(view.edge_status_banner.state_label.text(), "Gateway fuera de línea")

        parent.snapshot["connection_state"] = "online"
        view._refresh_edge_controls()
        view.refresh_operational_status()
        self.assertTrue(all(widget.isEnabled() for widget in view._edge_controls))
        self.assertEqual(view.edge_status_banner.state_label.text(), "Gateway disponible")

    def test_sensor_view_presents_zero_and_stale_without_alerts(self):
        parent = Parent()
        measurements = FakeMeasurements()
        catalog = [
            {"key": "ph", "name": "pH del agua", "unit": "pH"},
        ]
        with patch("views.sensor_view.get_sensors_catalog", return_value=catalog):
            view = SensorView(
                parent,
                measurement_repository=measurements,
                status_service=self.status_service(),
            )
        self.addCleanup(parent.deleteLater)
        self.addCleanup(view.deleteLater)

        self.assertEqual(view._sensor_widgets["ph"]["reading"].text(), "0 pH")
        self.assertIn(
            "Evidencia reciente",
            view._sensor_widgets["ph"]["freshness"].text(),
        )

        measurements.readings["ph"]["captured_at"] = NOW - timedelta(minutes=8)
        view.refresh_freshness()
        self.assertIn("Dato antiguo", view._sensor_widgets["ph"]["freshness"].text())
        self.assertEqual(view.telemetry_status_banner.state_label.text(), "Dato antiguo")

    def test_home_cards_become_stale_without_receiving_another_sample(self):
        with (
            patch("views.summary_view.create_bar_graph", return_value=QLabel("Sin datos")),
            patch("views.summary_view.create_line_graph", return_value=QLabel("Sin datos")),
            patch("views.summary_view.get_crops", return_value=[]),
            patch.object(
                SummaryView,
                "create_circular_gauge",
                side_effect=lambda title: QLabel(title),
            ),
        ):
            view = SummaryView(None, embed=True)
        self.addCleanup(view.deleteLater)
        view.status_service = OperationalStatusService(now_utc=lambda: NOW)
        view.receive_sensor_data(
            {
                "ph": 0,
                "timestamp": (NOW - timedelta(minutes=1)).isoformat(),
            }
        )
        self.assertIn(
            "Evidencia reciente",
            view.card_labels["Nivel pH del agua"][2].text(),
        )

        view.status_service = OperationalStatusService(
            now_utc=lambda: NOW + timedelta(minutes=6)
        )
        view.refresh_card_freshness()
        self.assertIn(
            "Dato antiguo",
            view.card_labels["Nivel pH del agua"][2].text(),
        )


if __name__ == "__main__":
    unittest.main()
