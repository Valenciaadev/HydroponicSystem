"""Calendar history persistence/publication fixtures; no physical admission."""
from copy import deepcopy
from datetime import datetime
import hashlib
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
from hydrobox_edge.domain import automation_registration as calendar
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.domain.sync_v1 import canonical_json
from .test_control_authority_sync import change, recovery_payload, SITE, DEVICE
from .test_automation_feed import rule

ROOT = Path(__file__).parents[3]
DUE = "2026-11-03T14:30:00.000000Z"
ADMITTED = "2026-11-03T14:30:01.000001Z"
NOW = "2026-11-04T12:00:00.000Z"


class CalendarCommandSyncTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)
        self.store.open()
        self.api = FakeCentralApi()
        await self.api.connect()
        self.clock = FakeClock(datetime.fromisoformat(NOW.replace("Z", "+00:00")))

    async def asyncTearDown(self):
        self.store.close()
        await self.api.close()
        self.directory.cleanup()

    def sync(self):
        return SyncCoordinator(store=self.store, central_api=self.api, clock=self.clock, jitter_ratio=0,
                               mapper=SyncV1EventMapper(store=self.store, site_key=SITE, device_key=DEVICE))

    def prepare(self):
        definition = rule()
        intent = deepcopy(json.loads((ROOT / "protocol/local-command/v2/golden_registrations.json").read_bytes())["valid"][0]["registration"])
        intent.update(admitted_at=ADMITTED, authority_change_uuid=change()["change_uuid"], target_state=1)
        intent["actor"].update(rule_uuid=definition["rule_uuid"], rule_version=definition["version"],
                               scheduled_for=DUE, execution_uuid=occurrence_id(definition["rule_uuid"], DUE),
                               definition_hash=hashlib.sha256(canonical_json(definition).encode("ascii")).hexdigest())
        intent["command_uuid"] = calendar.command_id(intent["actor"]["execution_uuid"])
        payload = {"local_registration": intent, "local_intent_hash": calendar.intent_hash(intent),
                   "local_site_key": SITE, "request": {"command_uuid": intent["command_uuid"],
                   "operation": "set_state", "actuator_key": "fan", "state": 1}}
        self.store.replace_automations([definition], updated_at="2026-11-03T12:00:00.000000Z",
                                      revision="a" * 64, expected_revision=None)
        with self.store.transaction():
            self.store.record_automation_occurrence(definition["rule_uuid"], 1,
                scheduled_for=DUE, recorded_at=ADMITTED)
            self.store.record_authority_change(change())
        return payload

    def register(self, payload):
        with self.store.transaction():
            return self.store.register_command(payload["local_registration"]["command_uuid"], payload,
                                               origin="automation", actuator_key="fan")

    async def test_fact_survives_restart_without_becoming_pending_physical_work(self):
        payload = self.prepare()
        self.register(payload)
        self.store.close()
        self.store.open()
        original = self.store.command_record(payload["request"]["command_uuid"])
        self.assertEqual(original["payload"], payload)
        self.assertEqual(original["origin"], "automation")
        self.assertEqual(list(self.store.pending_commands(100)), [])
        self.assertEqual(list(self.store.pending_actuator_commands("fan")), [])
        self.assertEqual(len(list(self.store.pending_outbox(100))), 2)
        with self.assertRaises(StoreError):
            self.store.register_command(payload["request"]["command_uuid"], payload,
                                        origin="automation", actuator_key="fan")

    async def test_original_occurrence_action_authority_and_hash_are_required(self):
        original = self.prepare()
        for field, value in (("local_site_key", "wrong-site"), ("local_intent_hash", "0" * 64)):
            payload = deepcopy(original)
            payload[field] = value
            with self.subTest(field=field), self.assertRaises(StoreError):
                self.register(payload)
        for field, value in (("authority_change_uuid", "99999999-9999-4999-8999-999999999999"),
                             ("target_state", 0), ("admitted_at", DUE)):
            payload = deepcopy(original)
            payload["local_registration"][field] = value
            payload["local_intent_hash"] = calendar.intent_hash(payload["local_registration"])
            with self.subTest(field=field), self.assertRaises(StoreError):
                self.register(payload)
        for field, value in (("definition_hash", "0" * 64), ("rule_version", 2)):
            payload = deepcopy(original)
            payload["local_registration"]["actor"][field] = value
            payload["local_intent_hash"] = calendar.intent_hash(payload["local_registration"])
            with self.subTest(field=field), self.assertRaises(StoreError):
                self.register(payload)
        for value in (None, [], {"operation": "set_state"}):
            payload = {**original, "request": value}
            with self.subTest(request=value), self.assertRaises(StoreError):
                self.register(payload)
        self.assertIsNone(self.store.command_record(original["request"]["command_uuid"]))
        self.register(original)

    async def test_history_keeps_original_definition_after_edit_without_granting_physical_work(self):
        payload = self.prepare()
        definition = rule(version=2)
        definition["action"]["target_state"] = 0
        self.store.replace_automations([definition], updated_at="2026-11-04T12:00:00.000000Z",
                                      revision="b" * 64, expected_revision="a" * 64)
        self.store.replace_automations([], updated_at="2026-11-04T12:00:00.000000Z",
                                      revision="c" * 64, expected_revision="b" * 64)
        self.register(payload)
        self.assertEqual(self.store.command_record(payload["request"]["command_uuid"])["payload"], payload)
        self.assertEqual(list(self.store.pending_commands(100)), [])
        with self.store.transaction(), self.assertRaises(StoreError):
            self.store.register_command(payload["request"]["command_uuid"], payload,
                                        origin="smart_rule", actuator_key="fan")

    def result(self, payload):
        command_uuid = payload["request"]["command_uuid"]
        return self.store.enqueue_outbox("command_result", {"command_uuid": command_uuid,
            "status": "expired", "code": "COMMAND_EXPIRED_LOCAL", "uptime_ms": 100}, "result:" + command_uuid)

    async def test_results_wait_for_durable_receipt_while_unrelated_health_drains(self):
        payload = self.prepare()
        self.register(payload)
        result = self.result(payload)
        health = self.store.enqueue_outbox("health", {"status": "ready", "observed_at": NOW,
            "components": [{"component_key": "remote_api", "state": "online", "detail_code": "ONLINE", "updated_at": NOW}]}, "health:calendar")
        await self.sync().flush_once()
        self.assertEqual(self.store.outbox_record(result)["status"], "pending")
        self.assertEqual(self.store.outbox_record(health)["status"], "sent")
        await self.sync().flush_once()
        self.assertEqual(self.store.outbox_record(result)["status"], "sent")
        self.assertEqual(self.store.command_record(payload["request"]["command_uuid"])["status"], "received")
        self.assertIsNone(self.store.reported_state("fan"))

    async def test_conflict_blocks_fact_and_keeps_results_local_without_retry(self):
        from hydrobox_edge.domain.errors import ConflictAdapterError
        payload = self.prepare()
        self.register(payload)
        result = self.result(payload)
        sync = self.sync()
        await sync.flush_once()
        self.api.fail_next_registration = ConflictAdapterError("same UUID changed body")
        await sync.flush_once()
        registration = self.store.local_command_registration(payload["request"]["command_uuid"])
        self.assertEqual(registration["receipt_status"], "rejected")
        self.assertEqual(self.store.outbox_record(result)["status"], "pending")
        await sync.flush_once()
        self.assertEqual(len(self.api.registration_calls), 1)

    async def test_corrupt_authority_receipt_is_blocked_before_http(self):
        payload = self.prepare()
        self.register(payload)
        sync = self.sync()
        await sync.flush_once()
        publication = self.store.authority_publication(change()["change_uuid"])
        receipt = {**publication["receipt"], "change_hash": "0" * 64}
        self.store._execute("UPDATE outbox SET receipt_json=? WHERE id=?", (json.dumps(receipt), publication["id"]))
        await sync.flush_once()
        self.assertEqual(self.api.registration_calls, [])
        self.assertEqual(self.store.local_command_registration(payload["request"]["command_uuid"])["receipt_status"], "rejected")

    async def test_receipt_persistence_failure_cannot_release_result_and_retry_keeps_uuid(self):
        payload = self.prepare()
        self.register(payload)
        result = self.result(payload)
        sync = self.sync()
        await sync.flush_once()
        with patch.object(self.store, "record_local_command_receipt", side_effect=StoreError("disk failure")):
            with self.assertRaises(StoreError):
                await sync.flush_once()
        self.assertEqual(self.store.outbox_record(result)["status"], "pending")
        self.assertIsNone(self.store.local_command_registration(payload["request"]["command_uuid"])["receipt"])
        await sync.flush_once()
        self.assertEqual(self.store.local_command_registration(payload["request"]["command_uuid"])["receipt"]["status"], "duplicate")
        self.assertEqual(self.api.registration_calls, [payload["local_registration"]] * 2)

    async def test_last_outbox_insert_failure_rolls_back_fact_without_replacing_occurrence(self):
        payload = self.prepare()
        before = self.store.automation_occurrence(payload["local_registration"]["actor"]["execution_uuid"])
        enqueue = self.store.enqueue_outbox
        def fail(*args, **kwargs):
            enqueue(*args, **kwargs)
            raise StoreError("fixture after enqueue")
        with patch.object(self.store, "enqueue_outbox", side_effect=fail), self.assertRaises(StoreError):
            self.register(payload)
        self.assertIsNone(self.store.command_record(payload["request"]["command_uuid"]))
        self.assertIsNone(self.store.local_command_registration(payload["request"]["command_uuid"]))
        self.assertEqual(self.store.automation_occurrence(before["execution_uuid"]), before)
        self.register(payload)

    async def test_authority_receipt_precedes_fact_and_restart_preserves_original(self):
        payload = self.prepare()
        self.register(payload)
        sync = self.sync()
        await sync.flush_once()
        self.assertEqual(self.api.registration_calls, [])
        self.assertEqual(len(self.api.authority_calls), 1)
        self.store.close()
        self.store.open()
        await sync.flush_once()
        self.assertEqual(self.api.registration_calls, [payload["local_registration"]])
        receipt = self.store.local_command_registration(payload["request"]["command_uuid"])["receipt"]
        calendar.validate_receipt(receipt, registration=payload["local_registration"])
        await sync.flush_once()
        self.assertEqual(len(self.api.registration_calls), 1)

    async def test_lost_http_response_reuses_original_body_and_uuid(self):
        from hydrobox_edge.domain.errors import TransientAdapterError
        payload = self.prepare()
        self.register(payload)
        sync = self.sync()
        await sync.flush_once()
        original = self.api.register_local_command
        async def lose_response(value, *, site_key):
            await original(value, site_key=site_key)
            raise TransientAdapterError("response lost")
        with patch.object(self.api, "register_local_command", side_effect=lose_response):
            await sync.flush_once()
        self.assertIsNone(self.store.local_command_registration(payload["request"]["command_uuid"])["receipt"])
        self.store.close()
        self.store.open()
        self.clock.advance_ms(120_000)
        await sync.flush_once()
        record = self.store.local_command_registration(payload["request"]["command_uuid"])
        self.assertEqual(record["receipt"]["status"], "duplicate")
        self.assertEqual(self.api.registration_calls, [payload["local_registration"]] * 2)
        self.assertEqual(list(self.store.pending_commands(100)), [])

    async def test_waiting_calendar_does_not_hide_ready_recovery_fact(self):
        payload = self.prepare()
        self.register(payload)
        # The later recovery publication depends on its own v1 fact. Initial
        # automatic authority is still pending, so the earlier v2 must wait.
        definitions = [rule(number) for number in range(1, 103)]
        self.store.replace_automations(definitions, updated_at="2026-11-04T12:00:00.000000Z",
                                      revision="b" * 64, expected_revision="a" * 64)
        with self.store.transaction():
            for definition in definitions[1:]:
                copy = deepcopy(payload)
                actor = copy["local_registration"]["actor"]
                actor.update(rule_uuid=definition["rule_uuid"], execution_uuid=occurrence_id(definition["rule_uuid"], DUE),
                             definition_hash=hashlib.sha256(canonical_json(definition).encode("ascii")).hexdigest())
                uuid = calendar.command_id(actor["execution_uuid"])
                copy["local_registration"]["command_uuid"] = uuid
                copy["request"]["command_uuid"] = uuid
                copy["local_intent_hash"] = calendar.intent_hash(copy["local_registration"])
                self.store.record_automation_occurrence(definition["rule_uuid"], 1, scheduled_for=DUE, recorded_at=ADMITTED)
                self.store.register_command(uuid, copy, origin="automation", actuator_key="fan")
        recovery = recovery_payload()
        with self.store.transaction():
            self.store.register_command(change(1)["command_uuid"], recovery,
                                        origin="local_recovery", actuator_key="fan")
            self.store.record_authority_change(change(1))
        sync = self.sync()
        await sync.flush_once()
        self.assertEqual(self.api.registration_calls, [recovery["local_registration"]])
        await sync.flush_once()
        self.assertEqual(self.api.registration_calls[-1], payload["local_registration"])
        await sync.flush_once()
        self.assertIsNotNone(self.store.authority_publication(change(1)["change_uuid"])["receipt"])
        self.assertEqual(list(self.store.pending_commands(100)), [])


class CalendarStoreMigrationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def seed_v12(self):
        with patch("hydrobox_edge.adapters.sqlite.event_store.SCHEMA_VERSION", 12):
            self.store.open()
        with self.store.transaction():
            self.store.record_authority_change(change())
            payload = recovery_payload()
            self.store.register_command(change(1)["command_uuid"], payload,
                                        origin="local_recovery", actuator_key="fan")
            self.store.record_authority_change(change(1))
            self.store.set_metadata("migration.fixture", "preserve")
            definition = rule()
        self.store.replace_automations([definition], updated_at=DUE, revision="a" * 64, expected_revision=None)
        with self.store.transaction():
            self.store.record_automation_occurrence(definition["rule_uuid"], 1,
                                                   scheduled_for=DUE, recorded_at=ADMITTED)
        self.store.close()
        return self.snapshot()

    def snapshot(self):
        with sqlite3.connect(self.path) as db:
            tables = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' "
                      "AND name NOT LIKE 'sqlite_%' AND name != 'edge_schema_versions' ORDER BY name")]
            return {table: db.execute('SELECT * FROM "' + table + '" ORDER BY rowid').fetchall() for table in tables}

    def test_upgrade_preserves_all_rows_including_authority_foreign_keys(self):
        before = self.seed_v12()
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.assertEqual(self.snapshot(), before)
        db = self.store._connection
        self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        with self.assertRaises(StoreError):
            self.store._execute("DELETE FROM command_inbox WHERE command_uuid = ?", (change(1)["command_uuid"],))
        self.store.close()
        self.store.open()
        self.assertEqual(self.snapshot(), before)

    def test_failure_after_rebuild_rolls_back_schema_data_and_version(self):
        before = self.seed_v12()
        with patch.dict(_MIGRATIONS, {13: _MIGRATIONS[13] + "INSERT INTO nonexistent_fixture VALUES(1);"}):
            with self.assertRaises(StoreError):
                self.store.open()
        self.assertIsNone(self.store._connection)
        self.assertEqual(self.snapshot(), before)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT MAX(version) FROM edge_schema_versions").fetchone()[0], 12)
            sql = db.execute("SELECT sql FROM sqlite_master WHERE name='command_inbox'").fetchone()[0]
            self.assertNotIn("'automation'", sql)
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.assertEqual(self.snapshot(), before)

    def test_existing_dangling_foreign_key_aborts_upgrade_without_committing_version(self):
        self.seed_v12()
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT INTO control_authority_heads VALUES(?,?,?,?)",
                       ("broken-site", DEVICE, "fan", "99999999-9999-4999-8999-999999999999"))
        before = self.snapshot()
        with self.assertRaises(StoreError):
            self.store.open()
        self.assertEqual(self.snapshot(), before)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT MAX(version) FROM edge_schema_versions").fetchone()[0], 12)

    def test_fresh_store_enforces_origin_check_and_rejects_future_schema(self):
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        with self.assertRaises(StoreError):
            self.store._execute("INSERT INTO command_inbox(command_uuid,payload_hash,payload_json,status,received_at,origin) "
                                "VALUES('invalid','hash','{}','received','now','other')")
        self.store.close()
        with patch("hydrobox_edge.adapters.sqlite.event_store.SCHEMA_VERSION", 12), self.assertRaises(StoreError):
            self.store.open()
