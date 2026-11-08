"""Read-only retention inventory against actual telemetry/Sync fixtures."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.simulation import FakeCentralApi, FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.application.telemetry_coordinator import TelemetryCoordinator
from hydrobox_edge.application.telemetry_retention import audit_telemetry_retention, plan_telemetry_retention
from hydrobox_edge.domain.errors import StoreError
from tests.integration.test_telemetry_coordinator import sample, BOOT_ID


CREATED = datetime(2026, 10, 1, tzinfo=timezone.utc)
NOW = datetime(2026, 11, 8, tzinfo=timezone.utc)
SCOPE = {'site_key': 'university-lab', 'device_key': 'edge_main'}
EXPIRED = 'expired_confirmed_requires_pin_review'


class TelemetryRetentionFixture:
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'edge.sqlite3'
        self.store = SQLiteEventStore(self.path)
        self.addCleanup(self.store.close)
        self.store.open()
        self.clock = FakeClock(CREATED)
        self.telemetry = TelemetryCoordinator(store=self.store, clock=self.clock)
        self.api = FakeCentralApi()
        self.addAsyncCleanup(self.api.close)
        await self.api.connect()
        self.sync = SyncCoordinator(store=self.store, central_api=self.api, clock=self.clock,
            mapper=SyncV1EventMapper(store=self.store, **SCOPE))

    async def asyncTearDown(self):
        await self.api.close()
        self.store.close()
        self.directory.cleanup()

    async def batch(self, sequence=1, *, confirm=True, size=6):
        for index in range(size):
            self.telemetry.handle(sample(sequence, index))
        if size < 6:
            self.clock.advance_ms(2000)
            self.telemetry.expire()
        if confirm:
            await self.sync.flush_once()

    def audit(self, **options):
        return audit_telemetry_retention(self.store, **SCOPE, now=options.pop('now', NOW), **options)

    def reason(self, **options):
        return self.audit(**options).assessments[0].reason

    def summary(self, sequence=1):
        return self.store.outbox_record_by_key(f'telemetry-batch:{BOOT_ID}:{sequence}')

    def change_receipt(self, item_id, **fields):
        item = self.store.outbox_record(item_id)
        receipt = {**item['receipt'], **fields}
        self.store._execute('UPDATE outbox SET receipt_status=?,receipt_json=?,terminal_at=? WHERE id=?',
            (receipt['status'], json.dumps(receipt), receipt['received_at'], item_id))


class TelemetryRetentionTests(TelemetryRetentionFixture, unittest.IsolatedAsyncioTestCase):
    async def test_confirmed_complete_inventory_is_read_only_and_survives_restart(self):
        await self.batch()
        before = '\n'.join(self.store._connection.iterdump())
        denied = []
        def authorizer(action, *unused):
            if action in {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE}:
                denied.append(action)
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        self.store._connection.set_authorizer(authorizer)
        try:
            page = self.audit()
            planned = plan_telemetry_retention(self.store, **SCOPE, now=NOW)
        finally:
            # Python 3.10 does not support disabling this callback with None.
            self.store._connection.set_authorizer(lambda *unused: sqlite3.SQLITE_OK)
        self.assertEqual(page.assessments[0].reason, EXPIRED)
        self.assertEqual(page.assessments[0].sample_count, 6)
        self.assertEqual(planned.assessments[0].reason, 'protected_latest_reading')
        self.assertEqual(page.next_after, (BOOT_ID, 1))
        self.assertEqual(denied, [])
        self.assertEqual('\n'.join(self.store._connection.iterdump()), before)
        self.store.close()
        self.store.open()
        self.assertEqual(self.audit(), page)

    async def test_open_and_old_pending_batches_do_not_hide_later_confirmed_page(self):
        self.telemetry.handle(sample(0, 0))
        await self.batch(1, confirm=False)
        first = self.audit(limit=1)
        self.assertEqual(first.assessments[0].reason, 'open')
        second = self.audit(limit=1, after=first.next_after)
        self.assertEqual(second.assessments[0].reason, 'not_confirmed')
        await self.sync.flush_once()
        second = self.audit(limit=1, after=first.next_after)
        self.assertEqual(second.assessments[0].reason, EXPIRED)
        empty = self.audit(limit=1, after=second.next_after)
        self.assertEqual(empty.assessments, ())
        self.assertIsNone(empty.next_after)

    async def test_partial_batch_requires_only_actual_samples_and_keeps_missing_absent(self):
        await self.batch(size=2)
        self.assertEqual(self.reason(), EXPIRED)
        self.assertEqual(self.audit().assessments[0].sample_count, 2)
        self.assertIsNone(self.store.outbox_record_by_key(f'telemetry:{BOOT_ID}:1:2'))

    async def test_exact_thirty_days_and_newer_confirmations_remain(self):
        await self.batch()
        for now, expected in ((CREATED + timedelta(days=30), 'within_retention'),
                              (CREATED + timedelta(days=30, microseconds=1), EXPIRED)):
            with self.subTest(now=now):
                self.assertEqual(self.reason(now=now), expected)
        self.change_receipt(self.summary()['id'], received_at='2026-11-07T00:00:00.000Z')
        self.assertEqual(self.reason(), 'within_retention')

    async def test_original_duplicate_date_is_used_without_local_arrival_inference(self):
        await self.batch()
        for item in self.store._execute('SELECT id FROM outbox').fetchall():
            self.change_receipt(item['id'], status='duplicate')
        self.assertEqual(self.reason(), EXPIRED)

    async def test_sent_legacy_rejected_and_unconfirmed_sample_are_retained(self):
        for status in ('legacy', 'rejected', 'pending'):
            with self.subTest(status=status):
                await self.batch(1)
                identifier = self.store.outbox_record_by_key(f'telemetry:{BOOT_ID}:1:0')['id']
                original = self.store._execute('SELECT * FROM outbox WHERE id=?', (identifier,)).fetchone()
                if status == 'legacy':
                    self.store._execute("UPDATE outbox SET receipt_status=NULL,receipt_json=NULL,terminal_at=NULL WHERE id=?", (identifier,))
                elif status == 'rejected':
                    self.change_receipt(identifier, status='rejected', error={'code': 'synthetic.rejected'})
                else:
                    self.store._execute("UPDATE outbox SET status='pending' WHERE id=?", (identifier,))
                self.assertEqual(self.reason(), 'not_confirmed')
                assignments = ','.join('"'+key+'"=?' for key in original.keys())
                self.store._execute('UPDATE outbox SET '+assignments+' WHERE id=?', (*tuple(original), identifier))

    async def test_wrong_scope_receipt_identity_and_different_terminal_date_fail_closed(self):
        await self.batch()
        other = audit_telemetry_retention(self.store, site_key='other-site', device_key='edge_main', now=NOW)
        self.assertEqual(other.assessments[0].reason, 'inconsistent_confirmation')
        self.store._execute('UPDATE outbox SET terminal_at=? WHERE id=?', ('2026-10-02T00:00:00.000Z', self.summary()['id']))
        self.assertEqual(self.reason(), 'inconsistent_confirmation')

    async def test_remote_acceptance_without_local_commit_stays_pending_until_original_duplicate(self):
        await self.batch(confirm=False)
        with patch.object(self.store, 'record_outbox_receipt', side_effect=StoreError('fixture receipt commit failed')):
            with self.assertRaises(StoreError):
                await self.sync.flush_once()
        self.assertEqual(self.reason(), 'not_confirmed')
        original = self.api.ingest_calls[-1]
        self.api.next_ingest_receipts = [{'event_uuid': event['event_uuid'], 'status': 'duplicate',
            'received_at': event['occurred_at'], 'error': None} for event in original['events']]
        self.store.close()
        self.store.open()
        await self.sync.flush_once()
        self.assertEqual(self.api.ingest_calls[-1], original)
        self.assertEqual(self.reason(), EXPIRED)

    async def test_invalid_receipt_shape_error_and_pre_capture_date_are_retained(self):
        await self.batch()
        identifier = self.summary()['id']
        original = self.summary()['receipt']
        for receipt, expected in (({**original, 'extra': 1}, 'inconsistent_confirmation'),
                                  ({**original, 'error': {'code': 'fixture.error'}}, 'inconsistent_confirmation'),
                                  ({**original, 'received_at': 'broken'}, 'invalid_time'),
                                  ({**original, 'received_at': '2026-09-30T00:00:00Z'}, 'invalid_time')):
            with self.subTest(receipt=receipt):
                self.store._execute('UPDATE outbox SET receipt_json=?,terminal_at=? WHERE id=?',
                    (json.dumps(receipt), receipt['received_at'], identifier))
                self.assertEqual(self.reason(), expected)

    async def test_missing_payload_marker_is_retained_without_reconstructing_data(self):
        await self.batch()
        self.store._execute('DELETE FROM telemetry_samples')
        self.assertEqual(self.reason(), 'no_payload')
        self.assertEqual(list(self.store.pending_sync_outbox(10)), [])

    async def test_future_invalid_or_reversed_times_never_become_candidates(self):
        await self.batch()
        for stamp, expected in (('not-a-time', 'invalid_time'), ('2027-01-01T00:00:00Z', 'within_retention'),
                                ('2026-09-01T00:00:00Z', 'invalid_time')):
            with self.subTest(stamp=stamp):
                self.store._execute('UPDATE telemetry_batches SET closed_at=?', (stamp,))
                self.assertEqual(self.reason(), expected)

    async def test_sample_copy_or_summary_disagreement_is_retained(self):
        await self.batch()
        item = self.store.outbox_record_by_key(f'telemetry:{BOOT_ID}:1:0')
        self.store._execute('UPDATE outbox SET payload_json=? WHERE id=?',
            (json.dumps({**item['payload'], 'value': 999}), item['id']))
        self.assertEqual(self.reason(), 'inconsistent_payload')

    async def test_missing_summary_or_sample_receipt_never_authorizes_removal(self):
        await self.batch()
        item = self.store.outbox_record_by_key(f'telemetry:{BOOT_ID}:1:0')
        self.store._execute('DELETE FROM outbox WHERE id=?', (item['id'],))
        self.assertEqual(self.reason(), 'missing_confirmation')
        self.store._execute('DELETE FROM outbox WHERE id=?', (self.summary()['id'],))
        self.assertEqual(self.reason(), 'missing_confirmation')

    async def test_page_uses_primary_key_and_point_lookup_existing_indexes(self):
        await self.batch()
        traced = []
        self.store._connection.set_trace_callback(traced.append)
        try:
            self.audit(after=(BOOT_ID, 0), limit=1)
        finally:
            self.store._connection.set_trace_callback(None)
        page_sql = next(sql for sql in traced if sql.startswith('SELECT boot_id, batch_seq FROM telemetry_batches'))
        plan = [row['detail'] for row in self.store._execute('EXPLAIN QUERY PLAN '+page_sql)]
        self.assertTrue(any('SEARCH' in row and 'INDEX' in row for row in plan), plan)
        self.assertFalse(any('TEMP B-TREE' in row for row in plan), plan)
        point_sql = [sql for sql in traced if sql.startswith('SELECT id FROM outbox WHERE idempotency_key')]
        self.assertEqual(len(point_sql), 7)
        for query in point_sql:
            point_plan = [row['detail'] for row in self.store._execute('EXPLAIN QUERY PLAN '+query)]
            self.assertTrue(all('SEARCH' in row for row in point_plan), point_plan)

    async def test_invalid_bounds_cursor_and_missing_trusted_time_fail_explicitly(self):
        for limit in (0, -1, True, 1.0, 101):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                self.audit(limit=limit)
        for cursor in (('', 1), (BOOT_ID, True), (BOOT_ID, -1), [BOOT_ID, 1], (BOOT_ID,), (BOOT_ID, 2**32)):
            with self.subTest(cursor=cursor), self.assertRaises(ValueError):
                self.audit(after=cursor)
        for now in (None, 'now', datetime(2026, 11, 8)):
            with self.subTest(now=now), self.assertRaises(ValueError):
                self.audit(now=now)

    async def test_plan_preserves_last_reading_of_every_sensor_including_stale_or_missing(self):
        await self.batch()
        self.assertEqual(plan_telemetry_retention(self.store, **SCOPE, now=NOW).assessments[0].reason,
                         'protected_latest_reading')
        await self.batch(2, size=2, confirm=False)
        self.assertEqual(plan_telemetry_retention(self.store, **SCOPE, now=NOW).assessments[0].reason,
                         'protected_latest_reading')

    async def test_plan_can_advance_past_unconfirmed_new_data_without_discarding_it(self):
        await self.batch()
        await self.batch(2, confirm=False)
        plan = plan_telemetry_retention(self.store, **SCOPE, now=NOW)
        self.assertEqual([item.reason for item in plan.assessments],
                         ['ready_for_transactional_review', 'not_confirmed'])
        self.assertEqual(len(list(self.store.pending_outbox(20))), 7)

    async def test_surviving_rule_command_pins_original_sample_even_after_it_is_terminal(self):
        await self.batch()
        await self.batch(2, confirm=False)
        # Reference-only legacy fixture; no executable intent or serial admission.
        self.store.register_command('fixture-reference', {'actor': {'evidence_key': f'telemetry:{BOOT_ID}:1:0'}},
                                    origin='smart_rule')
        self.store._execute("UPDATE command_inbox SET status='completed' WHERE command_uuid='fixture-reference'")
        self.assertEqual(plan_telemetry_retention(self.store, **SCOPE, now=NOW).assessments[0].reason,
                         'protected_rule_evidence')
        self.store.close()
        self.store.open()
        self.assertEqual(plan_telemetry_retention(self.store, **SCOPE, now=NOW).assessments[0].reason,
                         'protected_rule_evidence')

    async def test_corrupt_hash_and_individual_clock_jump_are_retained(self):
        await self.batch()
        original = self.store._execute('SELECT payload_hash FROM telemetry_samples WHERE sample_index=0').fetchone()[0]
        self.store._execute("UPDATE telemetry_samples SET payload_hash='broken' WHERE sample_index=0")
        self.assertEqual(self.reason(), 'inconsistent_payload')
        self.store._execute('UPDATE telemetry_samples SET payload_hash=?,observed_at=? WHERE sample_index=0',
                            (original, '2027-01-01T00:00:00Z'))
        self.assertEqual(self.reason(), 'invalid_time')
