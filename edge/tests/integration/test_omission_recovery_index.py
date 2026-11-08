"""The explicit v13->v14 upgrade indexes recovery without rewriting history."""
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import _MIGRATIONS
from hydrobox_edge.domain.errors import StoreError


class OmissionRecoveryIndexTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'edge.sqlite3'
        self.store = SQLiteEventStore(self.path)
        with patch('hydrobox_edge.adapters.sqlite.event_store.SCHEMA_VERSION', 13):
            self.store.open()
        with self.store.transaction():
            for number in range(1000):
                self.store.append_journal('telemetry.sample', {'fixture': number})
            self.store.append_journal('automations.occurrence_omitted', {}, aggregate_id='synthetic-occurrence')
            self.store.enqueue_outbox('health', {'original': True}, 'synthetic-health')
        self.store.close()

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def snapshot(self):
        with sqlite3.connect(self.path) as db:
            tables = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name!='edge_schema_versions' ORDER BY name")]
            return {table: db.execute('SELECT * FROM "' + table + '" ORDER BY rowid').fetchall() for table in tables}

    def test_upgrade_preserves_every_domain_row_and_uses_index_in_recovery_plan(self):
        before = self.snapshot()
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.assertEqual(self.snapshot(), before)
        traced = []
        self.store._connection.set_trace_callback(traced.append)
        try:
            self.assertEqual(list(self.store.unpublished_automation_omissions(1)), ['synthetic-occurrence'])
        finally:
            self.store._connection.set_trace_callback(None)
        actual_query = next(sql for sql in traced if sql.startswith('SELECT j.aggregate_id'))
        plan = self.store._execute('EXPLAIN QUERY PLAN ' + actual_query).fetchall()
        self.assertTrue(any('idx_journal_type_id' in row['detail'] for row in plan), [dict(row) for row in plan])
        self.store.close()
        self.store.open()
        self.assertEqual(self.snapshot(), before)

    def test_index_failure_rolls_back_schema_and_version_without_touching_rows(self):
        before = self.snapshot()
        with patch.dict(_MIGRATIONS, {14: _MIGRATIONS[14] + 'INSERT INTO nonexistent_fixture VALUES(1);'}):
            with self.assertRaises(StoreError):
                self.store.open()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('SELECT MAX(version) FROM edge_schema_versions').fetchone()[0], 13)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='idx_journal_type_id'").fetchone())
        self.assertEqual(self.snapshot(), before)
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)

    def test_recovery_limits_are_strict_and_existing_outbox_identity_is_not_selected_again(self):
        self.store.open()
        for invalid in (0, -1, True, 1.0, 1001):
            with self.subTest(limit=invalid), self.assertRaises(ValueError):
                list(self.store.unpublished_automation_omissions(invalid))
        with self.store.transaction():
            self.store.enqueue_outbox('automation_omission', {}, 'automation-omission:synthetic-occurrence')
        self.assertEqual(list(self.store.unpublished_automation_omissions(1)), [])

    def test_policy_recovery_reuses_index_and_keeps_existing_terminal_identity(self):
        self.store.open()
        for invalid in (0, -1, True, 1.0, 1001):
            with self.subTest(limit=invalid), self.assertRaises(ValueError):
                list(self.store.unpublished_automation_policy_skips(invalid))
        with self.store.transaction():
            self.store.append_journal('automations.policy_skipped', {}, aggregate_id='synthetic-policy')
        traced = []
        self.store._connection.set_trace_callback(traced.append)
        try:
            self.assertEqual(list(self.store.unpublished_automation_policy_skips(1)), ['synthetic-policy'])
        finally:
            self.store._connection.set_trace_callback(None)
        query = next(sql for sql in traced if sql.startswith('SELECT j.aggregate_id'))
        plan = self.store._execute('EXPLAIN QUERY PLAN ' + query).fetchall()
        self.assertTrue(any('idx_journal_type_id' in row['detail'] for row in plan))
        with self.store.transaction():
            identifier = self.store.enqueue_outbox('automation_policy_omission', {}, 'automation-omission:synthetic-policy')
        self.store._execute("UPDATE outbox SET status='sent',receipt_status='rejected' WHERE id=?", (identifier,))
        self.store.close()
        self.store.open()
        self.assertEqual(list(self.store.unpublished_automation_policy_skips(1)), [])
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
