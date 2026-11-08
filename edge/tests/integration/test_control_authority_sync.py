"""Prepared authority metadata, never authorization, timers or physical handoff."""

from copy import deepcopy
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.adapters.simulation import FakeCentralApi, FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import _MIGRATIONS
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain import control_authority as authority
from hydrobox_edge.domain.errors import AuthenticationError, ConflictAdapterError, StoreError, RateLimitedError, TransientAdapterError
from hydrobox_edge.domain.local_command_registration import intent_hash
from hydrobox_edge.domain.sync_v1 import SyncContractError


ROOT = Path(__file__).parents[3]
NOW = "2026-10-24T12:07:30.000Z"
SITE = "university-lab"
DEVICE = "edge_main"


def change(index=0):
    value = json.loads((ROOT / "protocol/control-authority/v1/golden_authority.json").read_text())["valid"][index]["change"]
    return {**value, "site_key": SITE}


def recovery_payload(index=1):
    intent = json.loads((ROOT / "protocol/local-command/v1/golden_registrations.json").read_text())["valid"][0]["registration"]
    intent["command_uuid"] = change(index)["command_uuid"]
    return {"local_registration": intent, "local_intent_hash": intent_hash(intent), "local_site_key": SITE,
            "request": {"command_uuid": intent["command_uuid"], "operation": "set_state", "actuator_key": "fan", "state": 1}}


class ControlAuthoritySyncTests(unittest.IsolatedAsyncioTestCase):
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

    def record(self, index=0):
        with self.store.transaction():
            return self.store.record_authority_change(change(index))

    def admit_fixture(self, index=1):
        # Storage fixture only: no coordinator.submit, IPC, serial or fake rule actor.
        payload = recovery_payload(index)
        with self.store.transaction():
            self.store.register_command(change(index)["command_uuid"], payload, origin="local_recovery", actuator_key="fan")
            self.store.record_authority_change(change(index))
        return self.store.enqueue_outbox("command_result", {
            "command_uuid": change(index)["command_uuid"], "status": "expired", "code": "COMMAND_EXPIRED_LOCAL", "uptime_ms": 100,
        }, "result:" + change(index)["command_uuid"])

    def health(self):
        return self.store.enqueue_outbox("health", {"status": "ready", "observed_at": NOW,
            "components": [{"component_key": "remote_api", "state": "online", "detail_code": "ONLINE", "updated_at": NOW}]}, "health:unrelated")

    async def test_causal_chain_and_receipts_release_results_without_physical_effects(self):
        self.record()
        first = self.admit_fixture()
        second = self.admit_fixture(2)
        self.record(3)
        calls = []
        original = self.api.register_control_authority

        async def inspect(value):
            calls.append(value["change_uuid"])
            if value["command_uuid"] is not None:
                self.assertIsNotNone(self.store.local_command_registration(value["command_uuid"])["receipt"])
            return await original(value)

        with patch.object(self.api, "register_control_authority", side_effect=inspect):
            for _ in range(4):
                await self.sync().flush_once()
        self.assertEqual(calls, [change(i)["change_uuid"] for i in range(4)])
        for item in (first, second):
            self.assertEqual(self.store.outbox_record(item)["receipt_status"], "accepted")
        self.assertEqual(self.store.authority_head(SITE, DEVICE, "fan"), change(3))
        self.assertEqual(self.store.command_attempt_count(change(1)["command_uuid"]), 0)
        self.assertEqual(list(self.store.pending_commands(100)), [])
        self.assertIsNone(self.store.reported_state("fan"))
        self.assertIsNone(self.store.active_external_hold("fan", now=NOW))

    async def test_response_loss_restart_retries_original_not_latest_head(self):
        self.record()
        self.admit_fixture()
        publish = self.api.register_control_authority

        async def lose(value):
            await publish(value)
            raise TransientAdapterError("lost response")

        with patch.object(self.api, "register_control_authority", side_effect=lose):
            await self.sync().flush_once()
        self.store.close()
        self.store.open()
        self.clock.advance_ms(1000)
        await self.sync().flush_once()
        saved = self.store.authority_publication(change()["change_uuid"])
        self.assertEqual(saved["receipt"]["status"], "duplicate")
        self.assertEqual(self.api.authority_calls, [change(), change()])
        self.assertEqual(self.store.authority_head(SITE, DEVICE, "fan"), change(1))
        await self.sync().flush_once()
        self.assertEqual(self.api.authority_calls[-1], change(1))

    async def test_original_fact_must_commit_before_local_authority_and_results(self):
        self.record()
        result_id = self.admit_fixture()
        await self.sync().flush_once()  # initial authority may publish, local fact also commits
        authority_id = self.store.authority_publication(change(1)["change_uuid"])["id"]
        with patch.object(self.store, "record_authority_receipt", side_effect=StoreError("injected commit failure")):
            with self.assertRaises(StoreError):
                await self.sync().flush_once()
        self.assertEqual(self.store.outbox_record(authority_id)["status"], "pending")
        self.assertEqual(self.store.outbox_record(result_id)["attempts"], 0)
        self.store.close()
        self.store.open()
        await self.sync().flush_once()
        self.assertEqual(self.store.outbox_record(result_id)["status"], "sent")
        self.assertEqual(self.store.outbox_record(authority_id)["receipt"]["status"], "duplicate")

    async def test_conflict_is_terminal_without_rebase_and_unrelated_events_drain(self):
        self.record()
        result_id = self.admit_fixture()
        health_id = self.health()
        with patch.object(self.api, "register_control_authority", side_effect=ConflictAdapterError("private body")):
            result = await self.sync().flush_once()
        self.assertEqual(result.accepted, 1)
        self.assertEqual(self.store.outbox_record(health_id)["status"], "sent")
        self.assertEqual(self.store.authority_publication(change()["change_uuid"])["receipt_status"], "rejected")
        for _ in range(3):
            await self.sync().flush_once()
        self.assertEqual(self.store.outbox_record(result_id)["attempts"], 0)
        self.assertEqual(self.api.authority_calls, [])
        self.assertEqual(self.store.authority_head(SITE, DEVICE, "fan"), change(1))
        self.assertNotIn("private body", json.dumps(list(self.store.journal_events())))

    async def test_blocked_chain_does_not_starve_another_actuator_before_limit(self):
        self.record()
        with patch.object(self.api, "register_control_authority", side_effect=ConflictAdapterError("conflict")):
            await self.sync().flush_once()
        self.admit_fixture()
        other = {**change(), "actuator_key": "water_pump", "change_uuid": "99999999-9999-4999-8999-999999999999"}
        with self.store.transaction():
            self.store.record_authority_change(other)
        await self.sync().flush_once()
        self.assertEqual(self.api.authority_calls, [other])

    async def test_transient_and_rate_limit_retry_preserve_uuids_and_allow_health(self):
        self.record()
        self.health()
        with patch.object(self.api, "register_control_authority", side_effect=RateLimitedError("rate", retry_after_seconds=12)):
            result = await self.sync().flush_once()
        self.assertEqual(result.accepted, 1)
        item = self.store.authority_publication(change()["change_uuid"])
        self.assertEqual(item["attempts"], 1)
        self.clock.advance_ms(11000)
        await self.sync().flush_once()
        self.assertEqual(self.api.authority_calls, [])
        self.clock.advance_ms(1000)
        await self.sync().flush_once()
        self.assertEqual(self.api.authority_calls, [change()])

    async def test_authentication_failure_never_falls_back_or_marks_sent(self):
        self.record()
        with patch.object(self.api, "register_control_authority", side_effect=AuthenticationError("revoked")):
            with self.assertRaises(AuthenticationError):
                await self.sync().flush_once()
        self.assertEqual(self.store.authority_publication(change()["change_uuid"])["status"], "pending")

    async def test_receipt_identity_or_hash_mismatch_blocks_dependents(self):
        self.record()
        with patch.object(self.api, "register_control_authority", return_value={"status": "registered"}):
            await self.sync().flush_once()
        self.assertEqual(self.store.authority_publication(change()["change_uuid"])["receipt_status"], "rejected")

    async def test_transaction_failure_rolls_back_fact_head_and_queue(self):
        self.record()
        payload = recovery_payload()
        with self.assertRaises(StoreError):
            with self.store.transaction():
                self.store.register_command(change(1)["command_uuid"], payload, origin="local_recovery", actuator_key="fan")
                self.store.record_authority_change(change(1))
                raise StoreError("crash before commit")
        self.store.close()
        self.store.open()
        self.assertEqual(self.store.authority_head(SITE, DEVICE, "fan"), change())
        self.assertIsNone(self.store.command_record(change(1)["command_uuid"]))
        self.assertIsNone(self.store.authority_change(change(1)["change_uuid"]))
        self.assertEqual(len(list(self.store.pending_outbox(100))), 1)

    async def test_duplicate_old_change_never_restores_head_or_renews_publication(self):
        first = self.record()
        self.admit_fixture()
        self.assertEqual(self.record(), first)
        self.assertEqual(self.store.authority_head(SITE, DEVICE, "fan"), change(1))
        with self.store.transaction(), self.assertRaises(StoreError):
            self.store.record_authority_change({**change(), "occurred_at": NOW})
        self.assertEqual(len(list(self.store.pending_outbox(100, topic=authority.OUTBOX_TOPIC))), 2)

    async def test_no_missing_recovery_fact_or_stale_predecessor_is_admitted(self):
        self.record()
        with self.assertRaises(StoreError), self.store.transaction():
            self.store.record_authority_change(change(1))
        with self.assertRaises(SyncContractError), self.store.transaction():
            self.store.record_authority_change(change(2))
        with self.assertRaises(StoreError):
            self.store.record_authority_change(change())

    async def test_origin_and_actor_must_agree_and_unbound_recovery_results_remain_held(self):
        payload = recovery_payload()
        wrong = deepcopy(payload)
        wrong["local_registration"]["actor"]["kind"] = "smart_rule"
        with self.assertRaises((StoreError, SyncContractError)), self.store.transaction():
            self.store.register_command(change(1)["command_uuid"], wrong, origin="local_recovery", actuator_key="fan")
        with self.store.transaction():
            self.store.register_command(change(1)["command_uuid"], payload, origin="local_recovery", actuator_key="fan")
        external_uuid = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
        self.store.register_command(external_uuid, {"original": "external"}, actuator_key="fan")
        self.assertEqual([row["command_uuid"] for row in self.store.pending_commands(1)], [external_uuid])
        item = self.store.enqueue_outbox("command_result", {"command_uuid": change(1)["command_uuid"], "status": "expired", "code": "EXPIRED", "uptime_ms": 1}, "result:unbound")
        await self.sync().flush_once()
        self.assertEqual(self.store.outbox_record(item)["attempts"], 0)
        self.assertEqual(self.api.authority_calls, [])

    async def test_wrong_site_is_blocked_without_http(self):
        with self.store.transaction():
            self.store.record_authority_change({**change(), "site_key": "other-site"})
        await self.sync().flush_once()
        self.assertEqual(self.api.authority_calls, [])

    async def test_original_command_cannot_renew_twice_after_return(self):
        self.record()
        self.admit_fixture()
        returned = {**change(3), "previous_change_uuid": change(1)["change_uuid"]}
        with self.store.transaction():
            self.store.record_authority_change(returned)
        count = len(list(self.store.pending_outbox(100)))
        reused = {**change(1), "previous_change_uuid": returned["change_uuid"],
                  "change_uuid": "55555555-5555-4555-8555-555555555555"}
        with self.assertRaises(StoreError), self.store.transaction():
            self.store.record_authority_change(reused)
        self.assertEqual(len(list(self.store.pending_outbox(100))), count)
        self.assertEqual(self.store.authority_head(SITE, DEVICE, "fan"), returned)

    async def test_head_write_failure_rolls_back_history_and_outbox(self):
        execute = self.store._execute

        def fail_head(statement, *args, **kwargs):
            if statement.startswith("INSERT INTO control_authority_heads"):
                raise StoreError("injected head failure")
            return execute(statement, *args, **kwargs)

        with patch.object(self.store, "_execute", side_effect=fail_head):
            with self.assertRaises(StoreError):
                self.record()
        self.assertIsNone(self.store.authority_change(change()["change_uuid"]))
        self.assertIsNone(self.store.authority_head(SITE, DEVICE, "fan"))
        self.assertEqual(list(self.store.pending_outbox(100)), [])

    async def test_generic_event_receipt_cannot_release_authority(self):
        item_id = self.record()
        with self.assertRaises(StoreError), self.store.transaction():
            self.store.record_outbox_receipt(item_id, {"status": "accepted", "received_at": NOW})
        self.assertEqual(self.store.outbox_record(item_id)["status"], "pending")

    async def test_future_local_head_never_rebases_history_on_retry(self):
        self.record()
        self.admit_fixture()
        self.admit_fixture(2)
        self.record(3)
        self.clock.advance_ms(3600000)
        for _ in range(4):
            await self.sync().flush_once()
        self.assertEqual(self.api.authority_calls, [change(i) for i in range(4)])
        self.assertEqual(self.store.authority_head(SITE, DEVICE, "fan"), change(3))

    async def test_registration_conflict_holds_local_transition_without_starving_health(self):
        self.record()
        result = self.admit_fixture()
        self.api.fail_next_registration = ConflictAdapterError("original conflict")
        self.health()
        self.assertEqual((await self.sync().flush_once()).accepted, 1)
        await self.sync().flush_once()
        self.assertEqual(self.api.authority_calls, [change()])
        self.assertEqual(self.store.outbox_record(result)["attempts"], 0)
        self.assertEqual(self.store.authority_publication(change(1)["change_uuid"])["attempts"], 0)

    async def test_concurrent_initializers_cannot_both_commit(self):
        barrier = Barrier(2)

        def attempt(uuid):
            owner = SQLiteEventStore(self.path)
            owner.open()
            try:
                barrier.wait(timeout=5)
                with owner.transaction():
                    owner.record_authority_change({**change(), "change_uuid": uuid})
                return "committed"
            except (StoreError, SyncContractError):
                return "conflict"
            finally:
                owner.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(attempt, change(i)["change_uuid"]) for i in (0, 1)]
            self.assertCountEqual([future.result(timeout=10) for future in futures], ["committed", "conflict"])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM control_authority_changes").fetchone()[0], 1)
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])


class AuthorityMigrationTests(unittest.TestCase):
    def test_v8_upgrade_preserves_original_columns_and_never_backfills_authority(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "edge.sqlite3"
            with closing(sqlite3.connect(path)) as db, db:
                for version in range(1, 9):
                    db.executescript(_MIGRATIONS[version])
                    db.execute("INSERT INTO edge_schema_versions VALUES (?, ?)", (version, NOW))
                db.execute("INSERT INTO command_inbox VALUES ('old', 'unchanged', '{}', 'expired', '{}', ?, ?, 'external', 'fan')", (NOW, NOW))
                before = db.execute("SELECT * FROM command_inbox").fetchall()
            store = SQLiteEventStore(path)
            store.open()
            try:
                self.assertEqual(store.schema_version, SCHEMA_VERSION)
                with closing(sqlite3.connect(path)) as db, db:
                    self.assertEqual(db.execute("SELECT * FROM command_inbox").fetchall(), before)
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM control_authority_changes").fetchone()[0], 0)
                    self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertTrue(store.integrity_check())
            finally:
                store.close()

    def test_failed_v9_migration_restores_v8_inbox_and_version(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "edge.sqlite3"
            with closing(sqlite3.connect(path)) as db, db:
                for version in range(1, 9):
                    db.executescript(_MIGRATIONS[version])
                    db.execute("INSERT INTO edge_schema_versions VALUES (?, ?)", (version, NOW))
            store = SQLiteEventStore(path)
            with patch.dict(_MIGRATIONS, {9: _MIGRATIONS[9] + "SELECT missing_synthetic_function();"}):
                with self.assertRaises(StoreError):
                    store.open()
            with closing(sqlite3.connect(path)) as db, db:
                self.assertEqual(db.execute("SELECT MAX(version) FROM edge_schema_versions").fetchone()[0], 8)
                self.assertIsNotNone(db.execute("SELECT name FROM sqlite_master WHERE name='command_inbox'").fetchone())
                self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='control_authority_changes'").fetchone())
            store.open()
            store.close()
