"""Affine inbox under DEC-083; only synthetic producers/repositories/gateway."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import FrozenInstanceError
from decimal import Decimal
import gc
from threading import Event, Thread, get_ident
import time
import unittest
from unittest.mock import Mock
from uuid import uuid4
import weakref

from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from services.control_executor import ControlExecutor, ControlIntent, ControlPorts, SAFE_OFF_KEYS
from services.control_telemetry import TelemetryAdmissionError
from services.edge_command_gateway import SimulatedEdgeCommandGateway
from services.edge_telemetry_ingestion_service import EdgeTelemetryIngestionService
from tests.test_edge_telemetry_ingestion_service import payload
from views.control_bridge import ControlBridge


PRIVATE = "synthetic-private@example.invalid SELECT private_field"


class ControlTelemetryTests(unittest.TestCase):
    def setUp(self):
        self.executors, self.producers, self.releases, self.errors = [], [], [], []
        self.trace, self.saved, self.results = [], [], []
        self.receipts = []
        self.gateway = self.ports = None
        self.ingest_hook = self.command_hook = self.start_hook = self.unsubscribe_hook = None

    def tearDown(self):
        for release in self.releases:
            release.set()
        for executor in self.executors:
            executor.leave(exit_process=True)
            self.assertTrue(executor.join(5))
        for producer in self.producers:
            producer.join(3)
            self.assertFalse(producer.is_alive())
        self.assertEqual(self.errors, [])

    def event(self, name):
        self.trace.append((name, get_ident()))

    def gate(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        def wait():
            entered.set()
            if not release.wait(5):
                raise AssertionError("Test operation was not released")
        return entered, release, wait

    def factory(self):
        test = self
        class Gateway(SimulatedEdgeCommandGateway):
            def subscribe_telemetry(self, callback):
                test.event("subscribe")
                test.callback = callback  # deliberately retain late callback for lifecycle tests
                unsubscribe = super().subscribe_telemetry(callback)
                def remove():
                    test.event("unsubscribe")
                    unsubscribe()
                    if test.unsubscribe_hook:
                        test.unsubscribe_hook()
                return remove
            def start(self):
                test.event("start")
                super().start()
                if test.start_hook:
                    test.start_hook()
            def close(self):
                test.event("close")
                super().close()
        self.gateway = Gateway()
        commands, automation = Mock(), Mock()
        def command(key, target, gateway, **kwargs):
            self.event("off:" + key if target == 0 else "manual")
            if target == 1 and self.command_hook:
                self.command_hook()
            return dict(accepted=True, command_uuid=str(uuid4()))
        commands.request_set_state.side_effect = command
        automation.recover_abandoned.side_effect = lambda: self.event("recovery")
        automation.tick.side_effect = lambda: self.event("tick")
        repository = Mock()
        def lookup(event_uuid):
            self.event("read")
            return None
        def save(**values):
            self.event("write")
            if self.ingest_hook:
                self.ingest_hook(values)
            self.saved.append(values)
            return dict(measurement_batch_id=len(self.saved), event_uuid=values["event_uuid"],
                        private_field=PRIVATE)
        repository.get_snapshot_by_event_uuid.side_effect = lookup
        repository.save_snapshot.side_effect = save
        self.ports = ControlPorts(self.gateway, commands, Mock(), automation,
                                  EdgeTelemetryIngestionService(repository))
        return self.ports

    def make(self, capacity=2, *, start=True, factory=None):
        executor = ControlExecutor(factory or self.factory, telemetry_capacity=capacity)
        self.executors.append(executor)
        if start:
            self.assertEqual(executor.start().result(5).outcome, "completed")
        return executor

    def produce(self, executor, value=None, *, callback=None):
        value = payload(event_uuid=str(uuid4())) if value is None else value
        def run():
            try:
                receipt = (callback or executor.receive_telemetry)(value)
                if receipt is not None:
                    self.receipts.append(receipt)
            except TelemetryAdmissionError as error:
                self.results.append(error.code)
            except BaseException as error:
                self.errors.append(error)
        producer = Thread(target=run)
        self.producers.append(producer)
        producer.start()
        return producer

    def finish(self, producer):
        producer.join(3)
        self.assertFalse(producer.is_alive())
        self.assertEqual(self.errors, [])

    def wait_state(self, executor, predicate):
        with executor._condition:
            self.assertTrue(executor._condition.wait_for(lambda: predicate(executor.telemetry_snapshot()), 3))

    def stop(self, executor):
        result = executor.leave(exit_process=True).result(5)
        self.assertTrue(executor.join(5))
        return result

    def manual(self, executor):
        return executor.submit(ControlIntent("set_state", "fan", executor.snapshot().epoch,
                                             actor_id=7, target_state=1))

    def test_constructor_is_inert_capacity_strict_and_no_implicit_ports(self):
        factory = Mock()
        for capacity in (0, -1, True, 1.5, "2", None):
            with self.subTest(capacity=capacity), self.assertRaises(ValueError):
                ControlExecutor(factory, telemetry_capacity=capacity)
        executor = self.make(start=False, factory=factory)
        self.assertFalse(executor.telemetry_snapshot().accepting)
        self.assertEqual(executor.telemetry_snapshot().capacity, 2)
        self.stop(executor)
        factory.assert_not_called()

    def test_subscribe_start_ingest_unsubscribe_close_are_affine_and_result_is_public_frozen(self):
        executor = self.make()
        self.finish(self.produce(executor, callback=self.callback))
        result = self.receipts[-1].result(3)
        self.assertEqual(result.outcome, "inserted")
        self.assertEqual(result.measurement_batch_id, 1)
        self.assertEqual(result.snapshot.readings[0], 0)
        self.assertNotIn(PRIVATE, repr(result))
        with self.assertRaises(FrozenInstanceError):
            result.code = "private"
        self.stop(executor)
        names = [name for name, _ in self.trace]
        self.assertLess(names.index("subscribe"), names.index("start"))
        self.assertLess(names.index("unsubscribe"), names.index("close"))
        self.assertEqual(len({thread for _, thread in self.trace}), 1)
        self.assertNotEqual(self.trace[0][1], get_ident())

    def test_creator_thread_is_rejected_without_wait_or_sql_even_with_free_capacity(self):
        executor = self.make()
        with self.assertRaises(TelemetryAdmissionError) as caught:
            executor.receive_telemetry(payload())
        self.assertEqual(caught.exception.code, "CALLER_THREAD")
        self.assertEqual(self.saved, [])
        self.assertEqual(executor.telemetry_snapshot().rejected, 1)

    def test_input_mutation_after_admission_does_not_change_raw_snapshot_or_zero_missing_utc(self):
        executor = self.make()
        entered, release, wait = self.gate()
        self.command_hook = wait
        command = self.manual(executor)
        self.assertTrue(entered.wait(2))
        value = payload(captured_at="2026-10-17T01:30:00-06:00", readings={"ph": 0, "orp": Decimal("321.1234")})
        self.finish(self.produce(executor, value))
        value["readings"]["ph"] = 99
        value["source_record_key"] = "mutated"
        receipt = self.receipts[-1]
        with self.assertRaises(TimeoutError):
            receipt.result()
        release.set()
        command.result(3)
        result = receipt.result(3)
        self.assertEqual(result.snapshot.captured_at.isoformat(), "2026-10-17T07:30:00+00:00")
        self.assertEqual(self.saved[0]["ph"], 0)
        self.assertIsNone(self.saved[0]["water_level"])
        self.assertEqual(self.saved[0]["orp"], Decimal("321.1234"))
        self.assertEqual(result.snapshot.source_record_key, "boot-a:batch-7")

    def test_full_inbox_backpressures_producer_until_slot_frees_without_dropping_admitted(self):
        executor = self.make(1)
        entered, release, wait = self.gate()
        self.ingest_hook = lambda values: wait()
        self.finish(self.produce(executor))
        self.assertTrue(entered.wait(2))
        second = self.produce(executor)
        self.wait_state(executor, lambda state: state.waiting == 1)
        state = executor.telemetry_snapshot()
        self.assertEqual((state.admitted, state.queued, state.active), (1, 0, True))
        self.assertTrue(second.is_alive())
        release.set()
        self.finish(second)
        self.wait_state(executor, lambda state: state.inserted == 2)
        self.assertEqual(executor.telemetry_snapshot().rejected, 0)

    def test_exit_rejects_waiter_prioritizes_six_off_then_drains_every_admitted_before_close(self):
        executor = self.make(2)
        entered, release, wait = self.gate()
        self.command_hook = wait
        command = self.manual(executor)
        self.assertTrue(entered.wait(2))
        for _ in range(2):
            self.finish(self.produce(executor))
        waiter = self.produce(executor)
        self.wait_state(executor, lambda state: state.waiting == 1)
        off = executor.leave(exit_process=True)
        self.finish(waiter)
        self.assertEqual(self.results, ["NOT_ACCEPTING"])
        self.assertFalse(off.done())
        self.assertEqual(self.saved, [])
        release.set()
        self.assertTrue(command.result(3).accepted)
        self.assertTrue(off.result(3).accepted)
        self.assertTrue(executor.join(3))
        self.assertEqual(len(self.saved), 2)
        names = [name for name, _ in self.trace]
        self.assertEqual([name for name in names if name.startswith("off:")], ["off:" + key for key in SAFE_OFF_KEYS])
        self.assertLess(names.index("off:water_pump"), names.index("write"))
        self.assertLess(max(i for i, name in enumerate(names) if name == "write"), names.index("close"))
        self.assertTrue(all(receipt.result().outcome == "inserted" for receipt in self.receipts))

    def test_started_ingestion_finishes_before_off_and_exit_receipt_waits_for_drain(self):
        executor = self.make()
        entered, release, wait = self.gate()
        self.ingest_hook = lambda values: wait()
        self.finish(self.produce(executor))
        self.assertTrue(entered.wait(2))
        self.assertEqual(executor.snapshot().active, "telemetry")
        self.assertEqual(self.manual(executor).result().code, "BUSY")
        off = executor.leave(exit_process=True)
        self.assertFalse(off.done())
        self.assertFalse(executor.join())
        self.assertFalse(any(name.startswith("off:") for name, _ in self.trace))
        release.set()
        self.assertEqual(self.receipts[0].result(3).outcome, "inserted")
        off.result(3)
        self.assertTrue(executor.join(3))

    def test_logout_preserves_queued_telemetry_and_reopens_control_after_one_barrier(self):
        executor = self.make()
        entered, release, wait = self.gate()
        self.command_hook = wait
        command = self.manual(executor)
        self.assertTrue(entered.wait(2))
        self.finish(self.produce(executor))
        off = executor.leave()
        self.assertTrue(executor.telemetry_snapshot().accepting)
        self.finish(self.produce(executor))
        release.set()
        command.result(3)
        off.result(3)
        self.wait_state(executor, lambda state: state.inserted == 2)
        self.assertEqual(executor.snapshot().state, "ready")
        self.assertEqual(executor.tick().result(3).outcome, "completed")

    def test_repeated_logout_to_exit_coalesces_off_without_repeating_ingestion(self):
        executor = self.make()
        entered, release, wait = self.gate()
        self.ingest_hook = lambda values: wait()
        self.finish(self.produce(executor))
        self.assertTrue(entered.wait(2))
        off = executor.leave()
        self.assertIs(off, executor.leave(exit_process=True))
        self.assertIs(off, executor.leave(exit_process=True))
        release.set()
        off.result(3)
        self.assertTrue(executor.join(3))
        self.assertEqual(len(self.saved), 1)
        self.assertEqual(sum(name.startswith("off:") for name, _ in self.trace), 6)

    def test_captured_callback_after_unsubscribe_close_rejects_without_sql_or_private_resources(self):
        executor = self.make()
        callback = self.callback
        service = weakref.ref(self.ports.telemetry)
        self.stop(executor)
        self.ports = None
        gc.collect()
        self.assertIsNone(service())
        before = list(self.trace)
        self.finish(self.produce(executor, callback=callback))
        self.assertEqual(self.results, ["NOT_ACCEPTING"])
        self.assertEqual(self.trace, before)

    def test_unsubscribe_can_join_waiting_producer_because_admission_cut_wakes_it_first(self):
        executor = self.make(1)
        entered, release, wait = self.gate()
        self.command_hook = wait
        command = self.manual(executor)
        self.assertTrue(entered.wait(2))
        self.finish(self.produce(executor))
        waiter = self.produce(executor)
        self.wait_state(executor, lambda state: state.waiting == 1)
        def unsubscribe():
            waiter.join(2)
            if waiter.is_alive():
                raise AssertionError("Unsubscribe deadlocked with producer")
        self.unsubscribe_hook = unsubscribe
        off = executor.leave(exit_process=True)
        release.set()
        command.result(3)
        self.assertEqual(off.result(3).code, "")
        self.assertTrue(executor.join(3))
        self.assertEqual(self.results, ["NOT_ACCEPTING"])
        self.assertEqual(len(self.saved), 1)

    def test_owner_inline_callback_with_full_queue_uses_reserved_slot_without_deadlock(self):
        executor = self.make(1)
        entered, release, wait = self.gate()
        def publish():
            wait()
            self.gateway.publish_telemetry(payload(event_uuid=str(uuid4())))
        self.command_hook = publish
        command = self.manual(executor)
        self.assertTrue(entered.wait(2))
        self.finish(self.produce(executor))  # inbox full; owner is inside manual call
        release.set()
        self.assertTrue(command.result(3).accepted)
        self.wait_state(executor, lambda state: state.inserted == 2)
        self.assertEqual(executor.telemetry_snapshot().admitted, 2)

    def test_nested_ingestion_is_rejected_explicitly_and_does_not_recurse_or_retry(self):
        executor = self.make()
        def nested(values):
            try:
                self.callback(payload(event_uuid=str(uuid4())))
            except TelemetryAdmissionError as error:
                self.results.append(error.code)
        self.ingest_hook = nested
        self.finish(self.produce(executor))
        self.assertEqual(self.receipts[0].result(3).outcome, "inserted")
        self.assertEqual(self.results, ["REENTRANT_INGEST"])
        self.assertEqual(len(self.saved), 1)

    def test_failed_ingestion_is_public_unconfirmed_and_remaining_admitted_work_continues(self):
        executor = self.make()
        def fail(values):
            self.ingest_hook = None
            raise RuntimeError(PRIVATE)
        self.ingest_hook = fail
        with self.assertLogs("hydrobox.services.control_telemetry", level="ERROR") as logs:
            self.finish(self.produce(executor))
            result = self.receipts[0].result(3)
        self.assertEqual((result.outcome, result.code), ("unconfirmed", "INGEST_UNCONFIRMED"))
        self.assertIsNone(result.snapshot)
        self.assertNotIn(PRIVATE, repr(result) + repr(logs.output))
        self.assertTrue(all(not record.exc_info for record in logs.records))
        self.finish(self.produce(executor))
        self.assertEqual(self.receipts[-1].result(3).outcome, "inserted")
        state = executor.telemetry_snapshot()
        self.assertEqual((state.unconfirmed, state.inserted, state.admitted), (1, 1, 2))
        self.assertEqual(len(self.saved), 1)

    def test_invalid_input_is_rejected_before_admission_and_never_copies_extra_private_fields(self):
        executor = self.make()
        class MutableNumber:
            def __float__(self):
                return 1.0
        for changes in (dict(captured_at="2026-10-17"), dict(readings={"ph": False}),
                        dict(readings={"ph": float("nan")}), dict(readings={"ph": MutableNumber()}),
                        dict(event_uuid="invalid"), dict(readings={"unknown": 2})):
            self.finish(self.produce(executor, payload(**changes)))
        self.assertEqual(self.results, ["INVALID_PAYLOAD"] * 6)
        self.assertEqual(executor.telemetry_snapshot().admitted, 0)
        self.assertEqual(self.saved, [])
        self.finish(self.produce(executor, payload(private_field=PRIVATE)))
        self.assertNotIn(PRIVATE, repr(self.receipts[0].result(3)))

    def test_receipt_snapshot_cache_are_immutable_and_do_not_call_ports(self):
        executor = self.make()
        self.finish(self.produce(executor))
        result = self.receipts[0].result(3)
        before = list(self.trace)
        for _ in range(20):
            state = executor.telemetry_snapshot()
            self.assertEqual(state.latest_inserted, result)
            with self.assertRaises(FrozenInstanceError):
                state.accepting = False
            with self.assertRaises(FrozenInstanceError):
                result.snapshot.readings = ()
        self.assertEqual(self.trace, before)

    def test_start_failure_drains_already_admitted_snapshots_before_close(self):
        def fail_start():
            self.finish(self.produce(executor))
            raise RuntimeError(PRIVATE)
        self.start_hook = fail_start
        executor = self.make(start=False)
        self.assertEqual(executor.start().result(3).code, "START_FAILED")
        self.assertTrue(executor.join(3))
        self.assertEqual(self.receipts[0].result().outcome, "inserted")
        self.assertEqual(executor.snapshot().state, "failed")
        self.assertFalse(executor.telemetry_snapshot().accepting)
        self.assertEqual(self.trace[-1][0], "close")

    def test_unsubscribe_failure_preserves_drain_and_close_without_retry(self):
        executor = self.make()
        def fail():
            raise RuntimeError(PRIVATE)
        self.unsubscribe_hook = fail
        result = self.stop(executor)
        self.assertEqual(result.code, "UNSUBSCRIBE_UNCONFIRMED")
        self.assertEqual(result.outcome, "unconfirmed")
        self.assertTrue(result.accepted)
        self.assertEqual(sum(name == "unsubscribe" for name, _ in self.trace), 1)
        self.assertEqual(self.trace[-1][0], "close")

    def test_concurrent_producers_serialize_every_admitted_snapshot_without_coalescing(self):
        executor = self.make(2)
        entered, release, wait = self.gate()
        self.command_hook = wait
        command = self.manual(executor)
        self.assertTrue(entered.wait(2))
        values = [payload(event_uuid=str(uuid4()), source_record_key="concurrent:" + str(i)) for i in range(8)]
        producers = [self.produce(executor, value) for value in values]
        self.wait_state(executor, lambda state: state.waiting == 6 and state.queued == 2)
        release.set()
        command.result(3)
        for producer in producers:
            self.finish(producer)
        self.wait_state(executor, lambda state: state.inserted == 8)
        self.assertEqual({value["event_uuid"] for value in self.saved}, {value["event_uuid"] for value in values})
        self.assertEqual(executor.telemetry_snapshot().admitted, 8)
        self.assertEqual(len({thread for name, thread in self.trace if name in {"read", "write"}}), 1)

    def test_duplicate_does_not_create_measurement_or_replace_latest_inserted_notification(self):
        executor = self.make()
        value = payload()
        self.finish(self.produce(executor, value))
        inserted = self.receipts[-1].result(3)
        existing = dict(self.saved[0], measurement_batch_id=1)
        existing["captured_at"] = existing["captured_at"].replace(tzinfo=None)
        self.ports.telemetry.measurement_repository.get_snapshot_by_event_uuid.side_effect = lambda event_uuid: existing
        self.finish(self.produce(executor, value))
        duplicate = self.receipts[-1].result(3)
        self.assertEqual(duplicate.outcome, "duplicate")
        self.assertIsNone(duplicate.snapshot)
        state = executor.telemetry_snapshot()
        self.assertEqual((state.admitted, state.inserted, state.duplicates), (2, 1, 1))
        self.assertIs(state.latest_inserted, inserted)
        self.assertEqual(len(self.saved), 1)

    def test_drain_continues_after_failure_without_claiming_all_measurements_saved(self):
        executor = self.make()
        entered, release, wait = self.gate()
        self.command_hook = wait
        command = self.manual(executor)
        self.assertTrue(entered.wait(2))
        for _ in range(2):
            self.finish(self.produce(executor))
        def fail_once(values):
            self.ingest_hook = None
            raise RuntimeError(PRIVATE)
        self.ingest_hook = fail_once
        off = executor.leave(exit_process=True)
        release.set()
        command.result(3)
        self.assertTrue(off.result(3).accepted)  # only OFF acceptance, not ingestion/physical ACK
        self.assertTrue(executor.join(3))
        self.assertEqual([receipt.result().outcome for receipt in self.receipts], ["unconfirmed", "inserted"])
        self.assertEqual((executor.telemetry_snapshot().unconfirmed, len(self.saved)), (1, 1))

    def test_malformed_service_result_remains_unconfirmed_without_private_correlation(self):
        executor = self.make()
        repository = self.ports.telemetry.measurement_repository
        repository.save_snapshot.side_effect = lambda **values: dict(measurement_batch_id=PRIVATE)
        self.finish(self.produce(executor))
        result = self.receipts[-1].result(3)
        self.assertEqual(result.outcome, "unconfirmed")
        self.assertIsNone(result.measurement_batch_id)
        self.assertIsNone(result.snapshot)
        self.assertNotIn(PRIVATE, repr(executor.telemetry_snapshot()))

    def test_invalid_subscription_fails_start_and_detaches_ingestion_without_starting_gateway(self):
        def factory():
            ports = self.factory()
            ports.gateway.subscribe_telemetry = lambda callback: None
            return ports
        executor = self.make(start=False, factory=factory)
        self.assertEqual(executor.start().result(3).code, "START_FAILED")
        self.assertTrue(executor.join(3))
        self.assertEqual([name for name, _ in self.trace], ["close"])
        self.assertFalse(executor.telemetry_snapshot().accepting)

    def test_exit_during_factory_construction_never_reopens_telemetry_admission(self):
        entered, release, wait = self.gate()
        def factory():
            wait()
            return self.factory()
        executor = self.make(start=False, factory=factory)
        executor.start()
        self.assertTrue(entered.wait(2))
        off = executor.leave(exit_process=True)
        release.set()
        off.result(3)
        self.assertTrue(executor.join(3))
        self.assertFalse(executor.telemetry_snapshot().accepting)
        self.assertEqual(executor.telemetry_snapshot().admitted, 0)


class TelemetryQtLivenessTests(unittest.TestCase):
    def test_held_ingestion_and_shutdown_keep_qt_alive_until_real_owner_join(self):
        app = QApplication.instance() or QApplication([])
        entered, release = Event(), Event()
        def ingest(value):
            entered.set()
            if not release.wait(5):
                raise AssertionError("Qt-held ingestion was not released")
            return dict(disposition="inserted", measurement=dict(measurement_batch_id=1))
        gateway = SimulatedEdgeCommandGateway()
        commands, automation, telemetry = Mock(), Mock(), Mock()
        commands.request_set_state.return_value = dict(accepted=True, command_uuid=str(uuid4()))
        telemetry.ingest.side_effect = ingest
        executor = ControlExecutor(lambda: ControlPorts(gateway, commands, Mock(), automation, telemetry))
        bridge = ControlBridge(executor)
        ticks, shutdown = [], []
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(get_ident()))
        producer = Thread(target=lambda: executor.receive_telemetry(payload()))
        try:
            bridge.start().result(3)
            producer.start()
            self.assertTrue(entered.wait(2))
            bridge.leave(exit_process=True)
            bridge.shutdown_ready.connect(shutdown.append)
            timer.start(5)
            deadline = time.monotonic() + 3
            while not ticks and time.monotonic() < deadline:
                QTest.qWait(5)
            self.assertTrue(ticks)
            self.assertFalse(release.is_set())
            self.assertFalse(executor.join())
            self.assertEqual(shutdown, [])
            release.set()
            deadline = time.monotonic() + 3
            while not shutdown and time.monotonic() < deadline:
                QTest.qWait(5)
            self.assertEqual(len(shutdown), 1)
            self.assertTrue(executor.join())
            self.assertEqual(set(ticks), {get_ident()})
        finally:
            timer.stop()
            release.set()
            producer.join(3)
            executor.leave(exit_process=True)
            self.assertTrue(executor.join(3))
            bridge.deleteLater()
            app.processEvents()


if __name__ == "__main__":
    unittest.main()
