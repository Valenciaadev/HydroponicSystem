"""Real Core via the official temporary MariaDB verifier only; no hardware.

Packaging tests deliberately do not execute this DB module. All fixture rows
and six actuator states are restored before the disposable DB is removed.
"""
from datetime import datetime
from decimal import Decimal
from threading import Event, Thread, get_ident
import unittest
from unittest.mock import patch
from uuid import uuid4

from models.db_connection import connect_v2_db
from models.repositories import base
from models.repositories.actuator_repository import ActuatorRepository
from models.repositories.automation_repository import AutomationRepository
from models.repositories.measurement_repository import MeasurementRepository
from models.repositories.user_repository import UserRepository
from services.automation_engine import AutomationEngine
from services.control_executor import ControlExecutor, ControlIntent, SAFE_OFF_KEYS
from services.control_ports_factory import CoreControlPortsFactory


class ControlCoreIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.repository = ActuatorRepository()
        self.original = [self.repository.get_by_key(key) for key in SAFE_OFF_KEYS]
        self.executor = self.ports = None
        self.rule_id = None
        self.connections = []
        self.telemetry_events = []
        user = UserRepository().create_user(
            first_name="Control integration", paternal_last_name="Synthetic", maternal_last_name="",
            email="control-" + str(uuid4()) + "@example.invalid", phone="",
            password_hash="synthetic-not-for-authentication", role_key="operator",
        )
        self.actor_id = user["id"]
        def fresh_connection():
            connection = connect_v2_db()
            self.connections.append((get_ident(), connection))
            return connection
        patcher = patch.object(base, "connect_v2_db", side_effect=fresh_connection)
        patcher.start()
        self.addCleanup(patcher.stop)
        clock = patch.object(AutomationEngine, "_utc_now_naive", return_value=datetime(2020, 1, 1, 12))
        clock.start()
        self.addCleanup(clock.stop)  # recovery never touches unrelated 2026 fixtures

    def tearDown(self):
        if self.executor is not None:
            self.executor.leave(exit_process=True)
            self.assertTrue(self.executor.join(5))
        command_uuids = ([command["command_uuid"] for command in self.ports.gateway.submitted_commands]
                         if self.ports is not None and hasattr(self.ports.gateway, "submitted_commands") else [])
        connection = connect_v2_db()
        cursor = connection.cursor()
        try:
            connection.start_transaction()
            if self.rule_id is not None:
                cursor.execute("DELETE FROM automation_executions WHERE automation_rule_id = %s", (self.rule_id,))
                cursor.execute("DELETE FROM automation_schedules WHERE automation_rule_id = %s", (self.rule_id,))
                cursor.execute("DELETE FROM automation_rules WHERE automation_rule_id = %s", (self.rule_id,))
            for command_uuid in command_uuids:
                cursor.execute("DELETE FROM actuator_commands WHERE command_uuid = %s", (command_uuid,))
            for event_uuid in self.telemetry_events:
                cursor.execute("DELETE mv FROM measurement_values mv JOIN measurement_batches mb "
                               "ON mb.measurement_batch_id=mv.measurement_batch_id WHERE mb.event_uuid=%s", (event_uuid,))
                cursor.execute("DELETE FROM measurement_batches WHERE event_uuid=%s", (event_uuid,))
            for original in self.original:
                cursor.execute(
                    "UPDATE actuator_states SET desired_state=%s, reported_state=%s, availability_key=%s, "
                    "desired_changed_at=%s, reported_at=%s, last_seen_at=%s WHERE actuator_id=%s",
                    (original["desired_state"], original["reported_state"], original["availability_key"],
                     original["desired_changed_at"], original["reported_at"], original["last_seen_at"], original["actuator_id"]),
                )
            cursor.execute("DELETE FROM user_profiles WHERE user_id = %s", (self.actor_id,))
            cursor.execute("DELETE FROM users WHERE id = %s", (self.actor_id,))
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def make(self, development=True):
        factory = CoreControlPortsFactory(development)
        def capture():
            self.ports = factory()
            return self.ports
        self.executor = ControlExecutor(capture)
        self.assertEqual(self.executor.start().result(5).code, "")
        return self.executor

    def intent(self, key="fan", kind="set_state", **changes):
        values = dict(kind=kind, actuator_key=key, epoch=self.executor.snapshot().epoch,
                      actor_id=self.actor_id, target_state=1 if kind == "set_state" else None)
        values.update(changes)
        return ControlIntent(**values)

    def assert_no_reported_change(self):
        for original in self.original:
            current = self.repository.get_by_key(original["actuator_key"])
            for field in ("reported_state", "reported_at", "last_seen_at", "availability_key"):
                self.assertEqual(current[field], original[field])

    def assert_closed_affine_connections(self):
        self.assertTrue(self.connections)
        self.assertEqual(len({thread for thread, _ in self.connections}), 1)
        self.assertNotEqual(self.connections[0][0], get_ident())
        self.assertTrue(all(not connection.is_connected() for _, connection in self.connections))

    def test_manual_core_identity_none_dev_and_six_off_use_real_sent_not_ack(self):
        executor = self.make()
        human = executor.submit(self.intent()).result(5)
        dev = executor.submit(self.intent("water_pump", actor_id=None)).result(5)
        self.assertTrue(human.accepted)
        self.assertTrue(dev.accepted)
        self.assertEqual(self.repository.get_command_by_uuid(human.command_uuid)["requested_by_user_id"], self.actor_id)
        self.assertIsNone(self.repository.get_command_by_uuid(dev.command_uuid)["requested_by_user_id"])
        self.assertTrue(executor.leave(exit_process=True).result(5).accepted)
        self.assertTrue(executor.join(5))
        self.assertEqual(len(self.ports.gateway.submitted_commands), 8)
        for command in self.ports.gateway.submitted_commands:
            persisted = self.repository.get_command_by_uuid(command["command_uuid"])
            self.assertEqual(persisted["status_key"], "sent")
        for command in self.ports.gateway.submitted_commands[-6:]:
            self.assertIsNone(command["requested_by_user_id"])
            self.assertEqual(command["target_state"], 0)
        self.assert_no_reported_change()
        self.assert_closed_affine_connections()

    def test_controller_reconciles_real_core_after_write_without_page_or_shared_connection(self):
        from PyQt5 import sip
        from PyQt5.QtTest import QTest
        from PyQt5.QtWidgets import QApplication
        from controllers.control_controller import ControlController
        import time
        app = QApplication.instance() or QApplication([])
        executor = self.make()
        controller = ControlController(executor, ActuatorRepository, development=True, tick_interval_ms=100000)
        calls = []
        controller.reconciled.connect(calls.append)
        def wait(predicate):
            deadline = time.monotonic() + 5
            while not predicate() and time.monotonic() < deadline:
                QTest.qWait(5)
            self.assertTrue(predicate())
        try:
            controller.start()
            session = controller.activate_session(None, "administrator")  # explicit DEV, no invented Core actor
            admission = controller.set_state(session, "fan", 1)
            self.assertTrue(admission.admitted)
            wait(lambda: len(calls) == 1)
            fan = next(row for row in calls[0].read.actuators if row.actuator_key == "fan")
            self.assertEqual(fan.desired_state, 1)
            self.assertEqual(fan.command.key, "sent")
            self.assertEqual(fan.command_uuid, calls[0].control.result.command_uuid)
            self.assertEqual(fan.reported_state, next(row for row in self.original if row["actuator_key"] == "fan")["reported_state"])
            self.assertFalse(controller.state.busy)
            controller.request_exit()
            wait(lambda: controller.state.closed)
            threads = {thread for thread, _ in self.connections}
            self.assertEqual(len(threads), 2)  # affine control owner + separate READ worker
            self.assertNotIn(get_ident(), threads)
            self.assertTrue(all(not connection.is_connected() for _, connection in self.connections))
            self.assert_no_reported_change()
        finally:
            if not controller.state.closing:
                controller.request_exit()
            wait(lambda: controller.state.closed)
            sip.delete(controller)

    def test_dose_core_decimal_calibration_actor_and_no_confirmed_application(self):
        connection = connect_v2_db()
        cursor = connection.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM nutrient_applications")
            before = cursor.fetchone()[0]
        finally:
            cursor.close()
            connection.close()
        executor = self.make()
        result = executor.submit(self.intent("flora_grow_pump", "dose", amount_ml=Decimal("8.3"))).result(5)
        self.assertTrue(result.accepted)
        command = self.repository.get_command_by_uuid(result.command_uuid)
        self.assertEqual(command["status_key"], "sent")
        self.assertEqual(command["duration_ms"], 3452)
        self.assertEqual(command["requested_by_user_id"], self.actor_id)
        connection = connect_v2_db()
        cursor = connection.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM nutrient_applications")
            self.assertEqual(cursor.fetchone()[0], before)
        finally:
            cursor.close()
            connection.close()
        self.assert_no_reported_change()
        self.assert_closed_affine_connections()

    def test_active_main_toggle_uses_fresh_core_worker_and_separate_read_then_six_off(self):
        from PyQt5 import sip
        from PyQt5.QtTest import QTest
        from PyQt5.QtWidgets import QApplication
        from unittest.mock import Mock
        from tests.test_application_control import StubWidget
        from views.actuator_view import ActuatorView
        import main
        import time
        app = QApplication.instance() or QApplication([])
        factory = CoreControlPortsFactory(True)
        def capture():
            self.ports = factory()
            return self.ports
        def wait(predicate):
            deadline = time.monotonic() + 5
            while not predicate() and time.monotonic() < deadline:
                QTest.qWait(5)
            self.assertTrue(predicate())
        with (patch.multiple(main, WorkerLoginView=StubWidget, AdminLoginView=StubWidget,
                             UserSelectionView=StubWidget, TitleBar=StubWidget),
              patch.object(main.QTimer, "singleShot")):
            window = main.AuthenticationWindow(control_ports_factory=capture, alert_service_factory=Mock)
        window.alert_controller.stop_scheduler()
        self.executor = window.control_controller.executor
        page = None
        try:
            wait(lambda: self.executor.snapshot().state == "ready")
            window.set_authenticated_user(dict(id=self.actor_id, name="Synthetic", role_key="administrator"))
            page = ActuatorView(window)
            page.show()
            wait(lambda: page._control_read_ready)
            before = page._toggle_buttons["fan"].isChecked()
            page._toggle_buttons["fan"].click()
            wait(lambda: not window.control_controller.state.busy)
            self.assertEqual(page._toggle_buttons["fan"].isChecked(), not before)
            self.assertFalse(hasattr(window, "edge_gateway"))
            window.control_controller.request_exit()
            wait(lambda: window.control_controller.state.closed)
            threads = {thread for thread, _ in self.connections}
            self.assertNotIn(get_ident(), threads)
            self.assertGreaterEqual(len(threads), 2)
            self.assertTrue(all(not connection.is_connected() for _, connection in self.connections))
            self.assertEqual(len(self.ports.gateway.submitted_commands), 7)
            first = self.repository.get_command_by_uuid(self.ports.gateway.submitted_commands[0]["command_uuid"])
            self.assertEqual((first["status_key"], first["requested_by_user_id"]), ("sent", self.actor_id))
            self.assert_no_reported_change()
        finally:
            window.control_controller.request_exit()
            wait(lambda: window.control_controller.state.closed)
            if page is not None:
                sip.delete(page)
            sip.delete(window)

    def test_once_automation_claims_and_sends_once_through_same_factory_services(self):
        # A deterministic old clock isolates this rule from other fixtures due
        # in 2026, without editing/pausing their durable schedules.
        now = datetime(2020, 1, 1, 12)
        repository = AutomationRepository()
        rule = repository.create_rule(
            dict(rule_uuid=str(uuid4()), name="Isolated control once", actuator_id=self.original[1]["actuator_id"],
                 nutrient_id=None, action_key="set_state", target_state=1, duration_seconds=None,
                 amount_ml=None, created_by_user_id=None, is_enabled=True),
            dict(schedule_type="once", once_at_utc=now, time_of_day=None, timezone_name=None,
                 next_run_at=now, misfire_grace_seconds=300),
        )
        self.rule_id = rule["automation_rule_id"]
        with patch.object(AutomationEngine, "_utc_now_naive", return_value=now):
            executor = self.make()
            self.assertEqual(executor.tick().result(5).outcome, "completed")
            self.assertEqual(executor.tick().result(5).outcome, "completed")
        executions = repository.list_executions(rule_uuid=rule["rule_uuid"])
        self.assertEqual(len(executions), 1)
        self.assertEqual(executions[0]["status_key"], "dispatched")
        self.assertEqual(executions[0]["command_status_key"], "sent")
        self.assertEqual(len(self.ports.gateway.submitted_commands), 1)
        self.assertIsNone(self.ports.gateway.submitted_commands[0]["requested_by_user_id"])
        self.assertFalse(repository.get_rule(rule["rule_uuid"])["is_enabled"])
        self.assert_no_reported_change()
        # repository above was created in the test thread; only assert the
        # factory's connections, not unrelated setup/audit calls.
        owner_connections = [(thread, connection) for thread, connection in self.connections if thread != get_ident()]
        self.assertTrue(owner_connections)
        self.assertTrue(all(not connection.is_connected() for _, connection in owner_connections))

    def test_disabled_profile_has_no_fake_command_acceptance_or_reported_evidence(self):
        executor = self.make(False)
        result = executor.submit(self.intent()).result(5)
        self.assertIsNone(result.accepted)
        self.assertIsNone(result.command_uuid)
        self.assertEqual(result.code, "RESULT_UNCONFIRMED")
        off = executor.leave(exit_process=True).result(5)
        self.assertFalse(off.accepted)
        self.assertEqual(off.code, "EDGE_UNAVAILABLE")
        self.assert_no_reported_change()

    def test_real_service_tiny_dose_returns_only_existing_public_validation_without_command(self):
        executor = self.make()
        result = executor.submit(self.intent("flora_grow_pump", "dose", amount_ml=Decimal("0.0001"))).result(5)
        self.assertEqual(result.code, "DOSE_NOT_POSITIVE")
        self.assertEqual(result.outcome, "unconfirmed")
        self.assertIsNone(result.accepted)
        self.assertIsNone(result.command_uuid)
        self.assertEqual(self.ports.gateway.submitted_commands, [])
        self.assert_closed_affine_connections()

    def telemetry_payload(self, **changes):
        event_uuid = str(uuid4())
        self.telemetry_events.append(event_uuid)
        value = dict(event_uuid=event_uuid, source_key="edge", source_record_key="affine:" + event_uuid,
                     captured_at="2026-10-17T01:30:00-06:00", readings=dict(ph=0, orp=Decimal("321.1234")))
        value.update(changes)
        return value

    def produce(self, value):
        receipts, errors = [], []
        def run():
            try:
                receipts.append(self.executor.receive_telemetry(value))
            except Exception as error:
                errors.append(error)
        producer = Thread(target=run)
        producer.start()
        producer.join(3)
        self.assertFalse(producer.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(len(receipts), 1)
        return receipts[0]

    def test_affine_core_telemetry_preserves_utc_zero_missing_duplicates_and_conflict(self):
        executor = self.make()
        value = self.telemetry_payload()
        inserted = self.produce(value).result(5)
        self.assertEqual(inserted.outcome, "inserted")
        duplicate = self.produce(dict(value, captured_at="2026-10-17T07:30:00Z")).result(5)
        self.assertEqual(duplicate.outcome, "duplicate")
        self.assertEqual(duplicate.measurement_batch_id, inserted.measurement_batch_id)
        conflict = self.produce(dict(value, readings=dict(ph=1, orp=Decimal("321.1234")))).result(5)
        self.assertEqual((conflict.outcome, conflict.code), ("unconfirmed", "INGEST_UNCONFIRMED"))
        empty = self.telemetry_payload(readings={})
        self.assertEqual(self.produce(empty).result(5).outcome, "inserted")
        executor.leave(exit_process=True).result(5)
        self.assertTrue(executor.join(5))
        self.assert_closed_affine_connections()  # before audit READs from test thread
        row = MeasurementRepository().get_snapshot_by_event_uuid(value["event_uuid"])
        self.assertEqual(row["ph"], Decimal("0.0000"))
        self.assertEqual(row["orp"], Decimal("321.1234"))
        self.assertIsNone(row["water_level"])
        self.assertEqual(row["captured_at"], datetime(2026, 10, 17, 7, 30))
        empty_row = MeasurementRepository().get_snapshot_by_event_uuid(empty["event_uuid"])
        self.assertIsNone(empty_row["ph"])
        state = executor.telemetry_snapshot()
        self.assertEqual((state.admitted, state.inserted, state.duplicates, state.unconfirmed), (4, 2, 1, 1))
        self.assert_no_reported_change()

    def test_exit_drains_admitted_core_telemetry_before_final_receipt_and_closes_connections(self):
        executor = self.make()
        entered, release = Event(), Event()
        # The bound ingest callable was captured at startup; hold its repository
        # READ instead, keeping the real service/transaction and affine owner.
        repository = self.ports.telemetry.measurement_repository
        lookup = repository.get_snapshot_by_event_uuid
        def held_lookup(event_uuid):
            entered.set()
            if not release.wait(5):
                raise AssertionError("Core telemetry was not released")
            return lookup(event_uuid)
        repository.get_snapshot_by_event_uuid = held_lookup
        try:
            values = [self.telemetry_payload() for _ in range(3)]
            receipts = [self.produce(values[0])]
            self.assertTrue(entered.wait(2))
            receipts.extend(self.produce(value) for value in values[1:])
            off = executor.leave(exit_process=True)
            self.assertFalse(off.done())
            release.set()
            self.assertTrue(off.result(5).accepted)
            self.assertTrue(executor.join(5))
            self.assertTrue(all(receipt.result().outcome == "inserted" for receipt in receipts))
            self.assertEqual(executor.telemetry_snapshot().inserted, 3)
            self.assert_closed_affine_connections()
            for value in values:
                self.assertIsNotNone(MeasurementRepository().get_snapshot_by_event_uuid(value["event_uuid"]))
            self.assert_no_reported_change()
        finally:
            release.set()


if __name__ == "__main__":
    unittest.main()
