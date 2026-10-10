import os
import unittest
from datetime import datetime

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication
from views.ui_components import EmptyStateCard

from views.alert_view import AlertView


class FakeRepository:
    def __init__(self, alerts=None, *, ready=True):
        self.alerts = list(alerts or [])
        self.ready = ready

    def is_schema_ready(self):
        return self.ready

    def list_alerts(self, **_kwargs):
        return list(self.alerts)


class FakeService:
    def __init__(self, repository):
        self.repository = repository
        self.acknowledged = []

    def acknowledge(self, alert_uuid, user_id, idempotency_key):
        self.acknowledged.append((alert_uuid, user_id, idempotency_key))
        self.repository.alerts[0]["status_key"] = "acknowledged"


class Parent:
    @staticmethod
    def get_authenticated_user_id():
        return 7


def _alert():
    return {
        "alert_uuid": "11111111-1111-4111-8111-111111111111",
        "severity_key": "critical",
        "subject_type": "device",
        "subject_key": "edge_main",
        "status_key": "open",
        "summary": "Edge sin health reciente",
        "last_occurred_at": datetime(2026, 9, 24, 12, 0),
        "occurrence_count": 2,
        "alert_key": "edge_offline",
    }


class AlertViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_empty_and_schema_missing_are_inline_states(self):
        empty = AlertView(Parent(), embed=True, service=FakeService(FakeRepository()))
        missing = AlertView(
            Parent(), embed=True,
            service=FakeService(FakeRepository(ready=False)),
        )
        self.addCleanup(empty.deleteLater)
        self.addCleanup(missing.deleteLater)

        self.assertIsInstance(empty.cards_layout.itemAt(0).widget(), EmptyStateCard)
        self.assertFalse(empty.notice.isVisibleTo(empty))
        self.assertIsInstance(missing.cards_layout.itemAt(0).widget(), EmptyStateCard)
        self.assertIn("no están disponibles", missing.notice.text())

    def test_open_alert_can_be_acknowledged_without_resolving_it(self):
        repository = FakeRepository([_alert()])
        service = FakeService(repository)
        view = AlertView(Parent(), embed=True, service=service)
        self.addCleanup(view.deleteLater)

        self.assertEqual(view.cards_layout.count(), 1)
        self.assertIn("1 problemas actuales", view.count_label.text())

        view.action_buttons[_alert()["alert_uuid"]].click()

        self.assertEqual(service.acknowledged[0][:2], (_alert()["alert_uuid"], 7))
        self.assertTrue(service.acknowledged[0][2].startswith("desktop-alert-ack-"))
        self.assertEqual(repository.alerts[0]["status_key"], "acknowledged")
        self.assertFalse(view.action_buttons[_alert()["alert_uuid"]].isEnabled())
        view.filter_combo.setCurrentIndex(1)
        self.assertIsInstance(view.cards_layout.itemAt(0).widget(), EmptyStateCard)


if __name__ == "__main__":
    unittest.main()
