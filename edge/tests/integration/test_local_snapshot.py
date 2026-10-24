from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec, encode_frame
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.event_router import PhysicalEventRouter
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.application.telemetry_coordinator import TelemetryCoordinator
from hydrobox_edge.domain.local_snapshot import project_local_snapshot
from tests.unit.test_physical_session import activate_session


class LocalSnapshotStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.addCleanup(self.directory.cleanup)
        self.addCleanup(self.store.close)
        self.clock = FakeClock(datetime(2026, 10, 23, 12, tzinfo=timezone.utc))
        self.telemetry = TelemetryCoordinator(store=self.store, clock=self.clock)
        self.payload = {
            "boot_id": "0123456789abcdef",
            "edge_session": "11111111-1111-4111-8111-111111111111",
            "batch_seq": 1, "batch_size": 6, "index": 0,
            "sensor_key": "water_level", "unit": "cm", "status": "ok",
            "value": 0.0, "uptime_ms": 100,
        }

    def snapshot(self):
        return project_local_snapshot(
            now=self.clock.now_utc(), boot_id=self.payload["boot_id"],
            edge_session=self.payload["edge_session"], link_online=True,
            telemetry={"water_level": self.store.latest_telemetry("water_level")},
            reported_states={"fan": self.store.reported_state("fan")},
            telemetry_freshness=self.telemetry.freshness_snapshot(), freshness_ms=5_000,
        )

    def water(self):
        return next(item for item in self.snapshot().sensors if item.sensor_key == "water_level")

    def test_real_store_and_existing_monotonic_coordinator_supply_live_zero(self):
        self.telemetry.handle(self.payload)
        before = list(self.store.journal_events())
        self.assertTrue(self.water().is_live)
        self.assertEqual(self.water().value, 0)
        self.assertEqual(list(self.store.journal_events()), before)

    def test_duplicate_does_not_refresh_age_or_observed_time(self):
        self.telemetry.handle(self.payload)
        observed = self.water().evidence.observed_at
        self.clock.advance_ms(5_000)
        self.assertFalse(self.telemetry.handle(self.payload).accepted)
        self.assertFalse(self.water().is_live)
        self.assertEqual(self.water().evidence.observed_at, observed)

    def test_reopened_store_and_new_coordinator_cannot_resurrect_live_values(self):
        self.telemetry.handle(self.payload)
        self.store.close()
        self.store.open()
        self.telemetry = TelemetryCoordinator(store=self.store, clock=self.clock)
        item = self.water()
        self.assertEqual(item.value, 0)
        self.assertFalse(item.is_live)
        self.assertEqual(item.evidence.freshness, "unverified")

    def test_wall_clock_rollback_does_not_turn_expired_monotonic_sample_live(self):
        self.telemetry.handle(self.payload)
        original_time = self.clock.now_utc()
        self.clock.advance_ms(10_000)
        with patch.object(self.clock, "now_utc", return_value=original_time):
            item = self.water()
        self.assertFalse(item.is_live)
        self.assertEqual(item.evidence.reason, "expired")
        self.assertEqual(item.evidence.age_ms, 10_000)

    def test_partial_report_preserves_output_but_cannot_invent_complete_evidence(self):
        payload = {
            "actuator_key": "fan", "state": 1, "basis": "output_applied",
            "boot_id": self.payload["boot_id"], "edge_session": self.payload["edge_session"],
        }
        self.store.record_reported_state(payload, observed_at=self.clock.now_utc().isoformat())
        report = self.store.reported_state("fan")
        self.assertEqual(report["boot_id"], self.payload["boot_id"])
        self.assertIsNone(report["frame_seq"])
        fan = self.snapshot().actuators[0]
        self.assertEqual(fan.reported_state, 1)
        self.assertEqual(fan.evidence.reason, "session_unverified")

    def test_canonical_state_frame_through_router_is_read_without_creating_ack(self):
        session = PhysicalSession(
            self.payload["edge_session"], clock=self.clock, codec=ProtocolV1Codec(),
            session_id_factory=lambda: "66666666-6666-4666-8666-666666666666",
            required_capability_keys=frozenset({"water_level", "water_pump"}),
        )
        activate_session(session)
        router = PhysicalEventRouter(store=self.store, session=session)
        router.handle(encode_frame("STATE", 10, {
            "actuator_key": "water_pump", "state": "1", "basis": "output_applied",
            "boot_id": session.boot_id, "edge_session": session.edge_session, "uptime_ms": "100",
        }))
        record = self.store.reported_state("water_pump")
        snapshot = project_local_snapshot(
            now=self.clock.now_utc(), boot_id=session.boot_id, edge_session=session.edge_session,
            link_online=True, telemetry={}, reported_states={"water_pump": record},
            telemetry_freshness={}, freshness_ms=5_000,
        )
        pump = next(item for item in snapshot.actuators if item.actuator_key == "water_pump")
        self.assertEqual(pump.reported_state, 1)
        self.assertEqual(pump.basis, "output_applied")
        self.assertIsNone(pump.command_uuid)
        self.assertEqual(pump.evidence.freshness, "unverified")
        self.assertEqual(list(self.store.pending_commands(10)), [])


if __name__ == "__main__":
    unittest.main()
