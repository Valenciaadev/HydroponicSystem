from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta
import sqlite3
from threading import Barrier
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import _MIGRATIONS
from hydrobox_edge.application.automation_planner import AutomationPlanner
from hydrobox_edge.domain.automation_planning import (
    CalendarClockUnavailable, initialize_cursor, plan_step,
)
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.errors import ProtocolViolation, StoreError
from .test_automation_feed import StoreFixture, rule


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


DUE = utc("2026-11-04T14:30:00.000000Z")
RECEIVED = DUE - timedelta(minutes=1)
KEY = rule()["rule_uuid"]


def stamp(value):
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


class AutomationPlannerTests(StoreFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.planner = AutomationPlanner(store=self.store)

    def prepare(self, definitions=None, *, received=RECEIVED, revision="a" * 64, store=None):
        target = store or self.store
        target.replace_automations(definitions if definitions is not None else [rule()],
                                  updated_at=stamp(received), revision=revision,
                                  expected_revision=target.metadata("sync.automations.revision.v1"))

    def snapshot(self):
        with closing(sqlite3.connect(self.path)) as db:
            return {table: db.execute(f"SELECT * FROM {table}").fetchall() for table in (
                "automation_cursors_local", "automation_occurrences_local", "journal", "metadata",
            )}

    def test_idle_initialization_and_restart_preserve_first_receipt_and_pending_instant(self):
        self.prepare()
        initial = self.planner.plan_one(KEY, now=RECEIVED + timedelta(seconds=1))
        self.assertEqual(initial.status, "idle")
        self.assertEqual(initial.cursor.initialized_at, RECEIVED)
        self.assertEqual(initial.cursor.last_advanced_at, RECEIVED)
        self.assertEqual(initial.cursor.next_due_at, DUE)
        before = self.snapshot()
        self.assertEqual(self.planner.plan_one(KEY, now=RECEIVED + timedelta(seconds=20)).cursor, initial.cursor)
        self.assertEqual(self.snapshot(), before)
        self.store.close()
        self.store.open()
        result = self.planner.plan_one(KEY, now=DUE + timedelta(minutes=2))
        self.assertEqual(result.status, "due")
        self.assertEqual(result.occurrence["status_key"], "recorded")
        self.assertEqual(result.occurrence["scheduled_for"], stamp(DUE))
        self.assertEqual(result.cursor.next_due_at, DUE + timedelta(days=1))
        self.assertEqual(self.store.automation_cursor(KEY), result.cursor)
        before = self.snapshot()
        self.assertEqual(self.planner.plan_one(KEY, now=DUE + timedelta(minutes=3)).status, "idle")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.store.operational_metrics()["commands_by_status"], {})
        self.assertEqual(list(self.store.pending_outbox(100)), [])

    def test_first_late_receipt_daily_starts_tomorrow_and_old_once_is_exhausted(self):
        once = rule(2)
        once["schedule"] = {"schedule_type": "once", "misfire_grace_seconds": 300, "once_at": stamp(DUE)}
        self.prepare([rule(), once], received=DUE + timedelta(minutes=2))
        daily = self.planner.plan_one(KEY, now=DUE + timedelta(minutes=2))
        expired = self.planner.plan_one(once["rule_uuid"], now=DUE + timedelta(minutes=2))
        self.assertEqual(daily.status, "idle")
        self.assertEqual(daily.cursor.next_due_at, DUE + timedelta(days=1))
        self.assertEqual(expired.status, "exhausted")
        self.assertIsNone(expired.cursor.next_due_at)
        self.assertEqual(list(self.store.journal_events(event_type="automations.occurrence_recorded")), [])
        self.assertTrue(list(self.store.automations())[1]["is_enabled"])

    def test_exact_first_once_is_recorded_once_and_exhaustion_survives_restart(self):
        definition = rule()
        definition["schedule"] = {"schedule_type": "once", "misfire_grace_seconds": 300, "once_at": stamp(DUE)}
        self.prepare([definition], received=DUE)
        result = self.planner.plan_one(KEY, now=DUE)
        self.assertEqual(result.status, "due")
        self.assertIsNone(result.cursor.next_due_at)
        before = self.snapshot()
        self.store.close()
        self.store.open()
        self.assertEqual(self.planner.plan_one(KEY, now=DUE + timedelta(seconds=1)).status, "exhausted")
        self.assertEqual(self.snapshot(), before)

    def test_misfire_boundary_and_long_outage_create_one_decision_and_skip_backlog(self):
        self.prepare([rule(1), rule(2), rule(3)])
        boundary = self.planner.plan_one(rule(1)["rule_uuid"], now=DUE + timedelta(seconds=300))
        late = self.planner.plan_one(rule(2)["rule_uuid"], now=DUE + timedelta(seconds=300, microseconds=1))
        far = DUE + timedelta(days=30, hours=1)
        outage = self.planner.plan_one(rule(3)["rule_uuid"], now=far)
        self.assertEqual(boundary.status, "due")
        self.assertEqual(late.status, "skipped")
        self.assertEqual(late.occurrence["status_key"], "skipped")
        self.assertEqual(outage.status, "skipped")
        self.assertEqual(outage.occurrence["scheduled_for"], stamp(DUE))
        self.assertGreater(outage.cursor.next_due_at, far)
        self.assertEqual(len(list(self.store.journal_events(event_type="automations.occurrence_recorded"))), 3)

    def test_cursor_insert_failure_rolls_back_reservation_and_both_journal_events(self):
        self.prepare()
        before = self.snapshot()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TRIGGER synthetic_cursor_failure BEFORE INSERT ON automation_cursors_local "
                       "BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END")
        with self.assertRaises(StoreError):
            self.planner.plan_one(KEY, now=DUE)
        self.assertEqual(self.snapshot(), before)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("DROP TRIGGER synthetic_cursor_failure")
        self.assertEqual(self.planner.plan_one(KEY, now=DUE).status, "due")

    def test_journal_failure_after_cursor_update_rolls_back_the_entire_advance(self):
        self.prepare()
        self.planner.plan_one(KEY, now=RECEIVED)
        before = self.snapshot()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TRIGGER synthetic_cursor_failure BEFORE INSERT ON journal "
                       "WHEN NEW.event_type = 'automations.cursor_advanced' "
                       "BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END")
        with self.assertRaises(StoreError):
            self.planner.plan_one(KEY, now=DUE)
        self.assertEqual(self.snapshot(), before)
        self.assertIsNone(self.store.automation_occurrence(occurrence_id(KEY, stamp(DUE))))

    def test_existing_owner_can_extend_transaction_and_rollback_later_work(self):
        self.prepare()
        before = self.snapshot()
        with self.assertRaisesRegex(RuntimeError, "later admission"):
            with self.store.transaction():
                result = self.planner.plan_in_transaction(KEY, now=DUE)
                self.assertEqual(result.status, "due")
                self.store.set_metadata("synthetic.admission", "incomplete")
                raise RuntimeError("later admission failed")
        self.assertEqual(self.snapshot(), before)
        with self.assertRaisesRegex(StoreError, "owner transaction"):
            self.planner.plan_in_transaction(KEY, now=DUE)

    def test_advancing_without_its_occurrence_or_from_a_stale_cursor_is_rejected(self):
        self.prepare()
        initial = self.planner.plan_one(KEY, now=RECEIVED).cursor
        candidate = plan_step(rule(), initial, now=DUE).cursor
        before = self.snapshot()
        with self.assertRaisesRegex(StoreError, "durable occurrence"), self.store.transaction():
            self.store.save_automation_cursor(candidate, expected=initial)
        self.assertEqual(self.snapshot(), before)
        self.planner.plan_one(KEY, now=DUE)
        before = self.snapshot()
        with self.assertRaisesRegex(StoreError, "changed before saving"), self.store.transaction():
            self.store.save_automation_cursor(candidate, expected=initial)
        self.assertEqual(self.snapshot(), before)

    def test_cursor_versions_are_strict_and_saving_requires_the_owner(self):
        self.prepare()
        initial = initialize_cursor(rule(), received_at=RECEIVED)
        before = self.snapshot()
        with self.assertRaisesRegex(StoreError, "owner transaction"):
            self.store.save_automation_cursor(initial, expected=None)
        for invalid in (True, 1.0):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError), self.store.transaction():
                self.store.save_automation_cursor(replace(initial, rule_version=invalid), expected=None)
        self.assertEqual(self.snapshot(), before)

    def test_edit_pause_resume_revalidate_version_and_preserve_old_occurrence(self):
        self.prepare()
        first = self.planner.plan_one(KEY, now=DUE)
        original = deepcopy(first.occurrence)
        edited = rule(version=2)
        edited["action"]["target_state"] = 0
        self.prepare([edited], received=DUE + timedelta(minutes=2), revision="b" * 64)
        before = self.snapshot()
        with self.assertRaises(StoreError), self.store.transaction():
            self.store.save_automation_cursor(first.cursor, expected=first.cursor)
        self.assertEqual(self.snapshot(), before)
        fresh = self.planner.plan_one(KEY, now=DUE + timedelta(minutes=2))
        self.assertEqual(fresh.status, "idle")
        self.assertEqual(fresh.cursor.rule_version, 2)
        self.assertEqual(fresh.cursor.initialized_at, DUE + timedelta(minutes=2))
        self.assertEqual(self.store.automation_occurrence(original["execution_uuid"]), original)
        self.prepare([], received=DUE + timedelta(minutes=3), revision="c" * 64)
        before = self.snapshot()
        self.assertEqual(self.planner.plan_one(KEY, now=DUE + timedelta(minutes=3)).status, "inactive")
        with self.assertRaisesRegex(StoreError, "inactive"), self.store.transaction():
            self.store.save_automation_cursor(fresh.cursor, expected=fresh.cursor)
        self.assertEqual(self.snapshot(), before)
        self.prepare([rule(version=3)], received=DUE + timedelta(minutes=4), revision="d" * 64)
        self.assertEqual(self.planner.plan_one(KEY, now=DUE + timedelta(minutes=4)).cursor.rule_version, 3)

    def test_clock_regression_is_not_hidden_by_a_new_version_and_other_rules_can_progress(self):
        second = rule(2)
        second["action"]["actuator_key"] = "water_pump"
        self.prepare([rule(), second])
        self.planner.plan_one(KEY, now=DUE)
        self.prepare([rule(version=2), second], received=DUE + timedelta(seconds=1), revision="b" * 64)
        before = self.snapshot()
        with self.assertRaises(CalendarClockUnavailable):
            self.planner.plan_one(KEY, now=DUE - timedelta(microseconds=1))
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.planner.plan_one(second["rule_uuid"], now=DUE - timedelta(microseconds=1)).status, "idle")

    def test_two_concurrent_owners_create_one_occurrence_and_one_advance(self):
        self.prepare()
        ready = Barrier(2)

        def attempt():
            store = SQLiteEventStore(self.path)
            store.open()
            try:
                ready.wait(timeout=5)
                return AutomationPlanner(store=store).plan_one(KEY, now=DUE).status
            finally:
                store.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(attempt) for _ in range(2)]
            self.assertCountEqual([future.result(timeout=10) for future in futures], ["due", "idle"])
        self.assertEqual(len(list(self.store.journal_events(event_type="automations.occurrence_recorded"))), 1)
        self.assertEqual(self.store.automation_cursor(KEY).next_due_at, DUE + timedelta(days=1))

    def test_cursor_corruption_is_never_replaced_as_if_it_were_missing(self):
        self.prepare()
        for column, value in (("definition_hash", "b" * 64), ("rule_version", 99),
                              ("next_due_at", stamp(DUE + timedelta(seconds=1))),
                              ("next_due_at", None), ("initialized_at", "invalid")):
            with self.subTest(column=column, value=value):
                with closing(sqlite3.connect(self.path)) as db, db:
                    db.execute("DELETE FROM automation_cursors_local")
                self.planner.plan_one(KEY, now=RECEIVED)
                with closing(sqlite3.connect(self.path)) as db, db:
                    db.execute(f"UPDATE automation_cursors_local SET {column} = ?", (value,))
                before = self.snapshot()
                with self.assertRaises((StoreError, ProtocolViolation)):
                    self.planner.plan_one(KEY, now=DUE)
                self.assertEqual(self.snapshot(), before)

    def test_v11_upgrade_and_failed_migration_preserve_old_records_and_reconcile_duplicate(self):
        path = self.path.parent / "old-v11.sqlite3"
        legacy = SQLiteEventStore(path)
        with patch("hydrobox_edge.adapters.sqlite.event_store.SCHEMA_VERSION", 11):
            legacy.open()
            self.prepare(store=legacy)
            with legacy.transaction():
                original = legacy.record_automation_occurrence(KEY, 1, scheduled_for=stamp(DUE), recorded_at=stamp(DUE))
            legacy.enqueue_outbox("health", {"ready": False}, "old-health")
            legacy.close()
        with closing(sqlite3.connect(path)) as db:
            before = {table: db.execute(f"SELECT * FROM {table}").fetchall() for table in (
                "automation_occurrences_local", "automation_definitions_local", "journal", "outbox", "metadata",
            )}
        upgraded = SQLiteEventStore(path)
        try:
            with patch.dict(_MIGRATIONS, {12: _MIGRATIONS[12] + "SELECT synthetic_missing_function();"}):
                with self.assertRaises(StoreError):
                    upgraded.open()
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT MAX(version) FROM edge_schema_versions").fetchone()[0], 11)
                self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='automation_cursors_local'").fetchone())
            upgraded.open()
            self.assertEqual(upgraded.schema_version, SCHEMA_VERSION)
            self.assertIsNone(upgraded.automation_cursor(KEY))
            with closing(sqlite3.connect(path)) as db:
                for table, rows in before.items():
                    self.assertEqual(db.execute(f"SELECT * FROM {table}").fetchall(), rows)
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            result = AutomationPlanner(store=upgraded).plan_one(KEY, now=DUE)
            self.assertEqual(result.status, "duplicate")
            self.assertIsNone(result.occurrence)
            self.assertEqual(upgraded.automation_occurrence(original["execution_uuid"]), original)
            self.assertEqual(result.cursor.next_due_at, DUE + timedelta(days=1))
            self.assertEqual(len(list(upgraded.journal_events(event_type="automations.occurrence_recorded"))), 1)
        finally:
            upgraded.close()


if __name__ == "__main__":
    unittest.main()
