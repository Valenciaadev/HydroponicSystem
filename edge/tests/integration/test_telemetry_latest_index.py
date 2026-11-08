"""The v14->v15 index preserves history and the actual latest-reading order."""

from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION, _MIGRATIONS
from hydrobox_edge.domain.errors import StoreError
from tests.integration.test_telemetry_coordinator import sample


class TelemetryLatestIndexTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'edge.sqlite3'
        self.store = SQLiteEventStore(self.path)

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def snapshot(self):
        with sqlite3.connect(self.path) as db:
            tables = [row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' AND name!='edge_schema_versions' ORDER BY name"
            )]
            return {table: db.execute('SELECT * FROM "' + table + '" ORDER BY rowid').fetchall()
                    for table in tables}

    def create_v14(self):
        with patch('hydrobox_edge.adapters.sqlite.event_store.SCHEMA_VERSION', 14):
            self.store.open()
        with self.store.transaction():
            # Nonchronological insertion, tied timestamps, boots, sequences and indexes.
            for boot, sequence, index, stamp in (
                ('boot-a', 4, 0, '2026-11-01T10:00:00.000Z'),
                ('boot-b', 1, 0, '2026-11-01T10:00:00.000Z'),
                ('boot-b', 2, 0, '2026-11-01T10:00:00.000Z'),
                ('boot-b', 3, 0, '2026-10-01T10:00:00.000Z'),
                ('boot-b', 2, 5, '2026-11-01T10:00:00.000Z'),
            ):
                payload = sample(sequence, index, boot_id=boot)
                # A sensor changing slot between batches is legal; no duplicate within a batch.
                if index == 5:
                    payload['sensor_key'] = 'orp'
                    payload['unit'] = 'mV'
                self.store.register_telemetry_sample(payload, stamp)
            self.store.append_journal('fixture.original', {'unchanged': True})
            self.store.enqueue_outbox('health', {'ready': True}, 'fixture-health')
        self.store.close()

    def assert_indexed_read(self):
        traced = []
        self.store._connection.set_trace_callback(traced.append)
        try:
            actual = self.store.latest_telemetry('ph')
        finally:
            self.store._connection.set_trace_callback(None)
        query = next(sql for sql in traced if sql.startswith('SELECT boot_id'))
        plan = [row['detail'] for row in self.store._execute('EXPLAIN QUERY PLAN ' + query)]
        self.assertTrue(any('idx_telemetry_sensor_latest' in item for item in plan), plan)
        self.assertFalse(any('TEMP B-TREE' in item or 'SCAN telemetry_samples' in item for item in plan), plan)
        return actual

    def test_fresh_store_indexes_empty_latest_query_and_restart_is_idempotent(self):
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.assertIsNone(self.assert_indexed_read())
        self.store.close()
        self.store.open()
        self.assertIsNone(self.assert_indexed_read())
        self.assertTrue(self.store.integrity_check())

    def test_upgrade_keeps_rows_hashes_tie_order_missing_and_restart(self):
        self.create_v14()
        before = self.snapshot()
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.assertEqual(self.snapshot(), before)
        actual = self.assert_indexed_read()
        self.assertEqual((actual['payload']['boot_id'], actual['payload']['batch_seq'], actual['payload']['index']), ('boot-b', 2, 0))
        self.assertEqual(self.store.latest_telemetry('orp')['payload']['index'], 5)
        self.assertIsNone(self.store.latest_telemetry('absent-sensor'))
        self.assertTrue(self.store.integrity_check())
        self.store.close()
        self.store.open()
        self.assertEqual(self.assert_indexed_read(), actual)
        self.assertEqual(self.snapshot(), before)

    def test_failed_index_migration_rolls_back_and_can_be_retried(self):
        self.create_v14()
        before = self.snapshot()
        with patch.dict(_MIGRATIONS, {15: _MIGRATIONS[15] + 'INSERT INTO missing_fixture VALUES(1);'}):
            with self.assertRaises(StoreError):
                self.store.open()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('SELECT MAX(version) FROM edge_schema_versions').fetchone()[0], 14)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='idx_telemetry_sensor_latest'").fetchone())
        self.assertEqual(self.snapshot(), before)
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.assert_indexed_read()

    def test_old_reader_rejects_new_store_without_mutating_it(self):
        self.store.open()
        self.store.close()
        before = self.path.read_bytes()
        with patch('hydrobox_edge.adapters.sqlite.event_store.SCHEMA_VERSION', 14):
            with self.assertRaisesRegex(StoreError, f'unsupported Edge store schema version {SCHEMA_VERSION}'):
                self.store.open()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertIsNone(self.store._connection)
