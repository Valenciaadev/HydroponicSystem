"""Characterize existing ingress, NOT a new telemetry queue or transport.

Held callbacks use Events, not sleeps: unsubscribe/close are not callback
barriers. These observations inform the policy gate before owner integration.
"""
from threading import Event, Thread, get_ident
import unittest

from services.edge_command_gateway import SimulatedEdgeCommandGateway
from services.edge_telemetry_ingestion_service import EdgeTelemetryIngestionService
from tests.test_edge_telemetry_ingestion_service import payload


class ControlTelemetryContractTests(unittest.TestCase):
    def setUp(self):
        self.gateway = SimulatedEdgeCommandGateway()
        self.gateway.start()
        self.threads, self.releases, self.failures = [], [], []

    def tearDown(self):
        for release in self.releases:
            release.set()
        for thread in self.threads:
            thread.join(3)
            self.assertFalse(thread.is_alive(), "Publisher did not finish")
        self.gateway.close()
        self.assertEqual(self.failures, [])

    def publisher(self, operation):
        def run():
            try:
                operation()
            except BaseException as error:
                self.failures.append(error)
        thread = Thread(target=run)
        self.threads.append(thread)
        thread.start()
        return thread

    def hold(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        def callback(value):
            entered.set()
            if not release.wait(3):
                raise AssertionError("Held subscriber was not released")
        return entered, release, callback

    def finish(self, thread):
        thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(self.failures, [])

    def test_ingestion_repository_calls_run_on_publisher_not_subscribing_thread(self):
        trace, publisher_ids = [], []
        class Repository:
            def get_snapshot_by_event_uuid(self, event_uuid):
                trace.append(("read", get_ident()))
                return None
            def save_snapshot(self, **values):
                trace.append(("write", get_ident()))
                return {"measurement_batch_id": 41, "event_uuid": values["event_uuid"]}
        service = EdgeTelemetryIngestionService(Repository())
        self.gateway.subscribe_telemetry(service.ingest)
        def publish():
            publisher_ids.append(get_ident())
            self.gateway.publish_telemetry(payload())
        thread = self.publisher(publish)
        self.finish(thread)
        self.assertEqual(trace, [("read", publisher_ids[0]), ("write", publisher_ids[0])])
        self.assertNotEqual(publisher_ids[0], get_ident())

    def test_held_callback_blocks_that_publisher_before_its_next_snapshot(self):
        entered, release, callback = self.hold()
        received, returned = [], Event()
        self.gateway.subscribe_telemetry(callback)
        self.gateway.subscribe_telemetry(received.append)
        def publish():
            self.gateway.publish_telemetry({"sequence": 1})
            returned.set()
            self.gateway.publish_telemetry({"sequence": 2})
        thread = self.publisher(publish)
        self.assertTrue(entered.wait(2))
        self.assertFalse(returned.is_set())
        self.assertEqual(received, [])
        release.set()
        self.finish(thread)
        self.assertTrue(returned.is_set())
        self.assertEqual(received, [{"sequence": 1}, {"sequence": 2}])

    def test_distinct_publishers_can_enter_same_callback_concurrently(self):
        entered = [Event(), Event()]
        release = Event()
        self.releases.append(release)
        def callback(value):
            entered[value["sequence"]].set()
            if not release.wait(3):
                raise AssertionError("Concurrent publishers were not released")
        self.gateway.subscribe_telemetry(callback)
        first = self.publisher(lambda: self.gateway.publish_telemetry({"sequence": 0}))
        self.assertTrue(entered[0].wait(2))
        second = self.publisher(lambda: self.gateway.publish_telemetry({"sequence": 1}))
        self.assertTrue(entered[1].wait(2))
        release.set()
        self.finish(first)
        self.finish(second)

    def test_unsubscribe_does_not_retract_callback_already_captured_by_publish(self):
        entered, release, callback = self.hold()
        received = []
        self.gateway.subscribe_telemetry(callback)
        unsubscribe = self.gateway.subscribe_telemetry(received.append)
        thread = self.publisher(lambda: self.gateway.publish_telemetry({"sequence": 1}))
        self.assertTrue(entered.wait(2))
        unsubscribe()
        unsubscribe()  # idempotent removal, not cancellation of a captured call
        self.assertEqual(received, [])
        release.set()
        self.finish(thread)
        self.assertEqual(received, [{"sequence": 1}])
        self.gateway.publish_telemetry({"sequence": 2})
        self.assertEqual(received, [{"sequence": 1}])

    def test_close_returns_while_callback_is_active_and_does_not_drain_it(self):
        entered, release, callback = self.hold()
        returned = Event()
        self.gateway.subscribe_telemetry(callback)
        def publish():
            self.gateway.publish_telemetry({"sequence": 1})
            returned.set()
        thread = self.publisher(publish)
        self.assertTrue(entered.wait(2))
        self.gateway.close()
        self.assertFalse(self.gateway.is_available())
        self.assertFalse(returned.is_set())
        with self.assertRaises(RuntimeError):
            self.gateway.publish_telemetry({"sequence": 2})
        release.set()
        self.finish(thread)
        self.assertTrue(returned.is_set())

    def test_callback_failure_propagates_after_partial_fanout_without_retry(self):
        received, later, attempts = [], [], []
        original = ValueError("synthetic ingestion failure")
        self.gateway.subscribe_telemetry(received.append)
        def fail(value):
            attempts.append(value)
            raise original
        self.gateway.subscribe_telemetry(fail)
        self.gateway.subscribe_telemetry(later.append)
        with self.assertRaises(ValueError) as caught:
            self.gateway.publish_telemetry({"sequence": 1})
        self.assertIs(caught.exception, original)
        self.assertEqual(received, [{"sequence": 1}])
        self.assertEqual(attempts, received)
        self.assertEqual(later, [])

    def test_false_return_is_not_ingress_rejection_or_backpressure_feedback(self):
        received = []
        self.gateway.subscribe_telemetry(lambda value: False)
        self.gateway.subscribe_telemetry(received.append)
        self.assertIsNone(self.gateway.publish_telemetry({"sequence": 1}))
        self.assertEqual(received, [{"sequence": 1}])

    def test_callback_may_be_reentrant_on_gateway_callers_thread(self):
        received = []
        def callback(value):
            received.append(("enter", value["sequence"], get_ident()))
            if value["sequence"] == 1:
                self.gateway.publish_telemetry({"sequence": 2})
            received.append(("leave", value["sequence"], get_ident()))
        self.gateway.subscribe_telemetry(callback)
        self.gateway.publish_telemetry({"sequence": 1})
        self.assertEqual(received, [(kind, sequence, get_ident()) for kind, sequence in
                                    (("enter", 1), ("enter", 2), ("leave", 2), ("leave", 1))])


if __name__ == "__main__":
    unittest.main()
