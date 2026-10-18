"""Official fresh temporary Core verifier only; no persistent DB or hardware."""
from datetime import datetime, timedelta
from threading import get_ident
import time
import unittest
from uuid import uuid4

from PyQt5 import sip
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from controllers.alert_tick_controller import AlertTickController
from models.db_connection import connect_v2_db
from models.repositories.alert_repository import AlertRepository
from services.alert_service import AlertService
from services.alert_review import AlertReviewRequest


class AlertTickCoreIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_fresh_worker_preserves_durable_incident_and_notification_attempt(self):
        self.assert_durable_tick(active_main=False)

    def test_active_main_uses_fresh_affine_alert_service_and_composite_close(self):
        self.assert_durable_tick(active_main=True)

    def test_human_review_uses_real_core_actor_event_notification_and_worker_connections(self):
        from unittest.mock import patch
        import main
        from tests import test_application_control as fixtures
        from tests import test_alert_repository as alert_fixtures
        user = alert_fixtures.AlertRepositoryIntegrationTests._create_user()
        repository = AlertRepository()
        condition = alert_fixtures.AlertRepositoryIntegrationTests._condition()
        opened = repository.open_or_repeat(condition, cooldown_seconds=300)
        trace, connections, delivered = [], [], []
        def connect():
            connection = connect_v2_db()
            connections.append((get_ident(), connection))
            return connection
        def factory():
            trace.append(get_ident())
            return AlertService(AlertRepository(connect))
        control = fixtures.RuntimeFixture()
        with patch.multiple(main, WorkerLoginView=fixtures.StubWidget, AdminLoginView=fixtures.StubWidget,
                            UserSelectionView=fixtures.StubWidget, TitleBar=fixtures.StubWidget):
            window = main.AuthenticationWindow(control_ports_factory=control.ports_factory,
                    control_repository_factory=control.repository_factory, alert_service_factory=factory)
        owner = window.alert_controller
        owner.stop_scheduler()
        window.control_runtime._finish_quit = lambda: None
        owner.review_finished.connect(lambda lease, result: delivered.append(result))
        key = "desktop-alert-ack-" + str(uuid4())
        try:
            lease = owner.begin_review()
            self.assertTrue(owner.submit_review(lease, AlertReviewRequest(opened["alert"]["alert_uuid"], user["id"], key)))
            deadline = time.monotonic() + 10
            while owner.state.busy and time.monotonic() < deadline:
                QTest.qWait(5)
            self.assertFalse(owner.state.busy)
            self.assertEqual(len(delivered), 1)
            self.assertTrue(delivered[0].confirmed)
            self.assertTrue(connections)
            self.assertEqual(len(set(trace)), 1)
            self.assertEqual({thread for thread, _ in connections}, set(trace))
            self.assertTrue(all(thread != get_ident() and not connection.is_connected()
                                for thread, connection in connections))
            connection = connect_v2_db()
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute("SELECT a.status_key, aa.actor_key, aa.idempotency_key, e.event_key, "
                               "n.status_key AS notification_status FROM alerts a "
                               "JOIN alert_acknowledgements aa ON aa.alert_id=a.alert_id "
                               "JOIN alert_events e ON e.alert_id=a.alert_id AND e.event_key='acknowledged' "
                               "JOIN alert_notification_attempts n ON n.alert_event_id=e.alert_event_id "
                               "WHERE a.alert_uuid=%s", (opened["alert"]["alert_uuid"],))
                rows = cursor.fetchall()
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0], {"status_key": "acknowledged", "actor_key": str(user["id"]),
                        "idempotency_key": key, "event_key": "acknowledged", "notification_status": "delivered"})
            finally:
                cursor.close()
                connection.close()
        finally:
            window.request_exit()
            deadline = time.monotonic() + 10
            while not window.control_runtime.closed and time.monotonic() < deadline:
                QTest.qWait(5)
            self.assertTrue(window.control_runtime.closed)
            sip.delete(window.control_runtime.wait_dialog)
            sip.delete(window)

    def assert_durable_tick(self, *, active_main):
        subject = "tick-" + uuid4().hex
        now = datetime(2026, 10, 18, 12)
        trace, connections = [], []
        main_thread = get_ident()

        def fresh_connection():
            connection = connect_v2_db()
            connections.append((get_ident(), connection))
            return connection

        class SnapshotRepository(AlertRepository):
            def load_evaluation_snapshot(self):
                # Isolate policy inputs, not Core transactions or connections.
                trace.append(("snapshot", get_ident()))
                return {"sensors": [{"sensor_key": subject, "value": 6,
                        "min_value": 5, "max_value": 7,
                        "captured_at": now - timedelta(minutes=6)}]}

            def list_retryable_notifications(self, **kwargs):
                # Do not retry failures belonging to unrelated test fixtures.
                return []

        class FixedClockService(AlertService):
            @staticmethod
            def _now():
                return now

        def factory():
            trace.append(("factory", get_ident()))
            return FixedClockService(SnapshotRepository(fresh_connection))

        window = None
        if active_main:
            from unittest.mock import patch
            import main
            from tests import test_application_control as fixtures
            control = fixtures.RuntimeFixture()
            with patch.multiple(main, WorkerLoginView=fixtures.StubWidget, AdminLoginView=fixtures.StubWidget,
                                UserSelectionView=fixtures.StubWidget, TitleBar=fixtures.StubWidget):
                window = main.AuthenticationWindow(control_ports_factory=control.ports_factory,
                        control_repository_factory=control.repository_factory, alert_service_factory=factory)
            controller = window.alert_controller
            controller.stop_scheduler()
        else:
            controller = AlertTickController(factory)
        try:
            self.assertTrue(controller.request_tick())
            deadline = time.monotonic() + 10
            while controller.state.busy and time.monotonic() < deadline:
                QTest.qWait(5)
            self.assertFalse(controller.state.busy)
            result = controller.state.last_result
            self.assertEqual(result.outcome, "completed")
            self.assertEqual(result.opened, 1)
            self.assertEqual(result.notified, 1)
            self.assertEqual(result.notification_failed, 0)
            self.assertTrue(connections)
            self.assertEqual(len({thread for thread, _ in connections}), 1)
            self.assertTrue(all(thread != main_thread for thread, _ in connections))
            self.assertEqual(len({thread for _, thread in trace}), 1)
            self.assertTrue(all(not connection.is_connected() for _, connection in connections))

            connection = connect_v2_db()
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute("SELECT a.status_key, e.event_key, n.status_key AS notification_status "
                               "FROM alerts a JOIN alert_events e ON e.alert_id=a.alert_id "
                               "JOIN alert_notification_attempts n ON n.alert_event_id=e.alert_event_id "
                               "WHERE a.subject_key=%s", (subject,))
                stored = cursor.fetchall()
                self.assertEqual(len(stored), 1)
                self.assertEqual(stored[0]["status_key"], "open")
                self.assertEqual(stored[0]["event_key"], "opened")
                self.assertEqual(stored[0]["notification_status"], "delivered")
            finally:
                cursor.close()
                connection.close()
        finally:
            if window is not None:
                window.control_runtime._finish_quit = lambda: None
                window.request_exit()
            else:
                controller.request_exit()
            deadline = time.monotonic() + 10
            def closed():
                return window.control_runtime.closed if window is not None else controller.state.closed
            while not closed() and time.monotonic() < deadline:
                QTest.qWait(5)
            self.assertTrue(closed())
            if window is not None:
                sip.delete(window.control_runtime.wait_dialog)
                sip.delete(window)
            else:
                sip.delete(controller)


if __name__ == "__main__":
    unittest.main()
