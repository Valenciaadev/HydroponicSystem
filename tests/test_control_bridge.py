"""Isolated Qt/owner lifecycle; synthetic ports, no DB/hardware or Main wiring."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import FrozenInstanceError
from decimal import Decimal
from threading import Event, Thread, get_ident
import time
import unittest
from unittest.mock import Mock, patch
import weakref
import gc

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QObject, QTimer, pyqtSlot
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget

from services.control_executor import ControlExecutor, ControlIntent, ControlPorts
from views.control_bridge import ControlBridge


COMMAND_UUID = "22222222-2222-4222-8222-222222222222"


class Consumer(QWidget):
    def __init__(self, calls):
        super().__init__()
        self.calls = calls

    @pyqtSlot(object)
    def receive(self, value):
        self.calls.append((get_ident(), value))


class ControlBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.executors, self.bridges, self.gates = [], [], []
        self.trace = []
        self.ports = None
        self.main_thread = get_ident()

    def tearDown(self):
        for gate in self.gates:
            gate.set()
        for executor in self.executors:
            executor.leave(exit_process=True)
            self.assertTrue(executor.join(3), "Control owner did not finish")
        for bridge in self.bridges:
            if not sip.isdeleted(bridge):
                bridge.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def event(self, label):
        self.trace.append((label, get_ident()))

    def factory(self):
        self.event("factory")
        gateway, commands, dosing, automation = Mock(), Mock(), Mock(), Mock()
        gateway.start.side_effect = lambda: self.event("start")
        gateway.close.side_effect = lambda: self.event("close")
        gateway.is_available.side_effect = lambda: (self.event("available"), True)[1]
        gateway.status_snapshot.side_effect = lambda: (self.event("status"), {
            "mode": "simulation", "connection_state": "online", "private": "not-public",
        })[1]
        commands.request_set_state.side_effect = lambda *a, **kw: self.command()
        dosing.request_manual_dose.side_effect = lambda *a, **kw: self.command()
        automation.recover_abandoned.side_effect = lambda: self.event("recovery")
        automation.tick.side_effect = lambda: self.event("tick")
        self.ports = ControlPorts(gateway, commands, dosing, automation)
        return self.ports

    def command(self):
        self.event("command")
        return {"accepted": True, "command_uuid": COMMAND_UUID, "tracking_error": None}

    def make(self, factory=None, *, start=True):
        executor = ControlExecutor(factory or self.factory)
        self.executors.append(executor)
        bridge = ControlBridge(executor, poll_interval_ms=5)
        self.bridges.append(bridge)
        if start:
            bridge.start()
            self.wait(lambda: bridge.state.executor.state == "ready" and not bridge._pending)
        return bridge, executor

    def wait(self, predicate, seconds=3):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def gate(self):
        entered, release = Event(), Event()
        self.gates.append(release)
        def held():
            entered.set()
            if not release.wait(3):
                raise AssertionError("Held test operation was not released")
        return entered, release, held

    def intent(self, executor, **changes):
        values = dict(kind="set_state", actuator_key="fan", epoch=executor.snapshot().epoch,
                      actor_id=7, target_state=1)
        values.update(changes)
        return ControlIntent(**values)

    def test_constructor_is_inert_without_building_ports(self):
        factory = Mock(side_effect=self.factory)
        bridge, executor = self.make(factory, start=False)
        factory.assert_not_called()
        self.assertEqual(executor.snapshot().state, "new")
        self.assertFalse(bridge._timer.isActive())
        self.assertEqual(bridge.state.executor.epoch, 0)

    def test_queued_results_and_state_are_immutable_on_qt_thread_ports_are_affine(self):
        bridge, executor = self.make()
        consumer = Consumer([])
        bridge.result_ready.connect(consumer.receive)
        states = []
        bridge.state_changed.connect(lambda state: states.append((get_ident(), state)))
        receipt = bridge.submit(self.intent(executor))
        receipt.result(3)  # test only: bridge never waits
        bridge.poll()
        self.assertEqual(consumer.calls, [])  # private wake is explicitly queued
        self.wait(lambda: len(consumer.calls) == 1)
        delivery = consumer.calls[0][1]
        self.assertEqual(delivery.result.request_id, receipt.request_id)
        self.assertTrue(delivery.result.accepted)
        self.assertNotEqual(delivery.result.command_uuid, receipt.request_id)
        with self.assertRaises(FrozenInstanceError):
            delivery.epoch = 10
        with self.assertRaises(FrozenInstanceError):
            delivery.result.accepted = False
        self.assertTrue(all(thread == self.main_thread for thread, _ in consumer.calls + states))
        self.assertEqual(len({thread for _, thread in self.trace}), 1)
        self.assertNotEqual(self.trace[0][1], self.main_thread)
        self.assertNotIn("not-public", repr(bridge.state))
        consumer.deleteLater()

    def test_slow_manual_keeps_qt_timer_live_and_busy_until_exact_reconciliation(self):
        bridge, executor = self.make()
        entered, release, held = self.gate()
        self.ports.commands.request_set_state.side_effect = lambda *a, **kw: (held(), self.command())[1]
        results, heartbeats = [], []
        bridge.result_ready.connect(results.append)
        timer = QTimer()
        timer.timeout.connect(lambda: heartbeats.append(1))
        timer.start(2)
        receipt = bridge.submit(self.intent(executor))
        self.assertTrue(entered.wait(1))
        self.wait(lambda: len(heartbeats) >= 3)
        self.assertTrue(bridge.busy)
        self.assertFalse(bridge.reconcile(receipt.request_id, 0))  # not delivered yet
        self.assertIsNone(bridge.submit(self.intent(executor)))
        release.set()
        self.wait(lambda: len(results) == 1)
        self.assertTrue(bridge.busy)  # worker finished, READ reconciliation pending
        self.assertIsNone(bridge.submit(self.intent(executor)))
        self.assertFalse(bridge.reconcile("old-request", 0))
        self.assertFalse(bridge.reconcile(receipt.request_id, True))
        self.assertFalse(bridge.reconcile(receipt.request_id, 1))
        self.assertTrue(bridge.reconcile(receipt.request_id, 0))
        self.assertFalse(bridge.busy)
        timer.stop()

    def test_dose_preserves_decimal_actor_and_tracking_warning_without_ack(self):
        bridge, executor = self.make()
        self.ports.dosing.request_manual_dose.side_effect = None
        self.ports.dosing.request_manual_dose.return_value = {
            "accepted": True, "command_uuid": COMMAND_UUID, "tracking_error": RuntimeError("private"),
        }
        results = []
        bridge.result_ready.connect(results.append)
        receipt = bridge.submit(self.intent(executor, kind="dose", actuator_key="flora_grow_pump",
                                            target_state=None, amount_ml=Decimal("8.3")))
        self.wait(lambda: len(results) == 1)
        self.assertEqual(results[0].result.outcome, "accepted")
        self.assertTrue(results[0].result.tracking_warning)
        self.assertNotIn("private", repr(results))
        self.ports.dosing.request_manual_dose.assert_called_once_with(
            "flora_grow_pump", Decimal("8.3"), self.ports.gateway, requested_by_user_id=7)
        self.assertTrue(bridge.reconcile(receipt.request_id, 0))

    def test_none_dev_actor_and_immediate_stale_rejection_do_not_hold_slot(self):
        bridge, executor = self.make()
        results = []
        bridge.result_ready.connect(results.append)
        rejected = bridge.submit(self.intent(executor, epoch=99))
        self.assertEqual(rejected.result().code, "STALE_SESSION")
        self.assertFalse(bridge.busy)
        self.assertEqual(bridge._pending, {})
        receipt = bridge.submit(self.intent(executor, actor_id=None))
        self.wait(lambda: len(results) == 1)
        self.ports.commands.request_set_state.assert_called_once_with(
            "fan", 1, self.ports.gateway, requested_by_user_id=None)
        self.assertTrue(bridge.reconcile(receipt.request_id, 0))

    def test_result_error_remains_ambiguous_and_requires_reconciliation_without_retry(self):
        bridge, executor = self.make()
        self.ports.commands.request_set_state.side_effect = RuntimeError("password=private; SELECT")
        results = []
        bridge.result_ready.connect(results.append)
        receipt = bridge.submit(self.intent(executor))
        self.wait(lambda: len(results) == 1)
        self.assertEqual(results[0].result.outcome, "unconfirmed")
        self.assertIsNone(results[0].result.accepted)
        self.assertNotIn("private", repr(results))
        self.assertEqual(self.ports.commands.request_set_state.call_count, 1)
        self.assertTrue(bridge.busy)
        self.assertTrue(bridge.reconcile(receipt.request_id, 0))
        self.ports.commands.request_set_state.side_effect = lambda *a, **kw: self.command()

    def test_repeated_start_tick_status_and_poll_have_bounded_registry_and_wakeup(self):
        bridge, executor = self.make()
        entered, release, held = self.gate()
        self.ports.automation.tick.side_effect = held
        tick = bridge.tick()
        self.assertTrue(entered.wait(1))
        status = bridge.refresh_status()
        for _ in range(200):
            self.assertIs(bridge.tick(), tick)
            self.assertIs(bridge.refresh_status(), status)
            bridge.start()
            bridge.poll()
        self.assertEqual(set(bridge._pending), {"tick", "status"})
        self.assertLessEqual(len(bridge._ready), 2)
        self.assertTrue(bridge._wake_queued)
        self.assertEqual(executor.snapshot().queued, 1)
        release.set()
        self.wait(lambda: not bridge._pending)
        self.assertEqual(self.ports.automation.tick.call_count, 1)
        self.assertLessEqual(len(bridge._last_ids), 3)

    def test_cached_state_poll_never_calls_gateway_on_qt_thread_or_refreshes_io(self):
        bridge, executor = self.make()
        before = len(self.trace)
        for _ in range(100):
            bridge.poll()
            self.assertTrue(bridge.state.executor.gateway.available)
        self.assertEqual(len(self.trace), before)
        receipt = bridge.refresh_status()
        self.wait(lambda: receipt.done() and not bridge._pending)
        self.assertGreater(len(self.trace), before)
        self.assertTrue(all(thread != self.main_thread for _, thread in self.trace))

    def test_logout_discards_result_already_queued_for_old_session(self):
        bridge, executor = self.make()
        results = []
        bridge.result_ready.connect(results.append)
        receipt = bridge.submit(self.intent(executor))
        receipt.result(3)
        bridge.poll()
        barrier = bridge.leave()
        self.wait(lambda: barrier.done() and not bridge._pending)
        self.assertNotIn(receipt.request_id, [item.result.request_id for item in results])
        self.assertEqual([item.result.operation for item in results], ["safe_off"])
        self.assertFalse(bridge.busy)
        self.assertFalse(bridge.reconcile(receipt.request_id, 0))

    def test_logout_while_started_retains_operation_then_off_and_accepts_new_actor(self):
        bridge, executor = self.make()
        entered, release, held = self.gate()
        def command(key, state, gateway, **kwargs):
            if state == 1:
                held()
            return self.command()
        self.ports.commands.request_set_state.side_effect = command
        results = []
        bridge.result_ready.connect(results.append)
        old = bridge.submit(self.intent(executor))
        self.assertTrue(entered.wait(1))
        barrier = bridge.leave()
        self.assertFalse(bridge.busy)
        rejected = bridge.submit(self.intent(executor, actor_id=9))
        self.assertEqual(rejected.result().code, "NOT_READY")
        self.assertFalse(barrier.done())
        release.set()
        self.wait(lambda: barrier.done() and not bridge._pending)
        self.assertNotIn(old.request_id, [item.result.request_id for item in results])
        new = bridge.submit(self.intent(executor, actor_id=9, target_state=0))
        self.wait(lambda: len(results) == 2)
        self.assertEqual(results[-1].epoch, 1)
        self.assertTrue(bridge.reconcile(new.request_id, 1))
        actors = [call.kwargs["requested_by_user_id"] for call in self.ports.commands.request_set_state.call_args_list]
        self.assertEqual(actors, [7] + [None] * 6 + [9])

    def test_pending_manual_is_discarded_before_start_without_domain_call(self):
        bridge, executor = self.make()
        with executor._condition:  # retain the actual dequeue boundary deterministically
            receipt = bridge.submit(self.intent(executor))
            barrier = bridge.leave()
        self.wait(lambda: barrier.done() and not bridge._pending)
        self.assertEqual(receipt.result().outcome, "discarded")
        self.assertEqual(self.ports.commands.request_set_state.call_count, 6)

    def test_logout_to_exit_coalesces_off_and_waits_for_close_with_qt_live(self):
        bridge, executor = self.make()
        entered, release, held = self.gate()
        self.ports.gateway.close.side_effect = lambda: (held(), self.event("close"))
        shutdown = []
        bridge.shutdown_ready.connect(shutdown.append)
        with executor._condition:
            logout = bridge.leave()
            # Retain dequeue so upgrade tests ONE still-pending barrier.
            exit_receipt = bridge.leave(exit_process=True)
        self.assertIs(exit_receipt, logout)
        self.assertIs(bridge.leave(exit_process=True), exit_receipt)
        self.assertIs(bridge.leave(), exit_receipt)
        self.assertTrue(entered.wait(1))
        QTest.qWait(20)
        self.assertEqual(shutdown, [])
        self.assertIsNone(bridge.submit(self.intent(executor)))
        self.assertFalse(executor.join())
        release.set()
        self.wait(lambda: len(shutdown) == 1)
        self.assertTrue(executor.join())
        self.assertEqual(self.ports.commands.request_set_state.call_count, 6)
        self.assertEqual(self.ports.gateway.close.call_count, 1)
        self.assertFalse(bridge._timer.isActive())

    def test_exit_before_start_never_creates_ports_and_emits_shutdown_once_queued(self):
        factory = Mock()
        bridge, executor = self.make(factory, start=False)
        shutdown = []
        bridge.shutdown_ready.connect(shutdown.append)
        receipt = bridge.leave(exit_process=True)
        bridge.poll()
        self.assertEqual(shutdown, [])
        self.wait(lambda: len(shutdown) == 1)
        self.assertEqual(shutdown[0].result.code, "NOT_STARTED")
        self.assertIs(bridge.leave(exit_process=True), receipt)
        bridge.start()
        QTest.qWait(10)
        self.assertEqual(len(shutdown), 1)
        factory.assert_not_called()

    def test_shutdown_waits_for_actual_join_not_just_completed_receipt(self):
        bridge, executor = self.make()
        shutdown = []
        bridge.shutdown_ready.connect(shutdown.append)
        with patch.object(executor, "join", return_value=False):
            receipt = bridge.leave(exit_process=True)
            receipt.result(3)
            QTest.qWait(15)
            self.assertEqual(shutdown, [])
        self.wait(lambda: len(shutdown) == 1)

    def test_close_failure_is_public_unconfirmed_not_physical_stop_or_repeated_batch(self):
        bridge, executor = self.make()
        self.ports.gateway.close.side_effect = RuntimeError("private-close")
        shutdown = []
        bridge.shutdown_ready.connect(shutdown.append)
        bridge.leave(exit_process=True)
        self.wait(lambda: len(shutdown) == 1)
        self.assertEqual(shutdown[0].result.code, "CLOSE_UNCONFIRMED")
        self.assertTrue(shutdown[0].result.accepted)
        self.assertEqual(shutdown[0].result.outcome, "unconfirmed")
        self.assertNotIn("private-close", repr(shutdown))
        self.assertEqual(self.ports.commands.request_set_state.call_count, 6)

    def test_start_failure_then_exit_releases_qt_lifecycle_without_retry(self):
        factory = Mock(side_effect=RuntimeError("private-start"))
        bridge, executor = self.make(factory, start=False)
        results, shutdown = [], []
        bridge.result_ready.connect(results.append)
        bridge.shutdown_ready.connect(shutdown.append)
        bridge.start()
        self.wait(lambda: len(results) == 1)
        self.assertEqual(results[0].result.code, "START_FAILED")
        bridge.start()
        self.assertEqual(len(bridge._pending), 0)
        bridge.leave(exit_process=True)
        self.wait(lambda: len(shutdown) == 1)
        self.assertEqual(shutdown[0].result.code, "CLOSED")
        factory.assert_called_once()

    def test_deleted_consumer_disconnects_and_is_not_retained_while_owner_runs(self):
        bridge, executor = self.make()
        entered, release, held = self.gate()
        self.ports.commands.request_set_state.side_effect = lambda *a, **kw: (held(), self.command())[1]
        calls, others = [], []
        consumer = Consumer(calls)
        ref = weakref.ref(consumer)
        bridge.result_ready.connect(consumer.receive)
        bridge.result_ready.connect(others.append)
        receipt = bridge.submit(self.intent(executor))
        self.assertTrue(entered.wait(1))
        consumer.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        del consumer
        gc.collect()
        self.assertIsNone(ref())
        release.set()
        self.wait(lambda: len(others) == 1)
        self.assertEqual(calls, [])
        self.assertTrue(receipt.done())

    def test_deleted_bridge_does_not_close_owner_or_deliver_queued_callbacks(self):
        bridge, executor = self.make()
        results = []
        bridge.result_ready.connect(results.append)
        receipt = bridge.submit(self.intent(executor))
        receipt.result(3)
        bridge.poll()
        bridge.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QTest.qWait(10)
        self.assertEqual(results, [])
        self.assertEqual(executor.snapshot().state, "ready")
        self.ports.gateway.close.assert_not_called()
        ref = weakref.ref(bridge)
        self.bridges.remove(bridge)
        del bridge
        gc.collect()
        self.assertIsNone(ref())  # executor holds no Qt signal/callback to bridge
        executor.leave(exit_process=True)
        self.assertTrue(executor.join(3))

    def test_only_latest_state_is_queued_and_reverted_intermediate_state_is_cleared(self):
        bridge, executor = self.make()
        states = []
        bridge.state_changed.connect(states.append)
        entered, release, held = self.gate()
        self.ports.automation.tick.side_effect = held
        receipt = executor.tick()  # synthetic external activity, same epoch
        self.assertTrue(entered.wait(1))
        bridge.poll()
        self.assertEqual(bridge._ready_state.executor.active, "tick")
        release.set()
        receipt.result(3)
        bridge.poll()
        self.assertIsNone(bridge._ready_state)
        QTest.qWait(10)
        self.assertEqual(states, [])

    def test_invalid_bridge_interval_executor_and_intent_fail_before_admission(self):
        bridge, executor = self.make(start=False)
        for interval in (True, 0, -1, 0.5):
            with self.subTest(interval=interval), self.assertRaises(ValueError):
                ControlBridge(executor, poll_interval_ms=interval)
        with self.assertRaises(TypeError):
            ControlBridge(object())
        with self.assertRaises(TypeError):
            bridge.submit({"actor_id": 7})
        self.assertEqual(executor.snapshot().state, "new")
        self.assertFalse(bridge.busy)

    def test_reentrant_logout_from_state_slot_suppresses_old_ready_manual(self):
        bridge, executor = self.make()
        results = []
        bridge.result_ready.connect(results.append)
        receipt = bridge.submit(self.intent(executor))
        receipt.result(3)
        bridge.state_changed.connect(lambda state: bridge.leave() if state.manual_request_id else None)
        bridge.poll()
        self.wait(lambda: not bridge._pending)
        self.assertNotIn(receipt.request_id, [item.result.request_id for item in results])

    def test_reentrant_deletion_from_state_or_result_slot_does_not_touch_deleted_qt(self):
        for signal_name in ("state_changed", "result_ready"):
            with self.subTest(signal=signal_name):
                bridge, executor = self.make()
                getattr(bridge, signal_name).connect(lambda value, target=bridge: sip.delete(target))
                receipt = bridge.submit(self.intent(executor))
                receipt.result(3)
                bridge.poll()
                self.wait(lambda: sip.isdeleted(bridge))
                self.assertEqual(executor.snapshot().state, "ready")

    def test_reentrant_exit_from_manual_result_suppresses_following_old_tick(self):
        bridge, executor = self.make()
        results, shutdown = [], []
        bridge.result_ready.connect(results.append)
        bridge.result_ready.connect(lambda item: bridge.leave(exit_process=True) if item.result.operation == "set_state" else None)
        bridge.shutdown_ready.connect(shutdown.append)
        receipt = bridge.submit(self.intent(executor))
        receipt.result(3)
        tick = bridge.tick()
        tick.result(3)
        bridge.poll()
        self.wait(lambda: len(shutdown) == 1)
        self.assertEqual([item.result.operation for item in results], ["set_state", "safe_off"])

    def test_external_epoch_change_between_poll_and_delivery_fails_closed(self):
        bridge, executor = self.make()
        results, states = [], []
        bridge.result_ready.connect(results.append)
        bridge.state_changed.connect(states.append)
        receipt = bridge.submit(self.intent(executor))
        receipt.result(3)
        bridge.poll()
        executor.leave().result(3)  # deliberate misuse: owner normally only called through bridge
        QTest.qWait(15)
        self.assertEqual(results, [])
        self.assertTrue(all(state.executor.epoch == 1 for state in states))
        self.assertFalse(bridge.reconcile(receipt.request_id, 0))

    def test_foreign_thread_api_is_rejected_before_any_port_or_registry_mutation(self):
        bridge, executor = self.make()
        failures = []
        def foreign():
            for call in (bridge.start, bridge.tick, bridge.refresh_status, bridge.poll, bridge.leave,
                         lambda: bridge.submit(self.intent(executor)),
                         lambda: bridge.reconcile("wrong", 0), lambda: bridge.state, lambda: bridge.busy):
                try:
                    call()
                except RuntimeError:
                    failures.append(1)
        before = len(self.trace)
        thread = Thread(target=foreign)
        thread.start()
        thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(failures), 9)
        self.assertEqual(len(self.trace), before)
        self.assertEqual(bridge._pending, {})


if __name__ == "__main__":
    unittest.main()
