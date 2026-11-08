"""Index original rule references before planning any telemetry purge."""

from pathlib import Path
import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION, _MIGRATIONS
from hydrobox_edge.domain.errors import StoreError


LEGACY = 'telemetry:fixture-boot:1:0'
CURRENT = 'telemetry:fixture-boot:2:0'
RUNTIME = 'telemetry:fixture-boot:3:0'
INTENT = 'telemetry:fixture-boot:4:0'


class TelemetryEvidenceIndexTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'edge.sqlite3'
        self.store = SQLiteEventStore(self.path)
        self.addCleanup(self.store.close)

    def create_v15(self):
        with patch('hydrobox_edge.adapters.sqlite.event_store.SCHEMA_VERSION', 15):
            self.store.open()
        # Synthetic reference graph, not an executable/registered physical command.
        with self.store.transaction():
            for uuid, payload, origin in (
                ('legacy-rule', {'actor': {'evidence_key': LEGACY}}, 'smart_rule'),
                ('current-rule', {'local_registration': {'actor': {'evidence_key': CURRENT}}}, 'smart_rule'),
                ('unrelated', {'actor': {'evidence_key': INTENT}}, 'external'),
            ):
                self.store._execute(
                    'INSERT INTO command_inbox(command_uuid,payload_hash,payload_json,status,received_at,origin) '
                    'VALUES(?,?,?,?,?,?)', (uuid, 'synthetic-original-hash', json.dumps(payload),
                                             'completed', '2026-10-01T00:00:00Z', origin))
            self.store._execute("INSERT INTO smart_rules_local VALUES('fixture-rule',1,'fixture','{}',1,'fixture-time')")
            self.store._execute("INSERT INTO smart_rule_runtime VALUES('fixture-rule',1,0,?,NULL,'fixture-time')", (RUNTIME,))
            self.store._execute("INSERT INTO smart_rule_intents VALUES('fan',0,'fixture-intent','fixture-rule',1,?,'fixture-time')", (INTENT,))
        self.store.close()

    def snapshot(self):
        with sqlite3.connect(self.path) as db:
            tables = [row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                "AND name!='edge_schema_versions' ORDER BY name")]
            return {table: db.execute('SELECT * FROM "'+table+'" ORDER BY rowid').fetchall() for table in tables}

    def test_fresh_store_accepts_bounded_keys_and_has_empty_pin_result(self):
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.assertEqual(self.store.telemetry_evidence_pins([LEGACY]), ())
        for keys in ([], [LEGACY]*601, ['not-telemetry'], [None]):
            with self.subTest(keys=keys[:2]), self.assertRaises(ValueError):
                self.store.telemetry_evidence_pins(keys)

    def test_upgrade_preserves_every_row_and_pins_legacy_current_runtime_and_intent(self):
        self.create_v15()
        before = self.snapshot()
        self.store.open()
        self.assertEqual(self.snapshot(), before)
        keys = [LEGACY, CURRENT, RUNTIME, INTENT, 'telemetry:fixture-boot:5:0', LEGACY]
        self.assertEqual(self.store.telemetry_evidence_pins(keys), tuple(keys[:4]))
        self.assertTrue(self.store.integrity_check())
        self.store.close()
        self.store.open()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.store.telemetry_evidence_pins(keys), tuple(keys[:4]))

    def test_actual_reference_queries_use_expression_index_and_limit_one(self):
        self.create_v15()
        self.store.open()
        traced = []
        self.store._connection.set_trace_callback(traced.append)
        try:
            self.store.telemetry_evidence_pins([LEGACY, CURRENT])
        finally:
            self.store._connection.set_trace_callback(None)
        queries = [query for query in traced if query.startswith('SELECT 1 FROM command_inbox')]
        self.assertEqual(len(queries), 2)
        for query in queries:
            self.assertTrue(query.endswith('LIMIT 1'))
            plan = [row['detail'] for row in self.store._execute('EXPLAIN QUERY PLAN '+query)]
            self.assertTrue(any('SEARCH' in row and 'idx_command_rule_evidence' in row for row in plan), plan)

    def test_failure_after_index_creation_rolls_back_version_index_and_rows(self):
        self.create_v15()
        before = self.snapshot()
        with patch.dict(_MIGRATIONS, {16: _MIGRATIONS[16]+'INSERT INTO missing_fixture VALUES(1);'}):
            with self.assertRaises(StoreError):
                self.store.open()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('SELECT MAX(version) FROM edge_schema_versions').fetchone()[0], 15)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='idx_command_rule_evidence'").fetchone())
        self.assertEqual(self.snapshot(), before)
        self.store.open()
        self.assertEqual(self.store.telemetry_evidence_pins([LEGACY, CURRENT]), (LEGACY, CURRENT))

    def test_corrupt_original_rule_json_fails_closed_without_committing_upgrade(self):
        self.create_v15()
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE command_inbox SET payload_json='broken-json' WHERE command_uuid='legacy-rule'")
        before = self.snapshot()
        with self.assertRaises(StoreError):
            self.store.open()
        self.assertEqual(self.snapshot(), before)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('SELECT MAX(version) FROM edge_schema_versions').fetchone()[0], 15)

    def test_old_reader_rejects_new_store_and_never_drops_reference_index(self):
        self.store.open()
        self.store.close()
        before = self.path.read_bytes()
        with patch('hydrobox_edge.adapters.sqlite.event_store.SCHEMA_VERSION', 15):
            with self.assertRaisesRegex(StoreError, f'unsupported Edge store schema version {SCHEMA_VERSION}'):
                self.store.open()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertIsNone(self.store._connection)
