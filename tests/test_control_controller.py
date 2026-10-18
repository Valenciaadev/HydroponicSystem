"""Process coordinator lifecycle with synthetic services/READs, no Main wiring."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import FrozenInstanceError, replace
from decimal import Decimal
import gc
from threading import Event, Thread, get_ident
import time
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4
import weakref

from PyQt5 import sip
from PyQt5.QtCore import QThreadPool, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from controllers.control_controller import ControlController
from services.control_executor import ControlExecutor, ControlPorts
from tests.test_control_reads import rows
from tests.test_control_bridge import Consumer


class ControlControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.controllers, self.owners, self.releases = [], [], []
        self.trace = []
        self.ports = self.repository = None
        self.read_hook = None
        self.main_thread = get_ident()

    def tearDown(self):
        for release in self.releases:
            release.set()
        for controller in self.controllers:
            if not sip.isdeleted(controller):
                controller.request_exit()
                self.wait(lambda: controller.state.closed)
                sip.delete(controller)
        self.assertTrue(QThreadPool.globalInstance().waitForDone(3000))
        for owner in self.owners:
            if owner.snapshot().state != "closed":
                owner.leave(exit_process=True)
            self.assertTrue(owner.join(3))

    def wait(self, predicate):
        deadline = time.monotonic() + 3
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def gate(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        def hold():
            entered.set()
            if not release.wait(5):
                raise AssertionError("Test operation not released")
        return entered, release, hold

    def factory(self):
        gateway, commands, dosing, automation = (Mock() for _ in range(4))
        gateway.status_snapshot.return_value = dict(mode="simulation", connection_state="online")
        def command(*args, **kwargs):
            self.trace.append(("write", get_ident()))
            return dict(accepted=True, command_uuid=str(uuid4()))
        commands.request_set_state.side_effect = command
        dosing.request_manual_dose.side_effect = command
        self.ports = ControlPorts(gateway, commands, dosing, automation)
        return self.ports

    def read_factory(self):
        self.trace.append(("read_factory", get_ident()))
        repository = Mock()
        def query(**kwargs):
            self.trace.append(("read", get_ident()))
            if self.read_hook:
                self.read_hook()
            return rows()
        repository.list_actuators.side_effect = query
        repository.list_latest_commands_by_actuator.return_value = {}
        self.repository = repository
        return repository

    def make(self, *, start=True, development=False):
        owner = ControlExecutor(self.factory)
        self.owners.append(owner)
        controller = ControlController(owner, self.read_factory, development=development, tick_interval_ms=100000)
        self.controllers.append(controller)
        if start:
            controller.start()
            self.wait(lambda: controller.state.executor.state == "ready")
        return controller

    def admin(self, controller, actor=7):
        session = controller.activate_session(actor, "administrator")
        self.wait(lambda: controller.state.executor.state == "ready")
        return session

    def submit(self, controller, session=None):
        session = session or controller.state.session
        admission = controller.set_state(session, "fan", 1)
        self.assertTrue(admission.admitted, admission.code)
        return admission

    def test_constructor_is_inert_with_explicit_owner_factory_and_flags(self):
        controller = self.make(start=False)
        self.assertIsNone(self.ports)
        self.assertEqual(self.trace, [])
        self.assertFalse(controller._scheduler.isActive())
        self.assertFalse(controller.bridge._timer.isActive())
        for value in (None, 0, 1, "False"):
            with self.assertRaises(ValueError):
                ControlController(controller.executor, self.read_factory, development=value)

    def test_real_flow_reconciles_globally_after_write_with_frozen_qt_delivery(self):
        controller = self.make()
        session = self.admin(controller)
        calls, writes = [], []
        consumer = Consumer(calls)
        controller.reconciled.connect(consumer.receive)
        controller.write_finished.connect(writes.append)
        admission = self.submit(controller)
        self.wait(lambda: len(calls) == 1)
        value = calls[0][1]
        self.assertEqual(calls[0][0], self.main_thread)
        self.assertIs(value.session, session)
        self.assertEqual(value.control.result.request_id, admission.request_id)
        self.assertTrue(value.control.result.accepted)
        self.assertEqual(len(value.read.actuators), 6)
        self.assertEqual(writes[0].control, value.control)
        self.assertFalse(controller.state.busy)
        with self.assertRaises(FrozenInstanceError):
            value.session.actor_id = 9
        self.assertTrue(all(thread != self.main_thread for _, thread in self.trace))
        self.ports.commands.request_set_state.assert_called_once_with(
            "fan", 1, self.ports.gateway, requested_by_user_id=7)
        sip.delete(consumer)

    def test_missing_forged_equal_or_old_session_never_admits_a_command(self):
        controller = self.make()
        session = self.admin(controller)
        for token in (None, object(), replace(session)):
            self.assertFalse(controller.set_state(token, "fan", 1).admitted)
        replacement = controller.activate_session(7, "administrator")
        self.assertIsNot(session, replacement)
        self.assertEqual(controller.set_state(session, "fan", 1).code, "STALE_SESSION")

    def test_operator_is_read_only_and_anonymous_is_dev_toggle_only(self):
        controller = self.make()
        token = controller.activate_session(7, "operator")
        self.assertEqual(controller.set_state(token, "fan", 1).code, "FORBIDDEN")
        self.assertEqual(controller.dose(token, "flora_grow_pump", Decimal("1")).code, "FORBIDDEN")
        with self.assertRaises(ValueError):
            controller.activate_session(None, "administrator")
        dev = self.make(development=True)
        token = self.admin(dev, actor=None)
        self.assertEqual(dev.dose(token, "flora_grow_pump", Decimal("1")).code, "FORBIDDEN")
        self.submit(dev, token)
        self.wait(lambda: not dev.state.busy)
        self.ports.commands.request_set_state.assert_called_once_with(
            "fan", 1, self.ports.gateway, requested_by_user_id=None)

    def test_invalid_intents_and_identity_are_bounded_before_dispatch(self):
        controller = self.make()
        token = self.admin(controller)
        for actor in (True, 0, -1, "7"):
            with self.assertRaises(ValueError):
                controller.activate_session(actor, "administrator")
        for key, target in (("bad", 1), ("fan", True), ("fan", 2)):
            self.assertEqual(controller.set_state(token, key, target).code, "INVALID_INTENT")
        self.ports.commands.request_set_state.assert_not_called()

    def test_decimal_dose_keeps_original_actor_and_single_domain_call(self):
        controller = self.make()
        token = self.admin(controller)
        admission = controller.dose(token, "flora_grow_pump", Decimal("8.3"))
        self.assertTrue(admission.admitted)
        self.wait(lambda: not controller.state.busy)
        self.ports.dosing.request_manual_dose.assert_called_once_with(
            "flora_grow_pump", Decimal("8.3"), self.ports.gateway, requested_by_user_id=7)

    def test_slow_read_keeps_busy_and_qt_alive_without_overlapping_reads_or_writes(self):
        controller = self.make()
        session = self.admin(controller)
        entered, release, hold = self.gate()
        self.read_hook = hold
        self.submit(controller)
        self.wait(entered.is_set)
        pulses = []
        timer = QTimer()
        timer.timeout.connect(lambda: pulses.append(1))
        timer.start(2)
        self.wait(lambda: len(pulses) >= 3)
        for _ in range(100):
            self.assertEqual(controller.set_state(session, "fan", 0).code, "BUSY")
            self.assertFalse(controller.retry_reconciliation(session))
        self.assertEqual([name for name, _ in self.trace].count("read"), 1)
        self.assertTrue(controller.bridge.busy)
        release.set()
        self.wait(lambda: not controller.state.busy)
        timer.stop()

    def test_failed_read_holds_slot_until_explicit_read_only_retry_without_repeating_write(self):
        controller = self.make()
        session = self.admin(controller)
        self.read_hook = Mock(side_effect=RuntimeError("private password SELECT"))
        failures, success = [], []
        controller.reconciliation_failed.connect(failures.append)
        controller.reconciled.connect(success.append)
        self.submit(controller)
        self.wait(lambda: len(failures) == 1)
        self.assertTrue(failures[0].control.result.accepted)
        self.assertEqual(failures[0].read.code, "READ_UNCONFIRMED")
        self.assertNotIn("private", repr(failures))
        self.assertTrue(controller.state.busy)
        self.assertEqual(controller.set_state(session, "fan", 1).code, "BUSY")
        self.read_hook = None
        self.assertTrue(controller.retry_reconciliation(session))
        self.wait(lambda: len(success) == 1)
        self.assertFalse(controller.state.busy)
        self.assertEqual(self.ports.commands.request_set_state.call_count, 1)

    def test_ambiguous_write_still_reconciles_once_without_retry_or_false_rejection(self):
        controller = self.make()
        self.admin(controller)
        self.ports.commands.request_set_state.side_effect = RuntimeError("private")
        complete = []
        controller.reconciled.connect(complete.append)
        self.submit(controller)
        self.wait(lambda: len(complete) == 1)
        self.assertIsNone(complete[0].control.result.accepted)
        self.assertEqual(complete[0].control.result.outcome, "unconfirmed")
        self.assertEqual(self.ports.commands.request_set_state.call_count, 1)
        self.assertNotIn("private", repr(complete))

    def test_destroyed_page_does_not_lose_reconciliation_or_leave_busy_forever(self):
        controller = self.make()
        self.admin(controller)
        entered, release, hold = self.gate()
        self.read_hook = hold
        consumer = Consumer([])
        controller.reconciled.connect(consumer.receive)
        self.submit(controller)
        self.wait(entered.is_set)
        ref = weakref.ref(consumer)
        sip.delete(consumer)
        del consumer
        gc.collect()
        self.assertIsNone(ref())
        release.set()
        self.wait(lambda: not controller.state.busy)
        self.assertFalse(controller.bridge.busy)

    def test_logout_discards_late_read_but_retains_slot_until_worker_finishes(self):
        controller = self.make()
        old = self.admin(controller)
        entered, release, hold = self.gate()
        self.read_hook = hold
        complete = []
        controller.reconciled.connect(complete.append)
        self.submit(controller)
        self.wait(entered.is_set)
        controller.logout()
        new = controller.activate_session(9, "administrator")
        self.assertEqual(controller.set_state(new, "fan", 1).code, "BUSY")
        self.assertFalse(controller.retry_reconciliation(old))
        release.set()
        self.wait(lambda: not controller.state.busy and controller.state.executor.state == "ready")
        self.assertEqual(complete, [])
        self.assertEqual(self.ports.commands.request_set_state.call_count, 7)

    def test_started_write_finishes_after_logout_without_stale_read_or_user_notice(self):
        controller = self.make()
        self.admin(controller)
        entered, release, hold = self.gate()
        original = self.ports.commands.request_set_state.side_effect
        def command(*args, **kwargs):
            if args[1] == 1:
                hold()
            return original(*args, **kwargs)
        self.ports.commands.request_set_state.side_effect = command
        results = []
        controller.write_finished.connect(results.append)
        self.submit(controller)
        self.assertTrue(entered.wait(1))
        controller.logout()
        release.set()
        self.wait(lambda: controller.state.executor.state == "ready")
        self.assertEqual(results, [])
        self.assertIsNone(self.repository)
        self.assertEqual(self.ports.commands.request_set_state.call_count, 7)

    def test_ticks_survive_logout_and_coalesce_while_busy_without_a_second_engine(self):
        controller = self.make()
        self.admin(controller)
        barrier = controller.logout()
        self.wait(lambda: barrier.done())
        entered, release, hold = self.gate()
        self.ports.automation.tick.side_effect = hold
        receipt = controller.tick()
        self.assertTrue(entered.wait(1))
        for _ in range(100):
            self.assertIs(controller.tick(), receipt)
        release.set()
        self.wait(lambda: receipt.done())
        self.assertTrue(controller._scheduler.isActive())
        self.assertEqual(self.ports.automation.tick.call_count, 1)

    def test_exit_waits_for_owner_close_and_global_read_with_qt_alive_and_no_quit_call(self):
        controller = self.make()
        self.admin(controller)
        entered, release, hold = self.gate()
        self.read_hook = hold
        self.submit(controller)
        self.wait(entered.is_set)
        closed = []
        controller.shutdown_ready.connect(closed.append)
        controller.request_exit()
        controller.request_exit()
        self.wait(lambda: controller.executor.join())
        self.assertEqual(closed, [])
        self.assertTrue(controller.state.closing)
        self.assertFalse(controller._scheduler.isActive())
        self.assertIsNone(controller.activate_session(8, "administrator"))
        release.set()
        self.wait(lambda: len(closed) == 1)
        self.assertTrue(controller.state.closed)
        self.assertEqual(self.ports.commands.request_set_state.call_count, 7)
        self.assertEqual(self.ports.gateway.close.call_count, 1)

    def test_exit_before_start_does_not_build_ports_and_notifies_once(self):
        controller = self.make(start=False)
        result = []
        controller.shutdown_ready.connect(result.append)
        controller.request_exit()
        controller.request_exit()
        self.wait(lambda: len(result) == 1)
        self.assertIsNone(controller.start())
        self.assertEqual(result[0].control.result.code, "NOT_STARTED")
        self.assertEqual(self.trace, [])

    def test_read_failed_during_exit_is_reported_without_replaying_or_blocking_forever(self):
        controller = self.make()
        self.admin(controller)
        entered, release, hold = self.gate()
        def fail():
            hold()
            raise RuntimeError("private")
        self.read_hook = fail
        self.submit(controller)
        self.wait(entered.is_set)
        result = []
        controller.shutdown_ready.connect(result.append)
        controller.request_exit()
        release.set()
        self.wait(lambda: len(result) == 1)
        self.assertTrue(result[0].read_failed)
        self.assertNotIn("private", repr(result))

    def test_reentrant_logout_before_read_delivery_discards_old_reconciled_signal(self):
        controller = self.make()
        self.admin(controller)
        calls = []
        controller.reconciled.connect(calls.append)
        controller.state_changed.connect(lambda state: controller.logout()
                                         if not state.busy and state.session is not None else None)
        self.submit(controller)
        self.wait(lambda: controller.state.session is None)
        self.assertEqual(calls, [])

    def test_reentrant_retry_suppresses_failure_notice_from_previous_read_attempt(self):
        controller = self.make()
        session = self.admin(controller)
        self.read_hook = Mock(side_effect=RuntimeError("private"))
        calls = []
        controller.reconciliation_failed.connect(calls.append)
        def retry(state):
            if state.read_phase == "failed":
                self.read_hook = None
                controller.retry_reconciliation(session)
        controller.state_changed.connect(retry)
        self.submit(controller)
        self.wait(lambda: not controller.state.busy)
        self.assertEqual(calls, [])
        self.assertEqual(self.ports.commands.request_set_state.call_count, 1)

    def test_reentrant_session_activation_does_not_overwrite_newer_nested_session(self):
        controller = self.make()
        self.admin(controller)
        controller.state_changed.connect(lambda state: controller.activate_session(9, "administrator")
                                         if state.session is None and not state.closing else None)
        result = controller.activate_session(8, "administrator")
        self.assertIsNone(result)
        self.assertEqual(controller.state.session.actor_id, 9)

    def test_external_epoch_invalidation_clears_identity_without_a_second_barrier(self):
        controller = self.make()
        session = self.admin(controller)
        barrier = controller.executor.leave()
        self.wait(lambda: controller.state.session is None and barrier.done())
        self.assertEqual(controller.set_state(session, "fan", 1).code, "STALE_SESSION")
        self.assertEqual(self.ports.commands.request_set_state.call_count, 6)

    def test_dispatch_failure_is_a_read_failure_with_retry_not_a_write_retry(self):
        controller = self.make()
        session = self.admin(controller)
        with patch.object(QThreadPool, "start", side_effect=RuntimeError("private-dispatch")):
            self.submit(controller)
            self.wait(lambda: controller.state.read_phase == "failed")
        self.assertTrue(controller.state.busy)
        self.assertTrue(controller.retry_reconciliation(session))
        self.wait(lambda: not controller.state.busy)
        self.assertEqual(self.ports.commands.request_set_state.call_count, 1)

    def test_deleting_controller_from_reconciled_or_state_signal_does_not_touch_deleted_qt(self):
        for signal in ("reconciled", "state_changed"):
            controller = self.make()
            self.admin(controller)
            if signal == "state_changed":
                controller.state_changed.connect(lambda state, target=controller:
                                                 sip.delete(target) if not state.busy else None)
            else:
                controller.reconciled.connect(lambda result, target=controller: sip.delete(target))
            self.submit(controller)
            self.wait(lambda: sip.isdeleted(controller))
            self.assertTrue(controller.executor.snapshot().state == "ready")

    def test_deleted_controller_is_not_retained_by_worker_and_does_not_stop_owner(self):
        controller = self.make()
        self.admin(controller)
        entered, release, hold = self.gate()
        self.read_hook = hold
        self.submit(controller)
        self.wait(entered.is_set)
        owner, ref = controller.executor, weakref.ref(controller)
        sip.delete(controller)
        self.controllers.remove(controller)
        del controller
        gc.collect()
        self.assertIsNone(ref())
        self.assertEqual(owner.snapshot().state, "ready")
        release.set()

    def test_foreign_thread_calls_are_rejected_before_state_or_io_mutation(self):
        controller = self.make(start=False)
        failures = []
        def foreign():
            for call in (controller.start, controller.logout, controller.request_exit, controller.tick,
                         lambda: controller.activate_session(7, "administrator"),
                         lambda: controller.set_state(None, "fan", 1),
                         lambda: controller.retry_reconciliation(None), lambda: controller.state):
                try:
                    call()
                except RuntimeError:
                    failures.append(1)
        thread = Thread(target=foreign)
        thread.start()
        thread.join(1)
        self.assertEqual(len(failures), 8)
        self.assertEqual(self.trace, [])

    def test_reentrant_new_write_after_read_does_not_publish_old_snapshot_over_it(self):
        controller = self.make()
        session = self.admin(controller)
        results, admissions = [], []
        controller.reconciled.connect(results.append)
        def submit_again(state):
            if not state.busy and state.session is session and not admissions:
                admissions.append(controller.set_state(session, "fan", 0))
        controller.state_changed.connect(submit_again)
        first = self.submit(controller)
        self.wait(lambda: len(results) == 1 and not controller.state.busy)
        self.assertTrue(admissions[0].admitted)
        self.assertNotEqual(results[0].control.result.request_id, first.request_id)
        self.assertEqual(results[0].control.result.request_id, admissions[0].request_id)

    def test_reentrant_exit_from_write_signal_preserves_one_operation_and_off_batch(self):
        controller = self.make()
        self.admin(controller)
        controller.write_finished.connect(lambda value: controller.request_exit())
        closed, reconciled = [], []
        controller.shutdown_ready.connect(closed.append)
        controller.reconciled.connect(reconciled.append)
        self.submit(controller)
        self.wait(lambda: len(closed) == 1)
        self.assertEqual(reconciled, [])
        self.assertEqual(self.ports.commands.request_set_state.call_count, 7)

    def test_later_slots_of_same_public_signal_must_also_check_session(self):
        controller = self.make()
        session = self.admin(controller)
        consumer = []
        controller.reconciled.connect(lambda value: controller.logout())
        controller.reconciled.connect(lambda value: consumer.append(value)
                                      if value.session is controller.state.session else None)
        self.submit(controller, session)
        self.wait(lambda: controller.state.session is None)
        self.assertEqual(consumer, [])

    def test_unavailable_owner_rejection_is_immediate_without_read_or_false_admission(self):
        controller = self.make(start=False)
        token = controller.activate_session(7, "administrator")
        admission = controller.set_state(token, "fan", 1)
        self.assertFalse(admission.admitted)
        self.assertEqual(admission.code, "NOT_READY")
        self.assertFalse(controller.state.busy)
        self.assertIsNone(self.repository)

    def test_login_after_measurement_does_not_replay_previous_session_snapshot(self):
        from tests.test_edge_telemetry_ingestion_service import payload
        controller = self.make()
        # Simulate a post-persistence bridge cache without installing a producer in Main.
        from services.control_telemetry import TelemetrySnapshot, TelemetryResult
        from views.control_bridge import TelemetryDelivery
        from dataclasses import replace
        state = controller.executor.telemetry_snapshot()
        inserted = TelemetryResult(str(uuid4()), payload()["event_uuid"], "inserted",
                                   measurement_batch_id=1, snapshot=TelemetrySnapshot.capture(payload()))
        state = replace(state, inserted=1, last_result=inserted, latest_inserted=inserted)
        with patch.object(controller.executor, "telemetry_snapshot", return_value=state):
            session = self.admin(controller)
        values = []
        controller.telemetry_changed.connect(values.append)
        controller._telemetry(TelemetryDelivery(state, session.epoch, controller.bridge.state.generation))
        self.assertEqual(values[0].delivery.state.inserted, 1)
        self.assertIsNone(values[0].delivery.state.latest_inserted)
        self.assertIsNone(values[0].delivery.state.last_result)


if __name__ == "__main__":
    unittest.main()
