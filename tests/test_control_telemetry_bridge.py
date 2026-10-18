"""Queued presentation AFTER ingestion, no Main wiring/DB/hardware."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import FrozenInstanceError
import gc
from threading import Event, Thread, get_ident
import time
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4
import weakref

from PyQt5 import sip
from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from services.control_executor import ControlExecutor, ControlIntent, ControlPorts
from services.control_telemetry import TelemetryAdmissionError
from tests.test_control_bridge import Consumer
from tests.test_edge_telemetry_ingestion_service import payload
from views.control_bridge import ControlBridge


class ControlTelemetryBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.executors, self.bridges, self.gates, self.producers = [], [], [], []
        self.trace, self.calls, self.errors = [], [], []
        self.ports = None
        self.main_thread = get_ident()

    def tearDown(self):
        for gate in self.gates:
            gate.set()
        for executor in self.executors:
            executor.leave(exit_process=True)
            self.assertTrue(executor.join(5))
        for producer in self.producers:
            producer.join(3)
            self.assertFalse(producer.is_alive())
        for bridge in self.bridges:
            if not sip.isdeleted(bridge):
                sip.delete(bridge)
        self.assertEqual(self.errors, [])

    def factory(self):
        gateway, commands, dosing, automation, telemetry = (Mock() for _ in range(5))
        gateway.subscribe_telemetry.return_value = lambda: self.trace.append(("unsubscribe", get_ident()))
        gateway.status_snapshot.return_value = {"mode": "simulation", "connection_state": "online"}
        commands.request_set_state.return_value = dict(accepted=True, command_uuid=str(uuid4()))
        def ingest(value):
            self.trace.append(("ingest", get_ident()))
            return dict(disposition="inserted", measurement={"measurement_batch_id": 1})
        telemetry.ingest.side_effect = ingest
        self.ports = ControlPorts(gateway, commands, dosing, automation, telemetry)
        return self.ports

    def make(self, *, start=True):
        executor = ControlExecutor(self.factory)
        self.executors.append(executor)
        bridge = ControlBridge(executor, poll_interval_ms=5)
        self.bridges.append(bridge)
        if start:
            bridge.start()
            self.wait(lambda: bridge.state.executor.state == "ready" and not bridge._pending)
        bridge.telemetry_changed.connect(self.calls.append)
        return bridge, executor

    def wait(self, predicate):
        deadline = time.monotonic() + 3
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def gate(self):
        entered, release = Event(), Event()
        self.gates.append(release)
        def held(*args):
            entered.set()
            if not release.wait(5):
                raise AssertionError("Test operation not released")
            return dict(disposition="inserted", measurement={"measurement_batch_id": 9})
        return entered, release, held

    def produce(self, executor, value=None):
        receipts = []
        def run():
            try:
                receipts.append(executor.receive_telemetry(value or payload(event_uuid=str(uuid4()))))
            except BaseException as error:
                self.errors.append(error)
        thread = Thread(target=run)
        self.producers.append(thread)
        thread.start()
        thread.join(2)  # capacity available in these presentation tests
        self.assertFalse(thread.is_alive())
        self.assertEqual(self.errors, [])
        return receipts[0]

    def insert(self, bridge, executor):
        receipt = self.produce(executor)
        self.assertEqual(receipt.result(3).outcome, "inserted")
        bridge.poll()
        return receipt

    def intent(self, executor):
        return ControlIntent(kind="set_state", actuator_key="fan", epoch=executor.snapshot().epoch,
                             actor_id=7, target_state=1)

    def test_constructor_is_inert_and_telemetry_api_is_qt_only(self):
        bridge, executor = self.make(start=False)
        self.assertIsNone(self.ports)
        self.assertEqual(bridge.telemetry.state.admitted, 0)
        self.assertFalse(bridge._timer.isActive())
        failures = []
        def foreign():
            try:
                _ = bridge.telemetry
            except RuntimeError:
                failures.append(1)
        thread = Thread(target=foreign)
        thread.start()
        thread.join(1)
        self.assertEqual(failures, [1])
        self.assertEqual(executor.snapshot().state, "new")

    def test_insert_delivery_is_queued_frozen_and_runs_only_on_qt(self):
        bridge, executor = self.make()
        consumer = Consumer([])
        bridge.telemetry_changed.connect(consumer.receive)
        receipt = self.insert(bridge, executor)
        self.assertEqual(self.calls, [])
        self.wait(lambda: len(self.calls) == 1)
        delivery = self.calls[0]
        self.assertIs(delivery.state.latest_inserted, receipt.result())
        self.assertEqual(delivery.epoch, 0)
        with self.assertRaises(FrozenInstanceError):
            delivery.generation = 9
        with self.assertRaises(FrozenInstanceError):
            delivery.state.inserted = 9
        with self.assertRaises(FrozenInstanceError):
            delivery.state.latest_inserted.snapshot.readings = ()
        self.assertEqual(consumer.calls[0][0], self.main_thread)
        self.assertTrue(all(thread != self.main_thread for _, thread in self.trace))
        sip.delete(consumer)

    def test_slow_ingestion_has_no_insert_notification_before_persist_and_qt_lives(self):
        bridge, executor = self.make()
        entered, release, held = self.gate()
        self.ports.telemetry.ingest.side_effect = held
        receipt = self.produce(executor)
        self.assertTrue(entered.wait(1))
        pulses = []
        timer = QTimer()
        timer.timeout.connect(lambda: pulses.append(1))
        timer.start(2)
        self.wait(lambda: len(pulses) >= 3)
        self.assertTrue(bridge.telemetry.state.active)
        self.assertEqual(bridge.telemetry.state.inserted, 0)
        self.assertTrue(all(item.state.latest_inserted is None for item in self.calls))
        release.set()
        self.wait(lambda: bridge.telemetry.state.inserted == 1)
        self.assertTrue(receipt.done())
        timer.stop()

    def test_many_ingestions_coalesce_only_after_persist_and_one_wakeup(self):
        bridge, executor = self.make()
        for _ in range(100):
            receipt = self.insert(bridge, executor)
        self.assertEqual(self.ports.telemetry.ingest.call_count, 100)
        self.assertEqual(self.calls, [])
        self.assertTrue(bridge._wake_queued)
        self.assertEqual(bridge._ready_telemetry.state.inserted, 100)
        self.wait(lambda: len(self.calls) == 1)
        self.assertIs(self.calls[0].state.latest_inserted, receipt.result())
        for _ in range(100):
            bridge.poll()
        QTest.qWait(10)
        self.assertEqual(len(self.calls), 1)

    def test_duplicate_does_not_invent_insertion_and_keeps_prior_insert_identity(self):
        bridge, executor = self.make()
        inserted = self.insert(bridge, executor).result()
        self.wait(lambda: len(self.calls) == 1)
        self.ports.telemetry.ingest.side_effect = lambda value: dict(
            disposition="duplicate", measurement={"measurement_batch_id": 1})
        duplicate = self.produce(executor)
        self.assertEqual(duplicate.result(3).outcome, "duplicate")
        bridge.poll()
        self.wait(lambda: len(self.calls) == 2)
        state = self.calls[-1].state
        self.assertIs(state.latest_inserted, inserted)
        self.assertEqual((state.inserted, state.duplicates), (1, 1))
        self.assertIsNone(state.last_result.snapshot)

    def test_error_and_rejection_counts_survive_later_success_without_private_errors(self):
        bridge, executor = self.make()
        self.ports.telemetry.ingest.side_effect = RuntimeError("password=private SELECT")
        failed = self.produce(executor)
        self.assertEqual(failed.result(3).outcome, "unconfirmed")
        with self.assertRaises(TelemetryAdmissionError):
            executor.receive_telemetry({})  # Qt producer rejected without SQL
        self.ports.telemetry.ingest.side_effect = lambda value: dict(
            disposition="inserted", measurement={"measurement_batch_id": 2})
        self.insert(bridge, executor)
        self.wait(lambda: len(self.calls) == 1)
        state = self.calls[0].state
        self.assertEqual((state.unconfirmed, state.rejected, state.inserted), (1, 1, 1))
        self.assertEqual(state.last_rejection_code, "CALLER_THREAD")
        self.assertNotIn("private", repr(self.calls))
        self.assertEqual(self.ports.telemetry.ingest.call_count, 2)

    def test_logout_masks_historical_results_but_retains_absolute_counters(self):
        bridge, executor = self.make()
        old = self.insert(bridge, executor)
        bridge.leave().result(3)
        self.wait(lambda: not bridge._pending)
        self.assertTrue(self.calls)
        for item in self.calls:
            self.assertEqual(item.epoch, 1)
            self.assertIsNone(item.state.latest_inserted)
            self.assertIsNone(item.state.last_result)
            self.assertEqual(item.state.inserted, 1)
        self.assertIsNotNone(old.result().snapshot)  # ingestion was not cancelled
        self.calls.clear()
        new = self.insert(bridge, executor)
        self.wait(lambda: len(self.calls) == 1)
        self.assertIs(self.calls[0].state.latest_inserted, new.result())
        self.assertEqual(self.calls[0].epoch, 1)

    def test_constructor_on_existing_owner_masks_old_insert_without_reingesting(self):
        bridge, executor = self.make()
        self.insert(bridge, executor)
        other = ControlBridge(executor)
        self.bridges.append(other)
        calls = []
        other.telemetry_changed.connect(calls.append)
        other.poll()
        self.wait(lambda: len(calls) == 1)
        self.assertIsNone(calls[0].state.latest_inserted)
        self.assertEqual(calls[0].state.inserted, 1)
        self.assertEqual(self.ports.telemetry.ingest.call_count, 1)

    def test_external_epoch_change_between_poll_and_delivery_discards_queued_snapshot(self):
        bridge, executor = self.make()
        self.insert(bridge, executor)
        executor.leave().result(3)
        self.wait(lambda: any(item.epoch == 1 for item in self.calls))
        self.assertTrue(all(item.epoch == 1 and item.state.latest_inserted is None for item in self.calls))

    def test_reentrant_logout_from_state_discards_old_telemetry_before_signal(self):
        bridge, executor = self.make()
        self.insert(bridge, executor)
        once = []
        def logout(state):
            if not once:
                once.append(1)
                bridge.leave()
        bridge.state_changed.connect(logout)
        # Force a state change independently of worker timing.
        bridge._sent_state = None
        bridge.poll()
        self.wait(lambda: bool(self.calls))
        self.assertTrue(all(item.epoch == 1 and item.state.latest_inserted is None for item in self.calls))

    def test_reentrant_logout_from_telemetry_suppresses_old_control_result(self):
        bridge, executor = self.make()
        results = []
        bridge.result_ready.connect(results.append)
        receipt = bridge.submit(self.intent(executor))
        receipt.result(3)
        self.insert(bridge, executor)
        bridge.telemetry_changed.connect(lambda item: bridge.leave() if item.epoch == 0 else None)
        self.wait(lambda: any(item.result.operation == "safe_off" for item in results))
        self.assertNotIn(receipt.request_id, [item.result.request_id for item in results])

    def test_reentrant_poll_from_telemetry_does_not_reemit_unchanged_cache(self):
        bridge, executor = self.make()
        bridge.telemetry_changed.connect(lambda item: bridge.poll())
        self.insert(bridge, executor)
        self.wait(lambda: len(self.calls) == 1)
        QTest.qWait(15)
        self.assertEqual(len(self.calls), 1)

    def test_deleted_consumer_is_disconnected_without_retention(self):
        bridge, executor = self.make()
        consumer = Consumer([])
        calls, ref = consumer.calls, weakref.ref(consumer)
        bridge.telemetry_changed.connect(consumer.receive)
        self.insert(bridge, executor)
        sip.delete(consumer)
        del consumer
        gc.collect()
        self.assertIsNone(ref())
        self.wait(lambda: len(self.calls) == 1)
        self.assertEqual(calls, [])

    def test_deleted_bridge_does_not_deliver_or_stop_owner_and_can_be_collected(self):
        bridge, executor = self.make()
        self.insert(bridge, executor)
        sip.delete(bridge)
        QTest.qWait(10)
        self.assertEqual(self.calls, [])
        ref = weakref.ref(bridge)
        self.bridges.remove(bridge)
        del bridge
        gc.collect()
        self.assertIsNone(ref())
        self.assertEqual(executor.snapshot().state, "ready")
        self.ports.gateway.close.assert_not_called()

    def test_reentrant_delete_from_telemetry_stops_following_signals(self):
        bridge, executor = self.make()
        results = []
        bridge.result_ready.connect(results.append)
        receipt = bridge.submit(self.intent(executor))
        receipt.result(3)
        self.insert(bridge, executor)
        bridge.telemetry_changed.connect(lambda item: sip.delete(bridge))
        self.wait(lambda: sip.isdeleted(bridge))
        self.assertEqual(results, [])

    def test_final_drain_errors_are_delivered_before_shutdown_with_actual_join(self):
        bridge, executor = self.make()
        entered, release, held = self.gate()
        self.ports.telemetry.ingest.side_effect = held
        first = self.produce(executor)
        self.assertTrue(entered.wait(1))
        second = self.produce(executor)
        order = []
        bridge.telemetry_changed.connect(lambda item: order.append(("telemetry", item)))
        bridge.shutdown_ready.connect(lambda item: order.append(("shutdown", item)))
        bridge.leave(exit_process=True)
        # First already running succeeds; remaining admitted attempt fails.
        self.ports.telemetry.ingest.side_effect = RuntimeError("private-drain")
        release.set()
        self.wait(lambda: any(kind == "shutdown" for kind, _ in order))
        self.assertEqual(first.result().outcome, "inserted")
        self.assertEqual(second.result().outcome, "unconfirmed")
        self.assertTrue(executor.join())
        self.assertEqual(order[-1][0], "shutdown")
        final = [value.state for kind, value in order if kind == "telemetry"][-1]
        self.assertEqual((final.inserted, final.unconfirmed, final.queued, final.active), (1, 1, 0, False))
        self.assertFalse(final.accepting)
        self.assertNotIn("private-drain", repr(order))

    def test_exit_poll_reads_final_telemetry_after_join_not_before_it(self):
        bridge, executor = self.make()
        bridge._timer.stop()
        receipt = bridge.leave(exit_process=True)
        receipt.result(3)
        self.assertTrue(executor.join(3))
        trace = []
        original_join, original_snapshot = executor.join, executor.telemetry_snapshot
        with patch.object(executor, "join", side_effect=lambda: (trace.append("join"), original_join())[1]), \
                patch.object(executor, "telemetry_snapshot", side_effect=lambda: (trace.append("telemetry"), original_snapshot())[1]):
            bridge.poll()
        self.assertEqual(trace, ["join", "telemetry"])

    def test_no_notifications_or_timer_restart_after_shutdown_even_for_late_rejection(self):
        bridge, executor = self.make()
        shutdown = []
        bridge.shutdown_ready.connect(shutdown.append)
        bridge.leave(exit_process=True)
        self.wait(lambda: len(shutdown) == 1)
        count = len(self.calls)
        with self.assertRaises(TelemetryAdmissionError):
            executor.receive_telemetry({})
        bridge.tick()
        bridge.refresh_status()
        bridge.start()
        bridge.poll()
        bridge._wake.emit()
        QTest.qWait(15)
        self.assertEqual(len(self.calls), count)
        self.assertEqual(len(shutdown), 1)
        self.assertFalse(bridge._timer.isActive())

    def test_poll_and_delivery_never_call_ingestion_or_gateway_on_qt(self):
        bridge, executor = self.make()
        with patch.object(executor, "telemetry_snapshot", wraps=executor.telemetry_snapshot) as cache:
            for _ in range(100):
                bridge.poll()
            self.assertEqual(cache.call_count, 100)
        self.ports.telemetry.ingest.assert_not_called()
        self.ports.gateway.subscribe_telemetry.assert_called_once()

    def test_unconfirmed_only_delivery_is_bounded_safe_and_not_an_insert(self):
        bridge, executor = self.make()
        self.ports.telemetry.ingest.side_effect = RuntimeError("private-error")
        failed = self.produce(executor)
        failed.result(3)
        bridge.poll()
        self.wait(lambda: len(self.calls) == 1)
        state = self.calls[0].state
        self.assertEqual(state.unconfirmed, 1)
        self.assertEqual(state.last_result.code, "INGEST_UNCONFIRMED")
        self.assertIsNone(state.latest_inserted)
        self.assertIsNone(state.last_result.snapshot)
        self.assertNotIn("private-error", repr(state))

    def test_started_ingestion_survives_logout_and_delivers_completion_in_new_generation(self):
        bridge, executor = self.make()
        entered, release, held = self.gate()
        self.ports.telemetry.ingest.side_effect = held
        receipt = self.produce(executor)
        self.assertTrue(entered.wait(1))
        bridge.leave()
        release.set()
        self.wait(lambda: any(item.state.latest_inserted is not None for item in self.calls))
        item = [item for item in self.calls if item.state.latest_inserted is not None][-1]
        self.assertEqual((item.epoch, item.generation), (1, 1))
        self.assertIs(item.state.latest_inserted, receipt.result())
        self.assertEqual(self.ports.telemetry.ingest.call_count, 1)

    def test_inline_startup_measurement_is_presented_only_after_owner_ingests(self):
        bridge, executor = self.make(start=False)
        factory = executor._factory
        def prepare():
            ports = factory()
            ports.gateway.start.side_effect = lambda: executor.receive_telemetry(payload())
            return ports
        executor._factory = prepare
        bridge.start()
        self.wait(lambda: any(item.state.inserted == 1 for item in self.calls))
        self.assertIsNotNone(self.calls[-1].state.latest_inserted)
        self.assertNotEqual(self.trace[0][1], self.main_thread)

    def test_external_invalidation_from_state_slot_suppresses_old_telemetry(self):
        bridge, executor = self.make()
        self.insert(bridge, executor)
        once = []
        def leave(state):
            if not once:
                once.append(1)
                executor.leave()
        bridge.state_changed.connect(leave)
        bridge._sent_state = None
        bridge.poll()
        self.wait(lambda: bool(self.calls))
        self.assertTrue(all(item.epoch == 1 and item.state.latest_inserted is None for item in self.calls))

    def test_later_slots_in_same_emission_must_validate_context_themselves(self):
        bridge, executor = self.make()
        bridge.telemetry_changed.connect(lambda item: bridge.leave() if item.epoch == 0 else None)
        accepted = []
        def guarded(item):
            if item.epoch == executor.snapshot().epoch and item.generation == bridge.state.generation:
                accepted.append(item)
        bridge.telemetry_changed.connect(guarded)
        self.insert(bridge, executor)
        self.wait(lambda: bool(accepted))
        self.assertTrue(all(item.epoch == 1 and item.state.latest_inserted is None for item in accepted))

    def test_optional_telemetry_port_is_not_required_by_bridge(self):
        bridge, executor = self.make(start=False)
        factory = executor._factory
        def without_telemetry():
            ports = factory()
            return ControlPorts(ports.gateway, ports.commands, ports.dosing, ports.automation)
        executor._factory = without_telemetry
        bridge.start()
        self.wait(lambda: bool(self.calls))
        self.assertFalse(self.calls[-1].state.accepting)
        self.assertEqual(self.calls[-1].state.admitted, 0)
        self.ports.gateway.subscribe_telemetry.assert_not_called()


if __name__ == "__main__":
    unittest.main()
