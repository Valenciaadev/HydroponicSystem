from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec, encode_frame
from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.event_router import PhysicalEventRouter
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.domain.errors import ProtocolViolation, StoreError
from hydrobox_edge.domain.local_snapshot import project_local_snapshot
from tests.unit.test_physical_session import activate_session


class ReportedStateEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = SQLiteEventStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.addCleanup(self.store.close)
        self.clock = FakeClock(datetime(2026, 10, 23, 12, tzinfo=timezone.utc))
        self.session = PhysicalSession(
            "11111111-1111-4111-8111-111111111111", clock=self.clock, codec=ProtocolV1Codec(),
            session_id_factory=lambda: "66666666-6666-4666-8666-666666666666",
            required_capability_keys=frozenset({"water_level", "water_pump"}),
        )
        activate_session(self.session)
        self.router = PhysicalEventRouter(store=self.store, session=self.session)

    def wire(self, *, seq=10, uptime=100, state=1):
        return encode_frame("STATE", seq, {
            "actuator_key": "water_pump", "state": str(state), "basis": "output_applied",
            "boot_id": self.session.boot_id, "edge_session": self.session.edge_session,
            "uptime_ms": str(uptime),
        })

    def snapshot(self):
        return project_local_snapshot(
            now=self.clock.now_utc(), boot_id=self.session.boot_id,
            edge_session=self.session.edge_session, link_online=True,
            telemetry={}, telemetry_freshness={}, freshness_ms=5_000,
            reported_states={"water_pump": self.store.reported_state("water_pump")},
            reported_freshness=self.router.reported_state_freshness(),
        ).actuators[-1]

    def test_committed_frame_retains_identity_and_is_current_without_creating_ack(self):
        self.router.handle(self.wire())
        report = self.store.reported_state("water_pump")
        self.assertEqual((report["boot_id"], report["edge_session"], report["uptime_ms"], report["frame_seq"]),
                         (self.session.boot_id, self.session.edge_session, 100, 10))
        self.assertEqual(self.snapshot().evidence.freshness, "current")
        self.assertEqual(list(self.store.pending_commands(10)), [])
        payload = list(self.store.pending_outbox(10))[0]["payload"]
        self.assertNotIn("frame_seq", payload)  # Sync v1 envelope is unchanged.
        self.assertNotIn("observed_at", payload)

    def test_duplicate_does_not_refresh_timestamp_cache_or_outbox(self):
        wire = self.wire()
        self.router.handle(wire)
        before = self.store.reported_state("water_pump")
        self.clock.advance_ms(5_000)
        self.router.handle(wire)
        self.assertEqual(self.store.reported_state("water_pump"), before)
        self.assertEqual(self.snapshot().evidence.freshness, "stale")
        self.assertEqual(self.router.reported_state_freshness()["water_pump"]["age_ms"], 5_000)
        self.assertEqual(len(list(self.store.pending_outbox(10))), 1)

    def test_conflicting_identity_is_rejected_without_changing_committed_state(self):
        self.router.handle(self.wire())
        with self.assertRaises(ProtocolViolation):
            self.router.handle(self.wire(state=0))
        self.assertEqual(self.snapshot().reported_state, 1)
        self.assertEqual(len(list(self.store.pending_outbox(10))), 1)

    def test_regressive_sequence_or_uptime_never_overwrites_newer_evidence(self):
        self.router.handle(self.wire())
        before = self.store.reported_state("water_pump")
        for wire in (self.wire(seq=9, uptime=101, state=0), self.wire(seq=11, uptime=99, state=0)):
            self.clock.advance_ms(100)
            self.router.handle(wire)
        self.assertEqual(self.store.reported_state("water_pump"), before)
        self.assertEqual(self.router.reported_state_freshness()["water_pump"]["age_ms"], 200)

    def test_unsigned_sequence_and_uptime_wrap_are_forward_progress(self):
        self.router.handle(self.wire(seq=0xFFFFFFFF, uptime=0xFFFFFFFF))
        self.clock.advance_ms(2)
        self.router.handle(self.wire(seq=0, uptime=0, state=0))
        self.assertEqual(self.snapshot().reported_state, 0)
        self.assertEqual(self.snapshot().evidence.freshness, "current")

    def test_distinct_frame_in_same_millisecond_is_not_a_duplicate(self):
        self.router.handle(self.wire())
        self.router.handle(self.wire(seq=11, state=0))
        self.assertEqual(self.snapshot().reported_state, 0)
        self.assertEqual(len(list(self.store.pending_outbox(10))), 2)

    def test_restart_cannot_restore_live_from_db_or_duplicate_before_new_frame(self):
        wire = self.wire()
        self.router.handle(wire)
        self.store.close()
        self.store.open()
        self.router = PhysicalEventRouter(store=self.store, session=self.session)
        self.assertEqual(self.snapshot().evidence.freshness, "unverified")
        self.router.handle(wire)
        self.assertEqual(self.snapshot().evidence.freshness, "unverified")
        self.router.handle(self.wire(seq=11, uptime=101))
        self.assertEqual(self.snapshot().evidence.freshness, "current")

    def test_session_change_filters_old_cache_and_rejects_old_session_frame(self):
        old_wire = self.wire()
        self.router.handle(old_wire)
        activate_session(self.session)
        self.assertEqual(self.router.reported_state_freshness(), {})
        self.assertEqual(self.snapshot().evidence.freshness, "stale")
        with self.assertRaises(ProtocolViolation):
            self.router.handle(old_wire)
        self.router.handle(self.wire(seq=1, uptime=0, state=0))
        self.assertEqual(self.snapshot().evidence.freshness, "current")

    def test_failed_outbox_commit_rolls_back_report_without_refreshing_cache(self):
        self.router.handle(self.wire())
        before = self.store.reported_state("water_pump")
        self.clock.advance_ms(100)
        with patch.object(self.store, "enqueue_outbox", side_effect=StoreError("injected")):
            with self.assertRaises(StoreError):
                self.router.handle(self.wire(seq=11, uptime=101, state=0))
        self.assertEqual(self.store.reported_state("water_pump"), before)
        self.assertEqual(self.router.reported_state_freshness()["water_pump"]["age_ms"], 100)
        self.assertEqual(len(list(self.store.pending_outbox(10))), 1)

    def test_clock_rollback_and_external_cache_mutation_do_not_restore_freshness(self):
        self.router.handle(self.wire())
        original_time = self.clock.now_utc()
        returned = self.router.reported_state_freshness()
        returned["water_pump"]["state"] = 0
        self.assertEqual(self.snapshot().reported_state, 1)
        self.clock.advance_ms(10_000)
        with patch.object(self.clock, "now_utc", return_value=original_time):
            self.assertEqual(self.snapshot().evidence.reason, "expired")

    def test_storage_delay_is_counted_from_receipt_not_after_commit(self):
        original_time = self.clock.now_utc()
        enqueue = self.store.enqueue_outbox
        def delayed(*args, **kwargs):
            self.clock.advance_ms(6_000)
            return enqueue(*args, **kwargs)
        with patch.object(self.store, "enqueue_outbox", side_effect=delayed):
            self.router.handle(self.wire())
        with patch.object(self.clock, "now_utc", return_value=original_time):
            self.assertEqual(self.snapshot().evidence.reason, "expired")
            self.assertEqual(self.snapshot().evidence.age_ms, 6_000)

    def test_legacy_optional_metadata_remains_unverified_and_bad_metadata_is_rejected(self):
        payload = {"actuator_key": "water_pump", "state": 1, "basis": "output_applied"}
        self.store.record_reported_state(payload, observed_at=self.clock.now_utc().isoformat())
        self.assertEqual(self.snapshot().evidence.freshness, "unverified")
        for kwargs in ({"frame_seq": True}, {"frame_seq": -1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.store.record_reported_state(payload, observed_at="unused", **kwargs)
        with self.assertRaises(ValueError):
            self.store.record_reported_state({**payload, "uptime_ms": "100"}, observed_at="unused")


if __name__ == "__main__":
    unittest.main()
