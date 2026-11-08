from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.adapters.simulation import FakeCentralApi, FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import _MIGRATIONS
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain.errors import AuthenticationError, ConflictAdapterError, RateLimitedError, StoreError, TransientAdapterError
from hydrobox_edge.domain.local_command_registration import OUTBOX_TOPIC, intent_hash, validate_receipt


SITE = "university-lab"
DEVICE = "edge_main"
NOW = "2026-09-15T12:00:00.000Z"
FIXTURES = Path(__file__).parents[3] / "protocol/local-command/v1/golden_registrations.json"


def original_payload():
    registration = json.loads(FIXTURES.read_text(encoding="utf-8"))["valid"][1]["registration"]
    registration["admitted_at"] = NOW
    registration["actuator_key"] = "fan"
    return {
        "local_registration": registration, "local_intent_hash": intent_hash(registration),
        "local_site_key": SITE,
        "request": {"command_uuid": registration["command_uuid"], "operation": "set_state",
                    "actuator_key": registration["actuator_key"], "state": registration["target_state"]},
        "ttl_ms": registration["ttl_ms"],
        "wire_fields": {"boot_id": registration["physical_session"]["boot_id"],
                        "edge_session": registration["physical_session"]["edge_session"]},
    }


class LocalCommandSyncTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)
        self.store.open()
        self.clock = FakeClock(datetime.fromisoformat(NOW.replace("Z", "+00:00")))
        self.api = FakeCentralApi()
        await self.api.connect()
        self.payload = original_payload()
        self.uuid = self.payload["request"]["command_uuid"]
        with self.store.transaction():
            self.store.register_command(self.uuid, self.payload, origin="smart_rule", actuator_key="fan")
        self.result_id = self.store.enqueue_outbox(
            "command_result", {"command_uuid": self.uuid, "status": "expired",
                               "code": "COMMAND_EXPIRED_LOCAL", "uptime_ms": 100},
            f"command:{self.uuid}:expired",
        )
        self.mapper = SyncV1EventMapper(store=self.store, site_key=SITE, device_key=DEVICE)
        self.sync = self.coordinator()

    async def asyncTearDown(self):
        await self.api.close()
        self.store.close()
        self.directory.cleanup()

    def coordinator(self):
        return SyncCoordinator(store=self.store, central_api=self.api, mapper=self.mapper,
                               clock=self.clock, jitter_ratio=0, random_unit=lambda: 0.5)

    def enqueue_health(self):
        return self.store.enqueue_outbox("health", {
            "status": "ready", "observed_at": NOW,
            "components": [{"component_key": "remote_api", "state": "online",
                            "detail_code": "ONLINE", "updated_at": NOW}],
        }, "health:unrelated")

    def receipt(self):
        return self.store.local_command_registration(self.uuid)

    async def test_durable_receipt_precedes_results_and_does_not_change_physical_state(self):
        self.assertIsNone(self.mapper.pending_batch())
        self.store.transition_command(self.uuid, "expired", {"code": "TEST"})
        ingest = self.api.ingest_events

        async def inspect_then_ingest(batch):
            observer = SQLiteEventStore(self.path)
            observer.open()
            try:
                saved = observer.local_command_registration(self.uuid)
                validate_receipt(saved["receipt"], registration=self.payload["local_registration"])
                self.assertEqual(saved["status"], "sent")
                self.assertEqual(observer.command_record(self.uuid)["status"], "expired")
            finally:
                observer.close()
            return await ingest(batch)

        with patch.object(self.api, "ingest_events", side_effect=inspect_then_ingest):
            result = await self.sync.flush_once()
        self.assertEqual(result.accepted, 1)
        self.assertEqual(self.receipt()["receipt"]["status"], "registered")
        self.assertEqual(self.store.command_record(self.uuid)["payload"], self.payload)
        self.assertEqual(self.store.command_attempt_count(self.uuid), 0)
        self.assertIsNone(self.store.reported_state("fan"))
        await self.sync.flush_once()
        self.assertEqual(len(self.api.registration_calls), 1)

    async def test_lost_response_then_restart_repeats_fact_not_execution(self):
        register = self.api.register_local_command

        async def lose_after_commit(registration, *, site_key):
            await register(registration, site_key=site_key)
            raise TransientAdapterError("response lost")

        with patch.object(self.api, "register_local_command", side_effect=lose_after_commit):
            result = await self.sync.flush_once()
        self.assertEqual(result.attempted, 0)
        self.assertEqual(self.receipt()["status"], "pending")
        self.assertEqual(self.store.outbox_record(self.result_id)["attempts"], 0)
        self.store.close()
        self.store.open()
        self.clock.advance_ms(1_000)
        await self.coordinator().flush_once()
        self.assertEqual(self.receipt()["receipt"]["status"], "duplicate")
        self.assertEqual(self.receipt()["receipt"]["registered_at"], NOW)
        self.assertEqual(self.api.registration_calls, [self.payload["local_registration"]] * 2)
        self.assertEqual(self.store.command_attempt_count(self.uuid), 0)

    async def test_local_receipt_commit_failure_cannot_release_results(self):
        record = self.store.record_local_command_receipt

        def fail_after_write(*args):
            record(*args)
            raise StoreError("injected receipt rollback")

        with patch.object(self.store, "record_local_command_receipt", side_effect=fail_after_write):
            with self.assertRaises(StoreError):
                await self.sync.flush_once()
        self.assertEqual(self.receipt()["status"], "pending")
        self.assertIsNone(self.receipt()["receipt"])
        self.assertIsNone(self.mapper.pending_batch())
        self.assertEqual(self.api.ingest_calls, [])
        await self.sync.flush_once()
        self.assertEqual(self.receipt()["receipt"]["status"], "duplicate")

    async def test_conflict_is_visible_and_does_not_block_unrelated_events(self):
        health = self.enqueue_health()
        self.api.fail_next_registration = ConflictAdapterError("conflicting original")
        await self.sync.flush_once()
        saved = self.receipt()
        self.assertEqual(saved["receipt_status"], "rejected")
        self.assertIsNone(saved["receipt"])
        self.assertEqual(saved["last_error_code"], "registration.intervention_required")
        self.assertEqual(self.store.outbox_record(health)["status"], "sent")
        self.assertEqual(self.store.outbox_record(self.result_id)["status"], "pending")
        self.assertEqual(len(list(self.store.journal_events(event_type="local_command.registration_blocked"))), 1)
        await self.sync.flush_once()
        self.assertEqual(len(self.api.registration_calls), 1)

    async def test_backoff_is_durable_and_does_not_hold_telemetry_behind_1000_results(self):
        with self.store.transaction():
            for index in range(1001):
                self.store.enqueue_outbox("command_result", {
                    "command_uuid": self.uuid, "status": "expired", "code": "TEST", "uptime_ms": 100,
                }, f"blocked:{index}")
        health = self.enqueue_health()
        sample = {"sensor_key": "water_level", "unit": "cm", "status": "ok", "value": 0.0,
                  "boot_id": "0123456789abcdef", "edge_session": "11111111-1111-4111-8111-111111111111",
                  "batch_seq": 7, "batch_size": 6, "index": 0, "uptime_ms": 100}
        self.store.register_telemetry_sample(sample, NOW)
        self.store.enqueue_outbox("telemetry", sample, "sample:7:0")
        summary = self.store.close_telemetry_batch(sample["boot_id"], 7, "partial", NOW)
        summary_id = self.store.enqueue_outbox("telemetry_batch", summary, "summary:7")
        self.api.fail_next_registration = TransientAdapterError("unavailable")
        await self.sync.flush_once()
        self.assertEqual(self.receipt()["next_attempt_at"], "2026-09-15T12:00:01.000Z")
        self.assertEqual(self.store.outbox_record(health)["status"], "sent")
        self.assertEqual(self.store.outbox_record(summary_id)["status"], "sent")
        measurement = self.api.ingest_calls[0]["events"][1]
        self.assertEqual(measurement["event_type"], "telemetry.measurement_captured")
        self.assertEqual(measurement["payload"]["readings"][0]["value"], 0.0)
        await self.sync.flush_once()
        self.assertEqual(len(self.api.registration_calls), 1)
        self.assertEqual(self.store.outbox_record(self.result_id)["attempts"], 0)

    async def test_unauthorized_device_never_falls_back_or_releases_results(self):
        self.api.fail_next_registration = AuthenticationError("forbidden")
        with self.assertRaises(AuthenticationError):
            await self.sync.flush_once()
        self.assertEqual(self.api.ingest_calls, [])
        self.assertEqual(self.receipt()["status"], "pending")

    async def test_retry_after_defers_registration_only_and_survives_reopen(self):
        health = self.enqueue_health()
        self.api.fail_next_registration = RateLimitedError("rate limited", retry_after_seconds=12)
        await self.sync.flush_once()
        self.assertEqual(self.receipt()["next_attempt_at"], "2026-09-15T12:00:12.000Z")
        self.assertEqual(self.store.outbox_record(health)["status"], "sent")
        self.store.close()
        self.store.open()
        self.clock.advance_ms(11_999)
        await self.sync.flush_once()
        self.assertEqual(len(self.api.registration_calls), 1)
        self.clock.advance_ms(1)
        await self.sync.flush_once()
        self.assertEqual(len(self.api.registration_calls), 2)
        self.assertEqual(self.store.outbox_record(self.result_id)["status"], "sent")

    async def test_generic_event_receipt_cannot_open_registration_gate(self):
        with self.store.transaction(), self.assertRaises(StoreError):
            self.store.record_outbox_receipt(self.receipt()["id"], {
                "event_uuid": self.uuid, "status": "accepted", "received_at": NOW, "error": None,
            })
        self.assertIsNone(self.mapper.pending_batch())

    async def test_unbound_receipt_cannot_release_results(self):
        self.api.next_registration_receipt = {
            "command_uuid": self.uuid, "intent_hash": "0" * 64,
            "registered_at": NOW, "status": "registered",
        }
        await self.sync.flush_once()
        self.assertEqual(self.receipt()["receipt_status"], "rejected")
        self.assertIsNone(self.mapper.pending_batch())

    async def test_reconfigured_site_blocks_fact_without_retargeting_http(self):
        mapper = SyncV1EventMapper(store=self.store, site_key="other-site", device_key=DEVICE)
        sync = SyncCoordinator(store=self.store, central_api=self.api, mapper=mapper, clock=self.clock)
        await sync.flush_once()
        self.assertEqual(self.api.registration_calls, [])
        self.assertEqual(self.receipt()["receipt_status"], "rejected")

    async def test_queue_and_intent_rollback_together_before_io(self):
        other = deepcopy(self.payload)
        other_uuid = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
        other["local_registration"]["command_uuid"] = other_uuid
        other["local_intent_hash"] = intent_hash(other["local_registration"])
        with self.assertRaises(StoreError):
            with self.store.transaction():
                self.store.register_command(other_uuid, other, origin="smart_rule", actuator_key="fan")
                raise StoreError("injected admission failure")
        self.assertIsNone(self.store.command_record(other_uuid))
        self.assertIsNone(self.store.local_command_registration(other_uuid))

    async def test_one_local_conflict_does_not_stop_another_local_registration(self):
        other = deepcopy(self.payload)
        other_uuid = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
        other["request"]["command_uuid"] = other_uuid
        other["local_registration"]["command_uuid"] = other_uuid
        other["local_intent_hash"] = intent_hash(other["local_registration"])
        with self.store.transaction():
            self.store.register_command(other_uuid, other, origin="smart_rule", actuator_key="fan")
        other_result = self.store.enqueue_outbox("command_result", {
            "command_uuid": other_uuid, "status": "expired", "code": "TEST", "uptime_ms": 100,
        }, "other-result")
        self.api.fail_next_registration = ConflictAdapterError("conflict")
        await self.sync.flush_once()
        await self.sync.flush_once()
        self.assertEqual(self.receipt()["receipt_status"], "rejected")
        self.assertEqual(self.store.outbox_record(other_result)["status"], "sent")
        self.assertEqual(self.store.outbox_record(self.result_id)["status"], "pending")


class LocalCommandUpgradeTests(unittest.TestCase):
    def make_v7(self, path):
        connection = sqlite3.connect(path)
        for version in range(1, 8):
            connection.executescript(_MIGRATIONS[version])
            connection.execute("INSERT INTO edge_schema_versions VALUES (?, ?)", (version, NOW))
            connection.commit()
        return connection

    def test_v7_upgrade_links_existing_results_and_queues_only_recorded_original_facts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "edge.sqlite3"
            payload = original_payload()
            uuid = payload["local_registration"]["command_uuid"]
            with self.make_v7(path) as connection:
                connection.execute("INSERT INTO command_inbox(command_uuid,payload_hash,payload_json,status,received_at,origin) "
                                   "VALUES (?, 'kept-hash', ?, 'completed', ?, 'smart_rule')", (uuid, json.dumps(payload), NOW))
                connection.execute("INSERT INTO command_inbox(command_uuid,payload_hash,payload_json,status,received_at,origin) "
                                   "VALUES ('old-unprovenanced', 'old-hash', '{}', 'completed', ?, 'smart_rule')", (NOW,))
                connection.execute("INSERT INTO outbox(topic,payload_json,idempotency_key,created_at) "
                                   "VALUES ('command_result', ?, 'result-existing-id', ?)",
                                   (json.dumps({"command_uuid": uuid}), NOW))
            connection.close()
            store = SQLiteEventStore(path)
            try:
                store.open()
                self.assertEqual(store.schema_version, SCHEMA_VERSION)
                self.assertEqual(store.command_record(uuid)["payload"], payload)
                self.assertEqual(store.command_record(uuid)["payload_hash"], "kept-hash")
                self.assertEqual(store.outbox_record(1)["idempotency_key"], "result-existing-id")
                self.assertIsNone(store.local_command_registration("old-unprovenanced"))
                warning = list(store.journal_events(event_type="local_command.registration_unavailable"))
                self.assertEqual(warning[0]["aggregate_id"], "old-unprovenanced")
                self.assertIsNotNone(store.local_command_registration(uuid))
                self.assertEqual(list(store.pending_sync_outbox(1000)), [])
                store.close()
                store.open()
                self.assertEqual(len(list(store.pending_outbox(1000, topic=OUTBOX_TOPIC))), 1)
            finally:
                store.close()

    def test_v8_backfill_failure_rolls_back_column_queue_and_version(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "edge.sqlite3"
            connection = self.make_v7(path)
            connection.close()
            store = SQLiteEventStore(path)
            with patch.object(store, "_migrate_command_links", side_effect=StoreError("injected upgrade failure")):
                with self.assertRaises(StoreError):
                    store.open()
            with sqlite3.connect(path) as connection:
                self.assertEqual(connection.execute("SELECT MAX(version) FROM edge_schema_versions").fetchone()[0], 7)
                self.assertNotIn("command_uuid", {row[1] for row in connection.execute("PRAGMA table_info(outbox)")})
            connection.close()
            try:
                store.open()
                self.assertEqual(store.schema_version, SCHEMA_VERSION)
                self.assertTrue(store.integrity_check())
            finally:
                store.close()

    def test_upgrade_keeps_recovery_credential_and_guard_without_provisioning(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "edge.sqlite3"
            connection = self.make_v7(path)
            connection.execute(
                "INSERT INTO local_recovery(singleton,principal_uuid,generation,profile,salt,verifier,changed_at,failures_json,blocked_until) "
                "VALUES (1, ?, ?, 'scrypt-64m-v1', ?, ?, ?, ?, ?)",
                ("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                 b"s" * 16, b"v" * 32, NOW, json.dumps([NOW]), NOW),
            )
            connection.commit()
            connection.close()
            store = SQLiteEventStore(path)
            try:
                store.open()
                credential, guard = store.recovery_state()
                self.assertEqual(credential.principal_uuid, "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
                self.assertEqual(credential.generation, "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
                self.assertEqual(credential.verifier, b"v" * 32)
                self.assertEqual(guard.failures, (NOW,))
                self.assertEqual(guard.blocked_until, NOW)
            finally:
                store.close()
