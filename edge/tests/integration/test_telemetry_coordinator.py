from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.simulation.clock import FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.telemetry_coordinator import TelemetryCoordinator
from hydrobox_edge.domain.errors import ProtocolViolation


BOOT_ID = "0123456789abcdef"
EDGE_SESSION = "11111111-1111-4111-8111-111111111111"
SENSORS = (
    ("ph", "pH"),
    ("orp", "mV"),
    ("water_temperature", "degC"),
    ("water_level", "cm"),
    ("air_temperature", "degC"),
    ("air_humidity", "percent"),
)


def sample(batch_seq: int, index: int, **overrides):
    sensor_key, unit = SENSORS[index]
    payload = {
        "boot_id": BOOT_ID,
        "edge_session": EDGE_SESSION,
        "batch_seq": batch_seq,
        "batch_size": 6,
        "index": index,
        "sensor_key": sensor_key,
        "unit": unit,
        "status": "ok",
        "uptime_ms": 100 + index,
        "value": float(index),
    }
    payload.update(overrides)
    return payload


class TelemetryCoordinatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)
        self.store.open()
        self.clock = FakeClock()
        self.coordinator = TelemetryCoordinator(store=self.store, clock=self.clock)

    def tearDown(self) -> None:
        self.store.close()
        self.directory.cleanup()

    def test_complete_batch_is_durable_and_replay_does_not_refresh(self) -> None:
        for index in range(6):
            result = self.coordinator.handle(sample(7, index))
        self.assertEqual(result.batch_status, "complete")
        outbox = list(self.store.pending_outbox(20))
        self.assertEqual([item["topic"] for item in outbox].count("telemetry"), 6)
        summaries = [item["payload"] for item in outbox if item["topic"] == "telemetry_batch"]
        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0]["status"], "complete")
        self.assertEqual(summaries[0]["missing_indices"], [])

        self.store.close()
        self.store.open()
        restarted = TelemetryCoordinator(store=self.store, clock=self.clock)
        replay = sample(7, 0, edge_session="33333333-3333-4333-8333-333333333333")
        result = restarted.handle(replay)
        self.assertFalse(result.accepted)
        self.assertEqual(result.disposition, "duplicate")
        self.assertEqual(len(list(self.store.pending_outbox(20))), 7)
        self.assertEqual(restarted.freshness_snapshot()["ph"]["freshness"], "never")

    def test_partial_timeout_is_observable_without_inventing_samples(self) -> None:
        self.coordinator.handle(sample(8, 0))
        self.coordinator.handle(sample(8, 3))
        self.clock.advance_ms(1999)
        self.assertEqual(self.coordinator.expire(), 0)
        self.clock.advance_ms(1)
        self.assertEqual(self.coordinator.expire(), 1)
        outbox = list(self.store.pending_outbox(20))
        self.assertEqual([item["topic"] for item in outbox].count("telemetry"), 2)
        summary = [item["payload"] for item in outbox if item["topic"] == "telemetry_batch"][0]
        self.assertEqual(summary["status"], "partial")
        self.assertEqual(summary["reason"], "timeout")
        self.assertEqual(summary["received_indices"], [0, 3])
        self.assertEqual(summary["missing_indices"], [1, 2, 4, 5])

        self.clock.advance_ms(2999)
        self.assertEqual(self.coordinator.freshness_snapshot()["ph"]["freshness"], "fresh")
        self.clock.advance_ms(1)
        self.assertEqual(self.coordinator.freshness_snapshot()["ph"]["freshness"], "stale")
        late = self.coordinator.handle(sample(8, 1))
        self.assertEqual(late.disposition, "late")
        self.assertEqual(len(list(self.store.pending_outbox(20))), 3)

    def test_duplicate_conflicts_and_sequence_anomalies_are_explicit(self) -> None:
        self.coordinator.handle(sample(1, 0))
        duplicate = self.coordinator.handle(sample(1, 0))
        self.assertEqual(duplicate.disposition, "duplicate")
        with self.assertRaisesRegex(ProtocolViolation, "identity conflict"):
            self.coordinator.handle(sample(1, 0, value=9.0))
        with self.assertRaisesRegex(ProtocolViolation, "identity conflict"):
            self.coordinator.handle(sample(1, 1, sensor_key="ph", unit="pH"))

        self.coordinator.handle(sample(3, 0))
        self.coordinator.handle(sample(2, 0))
        types = [event["event_type"] for event in self.store.journal_events()]
        self.assertIn("telemetry.batch_gap", types)
        self.assertIn("telemetry.batch_reordered", types)

    def test_open_batch_capacity_closes_oldest_as_partial(self) -> None:
        coordinator = TelemetryCoordinator(
            store=self.store, clock=self.clock, open_batch_limit=2
        )
        coordinator.handle(sample(10, 0))
        self.clock.advance_ms(1)
        coordinator.handle(sample(11, 0))
        self.clock.advance_ms(1)
        coordinator.handle(sample(12, 0))
        open_batches = list(self.store.open_telemetry_batches(10))
        self.assertEqual([item["batch_seq"] for item in open_batches], [11, 12])
        summary = [
            item["payload"] for item in self.store.pending_outbox(20)
            if item["topic"] == "telemetry_batch"
        ][0]
        self.assertEqual(summary["batch_seq"], 10)
        self.assertEqual(summary["reason"], "capacity")

    def test_accelerated_batch_soak_keeps_open_work_bounded_across_restart(self) -> None:
        coordinator = TelemetryCoordinator(
            store=self.store,
            clock=self.clock,
            batch_timeout_ms=1_000_000,
            open_batch_limit=8,
        )
        for batch_seq in range(256):
            coordinator.handle(sample(batch_seq, 0))
            self.clock.advance_ms(1)
            self.assertLessEqual(len(list(self.store.open_telemetry_batches(9))), 8)

        expected_open = list(range(248, 256))
        self.assertEqual(
            [item["batch_seq"] for item in self.store.open_telemetry_batches(10)],
            expected_open,
        )
        summaries = [
            item for item in self.store.pending_outbox(1000)
            if item["topic"] == "telemetry_batch"
        ]
        self.assertEqual(len(summaries), 248)
        self.assertTrue(all(item["payload"]["reason"] == "capacity" for item in summaries))

        self.store.close()
        self.store.open()
        self.assertEqual(
            [item["batch_seq"] for item in self.store.open_telemetry_batches(10)],
            expected_open,
        )


if __name__ == "__main__":
    unittest.main()
