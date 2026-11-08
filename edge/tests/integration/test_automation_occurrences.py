from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from threading import Barrier
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import _MIGRATIONS
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.errors import ProtocolViolation, StoreError
from .test_automation_feed import GOLDEN, StoreFixture, rule


DUE = "2026-11-04T14:30:00.000000Z"
LATER = "2026-11-04T14:30:01.000000Z"


class AutomationOccurrenceTests(StoreFixture, unittest.TestCase):
    def record(self, definition=None, *, scheduled_for=DUE, recorded_at=DUE):
        definition = definition or rule()
        with self.store.transaction():
            return self.store.record_automation_occurrence(
                definition["rule_uuid"], definition["version"],
                scheduled_for=scheduled_for, recorded_at=recorded_at,
            )

    def test_original_definition_and_identity_survive_edit_pause_and_restart(self):
        self.install([rule()])
        original = self.record()
        changed = rule(version=2)
        changed["action"]["target_state"] = 0
        self.install([changed], "b" * 64)
        self.assertIsNone(self.record(changed, recorded_at=LATER))
        self.install([], "c" * 64)
        self.store.close()
        self.store.open()
        self.assertIsNone(self.record(changed, recorded_at="2026-11-05T14:30:00.000000Z"))
        self.assertEqual(self.store.automation_occurrence(original["execution_uuid"]), original)
        self.assertEqual(original["definition"], rule())
        self.assertEqual(original["snapshot_revision"], "a" * 64)
        self.assertEqual(original["status_key"], "recorded")
        self.assertEqual(len(list(self.store.journal_events(event_type="automations.occurrence_recorded"))), 1)

    def test_distinct_instants_are_distinct_and_duplicate_never_renews_record_time(self):
        self.install([rule()])
        first = self.record()
        self.assertIsNone(self.record(recorded_at=LATER))
        second = self.record(scheduled_for="2026-11-05T14:30:00.000000Z",
                             recorded_at="2026-11-05T14:30:00.000000Z")
        self.assertNotEqual(first["execution_uuid"], second["execution_uuid"])
        self.assertEqual(self.store.automation_occurrence(first["execution_uuid"])["recorded_at"], DUE)
        self.assertIsNone(self.store.automation_occurrence("00000000-0000-4000-8000-000000000000"))

    def test_misfire_exact_boundary_is_recorded_and_one_microsecond_late_is_skipped(self):
        self.install([rule(1), rule(2)])
        boundary = self.record(rule(1), recorded_at="2026-11-04T14:35:00.000000Z")
        missed = self.record(rule(2), recorded_at="2026-11-04T14:35:00.000001Z")
        self.assertEqual(boundary["status_key"], "recorded")
        self.assertEqual(missed["status_key"], "skipped")
        self.store.close()
        self.store.open()
        self.assertIsNone(self.record(rule(2), recorded_at=DUE))
        self.assertEqual(self.store.automation_occurrence(missed["execution_uuid"]), missed)

    def test_all_action_types_are_only_recorded_without_creating_commands_or_outbox(self):
        self.install(GOLDEN)
        for definition, instant in zip(GOLDEN, (DUE, "2026-11-04T12:00:00.000000Z",
                                               "2026-11-04T09:00:00.000000Z")):
            result = self.record(definition, scheduled_for=instant, recorded_at=instant)
            self.assertEqual(result["definition"], definition)
            self.assertEqual(result["status_key"], "recorded")
        self.assertEqual(self.store.operational_metrics()["commands_by_status"], {})
        self.assertEqual(list(self.store.pending_outbox(100)), [])

    def test_owner_transaction_and_current_active_version_are_required(self):
        self.install([rule()])
        with self.assertRaisesRegex(StoreError, "owner transaction"):
            self.store.record_automation_occurrence(rule()["rule_uuid"], 1, scheduled_for=DUE, recorded_at=DUE)
        for candidate in (rule(2), rule(version=2)):
            with self.subTest(candidate=candidate), self.assertRaisesRegex(StoreError, "absent, inactive or changed"):
                self.record(candidate)
        self.install([], "b" * 64)
        with self.assertRaisesRegex(StoreError, "inactive"):
            self.record()
        self.assertIsNone(self.store.automation_occurrence(occurrence_id(rule()["rule_uuid"], DUE)))
        self.assertEqual(list(self.store.journal_events(event_type="automations.occurrence_recorded")), [])

    def test_invalid_time_identity_version_or_future_candidate_never_creates_a_record(self):
        self.install([rule()])
        for instant in ("2026-11-04T14:30:00.000Z", "2026-11-04T14:30:00.000000+00:00",
                        "2026-02-30T14:30:00.000000Z"):
            with self.subTest(instant=instant), self.assertRaises(ProtocolViolation):
                self.record(scheduled_for=instant)
        for candidate in ({**rule(), "rule_uuid": "bad"}, {**rule(), "version": True}):
            with self.subTest(candidate=candidate), self.assertRaises((ProtocolViolation, ValueError)):
                self.record(candidate)
        with self.assertRaisesRegex(StoreError, "future"):
            self.record(recorded_at="2026-11-04T14:29:59.999999Z")
        self.assertEqual(list(self.store.journal_events(event_type="automations.occurrence_recorded")), [])

    def test_owner_rollback_releases_reservation_and_preserves_related_state(self):
        self.install([rule()])
        with self.assertRaisesRegex(RuntimeError, "injected"):
            with self.store.transaction():
                self.store.record_automation_occurrence(rule()["rule_uuid"], 1, scheduled_for=DUE, recorded_at=DUE)
                self.store.set_metadata("synthetic.admission", "incomplete")
                raise RuntimeError("injected before admission")
        self.assertIsNone(self.store.metadata("synthetic.admission"))
        self.assertIsNone(self.store.automation_occurrence(occurrence_id(rule()["rule_uuid"], DUE)))
        self.assertEqual(list(self.store.journal_events(event_type="automations.occurrence_recorded")), [])
        self.assertIsNotNone(self.record())

    def test_failed_journal_insert_rolls_back_occurrence_and_allows_a_later_record(self):
        self.install([rule()])
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TRIGGER synthetic_failure BEFORE INSERT ON journal "
                       "BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END")
        with self.assertRaises(StoreError):
            self.record()
        self.assertIsNone(self.store.automation_occurrence(occurrence_id(rule()["rule_uuid"], DUE)))
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("DROP TRIGGER synthetic_failure")
        self.assertIsNotNone(self.record())

    def test_concurrent_owners_reserve_one_occurrence_on_the_same_sqlite_file(self):
        self.install([rule()])
        ready = Barrier(2)

        def attempt():
            store = SQLiteEventStore(self.path)
            store.open()
            try:
                ready.wait(timeout=5)
                with store.transaction():
                    return store.record_automation_occurrence(rule()["rule_uuid"], 1,
                                                               scheduled_for=DUE, recorded_at=DUE)
            finally:
                store.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(attempt) for _ in range(2)]
            results = [future.result(timeout=10) for future in futures]
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(len(list(self.store.journal_events(event_type="automations.occurrence_recorded"))), 1)

    def test_corruption_never_becomes_a_duplicate_success_or_a_current_definition(self):
        self.install([rule()])
        for column, value in (("definition_json", "{"), ("definition_hash", "0" * 64),
                              ("rule_version", 2), ("snapshot_revision", "z" * 64),
                              ("scheduled_for", LATER), ("status_key", "skipped")):
            with self.subTest(column=column):
                with closing(sqlite3.connect(self.path)) as db, db:
                    db.execute("DELETE FROM automation_occurrences_local")
                original = self.record()
                with closing(sqlite3.connect(self.path)) as db, db:
                    db.execute(f"UPDATE automation_occurrences_local SET {column} = ?", (value,))
                with self.assertRaisesRegex(StoreError, "corrupt"):
                    self.store.automation_occurrence(original["execution_uuid"])
                with self.assertRaisesRegex(StoreError, "corrupt"):
                    self.record()

    def test_v10_upgrade_preserves_snapshot_inbox_outbox_and_journal_and_failed_upgrade_rolls_back(self):
        path = Path(self.directory.name) / "v10.sqlite3"
        definition = rule()
        serialized = json.dumps(definition, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        with closing(sqlite3.connect(path)) as db, db:
            for version in range(1, 11):
                db.executescript(_MIGRATIONS[version])
                db.execute("INSERT INTO edge_schema_versions VALUES (?, ?)", (version, DUE))
            db.execute("INSERT INTO automation_definitions_local VALUES (?, 1, ?, ?, 1, ?)",
                       (definition["rule_uuid"], hashlib.sha256(serialized.encode("ascii")).hexdigest(), serialized, DUE))
            db.execute("INSERT INTO metadata VALUES ('sync.automations.revision.v1', ?)", ("a" * 64,))
            db.execute("INSERT INTO journal(event_type, payload_json, created_at) VALUES ('old', '{}', ?)", (DUE,))
            db.execute("INSERT INTO command_inbox(command_uuid, payload_hash, payload_json, status, received_at) "
                       "VALUES ('old', 'old-hash', '{}', 'expired', ?)", (DUE,))
            db.execute("INSERT INTO outbox(topic, payload_json, idempotency_key, created_at) "
                       "VALUES ('health', '{}', 'old', ?)", (DUE,))
            before = {table: db.execute(f"SELECT * FROM {table}").fetchall() for table in (
                "journal", "command_inbox", "outbox", "automation_definitions_local", "metadata",
            )}
        store = SQLiteEventStore(path)
        try:
            with patch.dict(_MIGRATIONS, {11: _MIGRATIONS[11] + "SELECT synthetic_missing_function();"}):
                with self.assertRaises(StoreError):
                    store.open()
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT MAX(version) FROM edge_schema_versions").fetchone()[0], 10)
                self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='automation_occurrences_local'").fetchone())
            store.open()
            self.assertEqual(store.schema_version, SCHEMA_VERSION)
            self.assertEqual(list(store.automations()), [definition])
            with closing(sqlite3.connect(path)) as db:
                for table, rows in before.items():
                    self.assertEqual(db.execute(f"SELECT * FROM {table}").fetchall(), rows)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM automation_occurrences_local").fetchone()[0], 0)
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
