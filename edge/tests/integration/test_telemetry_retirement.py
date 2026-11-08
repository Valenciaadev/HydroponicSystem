"""Atomic retention of confirmed volume, never commands or live proof."""

import asyncio
import unittest
from unittest.mock import patch

from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.application.telemetry_coordinator import TelemetryCoordinator
from hydrobox_edge.application.telemetry_retention import plan_telemetry_retention, retire_telemetry_retention_page
from hydrobox_edge.domain.errors import StoreError
from tests.integration.test_telemetry_coordinator import sample, BOOT_ID
from tests.integration.test_telemetry_retention import TelemetryRetentionFixture, SCOPE, NOW


class TelemetryRetirementTests(TelemetryRetentionFixture, unittest.IsolatedAsyncioTestCase):
    def retire(self, **options):
        return retire_telemetry_retention_page(self.store, **SCOPE, now=options.pop('now', NOW), **options)

    def dump(self):
        return '\n'.join(self.store._connection.iterdump())

    async def ready(self):
        await self.batch(1)
        await self.batch(2, confirm=False)

    async def test_retires_only_confirmed_old_group_and_keeps_marker_pending_and_other_facts(self):
        await self.ready()
        health = self.store.enqueue_outbox('health', {'fixture': True}, 'fixture-health')
        self.store.append_journal('fixture.keep', {'original': True}, aggregate_id=f'{BOOT_ID}:1')
        self.store.append_journal('telemetry.batch_gap', {'original': True}, aggregate_id=BOOT_ID)
        pending = list(self.store.pending_outbox(20))
        marker = self.store._execute('SELECT * FROM telemetry_batches WHERE batch_seq=1').fetchone()
        maximum_id = self.store._execute('SELECT MAX(id) FROM outbox').fetchone()[0]
        result = self.retire()
        self.assertEqual((result.samples_removed, result.outbox_removed, result.journal_removed), (6, 7, 7))
        self.assertEqual([item.reason for item in result.page.assessments], ['retired_payload', 'not_confirmed'])
        self.assertEqual(tuple(self.store._execute('SELECT * FROM telemetry_batches WHERE batch_seq=1').fetchone()), tuple(marker))
        self.assertEqual(self.store.telemetry_batch_record(BOOT_ID, 1)['readings'], [])
        self.assertEqual(list(self.store.pending_outbox(20)), pending)
        self.assertIsNotNone(self.store.outbox_record(health))
        self.assertEqual(len(list(self.store.journal_events(event_type='fixture.keep'))), 1)
        self.assertEqual(len(list(self.store.journal_events(event_type='telemetry.batch_gap'))), 1)
        self.assertGreater(self.store.enqueue_outbox('health', {'next': True}, 'fixture-health-next'), maximum_id)
        self.assertTrue(self.store.integrity_check())

    async def test_repeat_and_restart_reject_old_samples_without_new_outbox_or_freshness(self):
        await self.ready()
        self.retire()
        after = self.dump()
        self.assertEqual(self.retire().samples_removed, 0)
        self.assertEqual(self.dump(), after)
        self.store.close()
        self.store.open()
        restarted = TelemetryCoordinator(store=self.store, clock=self.clock)
        for index in range(6):
            result = restarted.handle(sample(1, index))
            self.assertFalse(result.accepted)
            self.assertEqual(result.disposition, 'late')
        self.assertEqual(restarted.freshness_snapshot()['ph']['freshness'], 'never')
        self.assertEqual(self.dump(), after)
        mapped = SyncV1EventMapper(store=self.store, **SCOPE).pending_batch()
        self.assertEqual([event['payload']['batch_seq'] for event in mapped.batch['events']], [2])

    async def test_partial_batch_removes_only_received_samples_and_preserves_closed_status(self):
        await self.batch(1, size=2)
        await self.batch(2, confirm=False)
        result = self.retire()
        self.assertEqual((result.samples_removed, result.outbox_removed, result.journal_removed), (2, 3, 3))
        self.assertEqual(self.store.telemetry_batch_record(BOOT_ID, 1)['status'], 'partial')
        self.assertEqual(self.telemetry.handle(sample(1, 5)).disposition, 'late')

    async def test_new_pin_after_read_only_plan_is_rechecked_inside_writer_transaction(self):
        await self.ready()
        planned = plan_telemetry_retention(self.store, **SCOPE, now=NOW)
        self.assertEqual(planned.assessments[0].reason, 'ready_for_transactional_review')
        # A reference-only legacy fixture, never an executable/physical admission.
        self.store.register_command('fixture-later-pin', {'actor': {'evidence_key': f'telemetry:{BOOT_ID}:1:0'}},
                                    origin='smart_rule')
        before = self.dump()
        result = self.retire()
        self.assertEqual(result.samples_removed, 0)
        self.assertEqual(result.page.assessments[0].reason, 'protected_rule_evidence')
        self.assertEqual(self.dump(), before)

    async def test_write_failure_or_cancellation_rolls_back_outbox_journal_and_samples(self):
        await self.ready()
        before = self.dump()
        execute = self.store._execute
        for error in (StoreError('fixture storage failure'), asyncio.CancelledError()):
            def failing(statement, *args, **kwargs):
                if statement.startswith('DELETE FROM telemetry_samples'):
                    raise error
                return execute(statement, *args, **kwargs)
            with self.subTest(error=type(error).__name__), patch.object(self.store, '_execute', side_effect=failing):
                with self.assertRaises(type(error)):
                    self.retire()
            self.assertEqual(self.dump(), before)
            self.assertFalse(self.store._connection.in_transaction)
        self.assertEqual(self.retire().samples_removed, 6)

    async def test_second_batch_failure_rolls_back_first_batch_too(self):
        await self.batch(1)
        await self.batch(2)
        await self.batch(3, confirm=False)
        before = self.dump()
        execute = self.store._execute
        def failing(statement, parameters=(), **kwargs):
            if statement.startswith('DELETE FROM telemetry_samples') and parameters[1] == 2:
                raise StoreError('fixture second group failure')
            return execute(statement, parameters, **kwargs)
        with patch.object(self.store, '_execute', side_effect=failing), self.assertRaises(StoreError):
            self.retire()
        self.assertEqual(self.dump(), before)

    async def test_latest_readings_alone_are_never_purged(self):
        await self.batch(1)
        before = self.dump()
        self.assertEqual(self.retire().page.assessments[0].reason, 'protected_latest_reading')
        self.assertEqual(self.dump(), before)

    async def test_owner_primitive_rejects_missing_transaction_or_pending_data(self):
        await self.batch(1, confirm=False)
        identifiers = [item['id'] for item in self.store.pending_outbox(10)]
        before = self.dump()
        with self.assertRaisesRegex(StoreError, 'owner transaction'):
            self.store.retire_telemetry_batch_payload(BOOT_ID, 1, expected_outbox_ids=identifiers)
        with self.assertRaisesRegex(StoreError, 'unconfirmed'):
            with self.store.transaction():
                self.store.retire_telemetry_batch_payload(BOOT_ID, 1, expected_outbox_ids=identifiers)
        self.assertEqual(self.dump(), before)

    async def test_foreign_key_reference_is_retained_without_breaking_its_graph(self):
        await self.ready()
        # Synthetic FK-only fixture; not a valid authority declaration or physical permission.
        with self.store.transaction():
            self.store._execute('INSERT INTO control_authority_changes VALUES(?,?,?,?,?,?,?,?,?)',
                ('fixture-authority','fixture-site','fixture-device','fan',None,None,'fixture','{}',self.summary()['id']))
        before = self.dump()
        result = self.retire()
        self.assertEqual(result.samples_removed, 0)
        self.assertEqual(result.page.assessments[0].reason, 'protected_authority_reference')
        self.assertEqual(self.dump(), before)
        self.assertEqual(list(self.store._execute('PRAGMA foreign_key_check')), [])

    async def test_bounds_and_missing_utc_never_change_rows(self):
        await self.ready()
        before = self.dump()
        for limit in (0, -1, True, 1.0, 17):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                self.retire(limit=limit)
        with self.assertRaises(ValueError):
            self.retire(now=None)
        self.assertEqual(self.dump(), before)

    async def test_cleanup_page_skips_large_marker_history_with_bounded_sql_work(self):
        await self.ready()
        with self.store.transaction():
            self.store._connection.executemany('INSERT INTO telemetry_batches VALUES(?,?,?,?,?,?,?,?)',
                (('0000000000000000', index, 'fixture', 6, 'partial',
                  '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')
                 for index in range(10000)))
        instructions = 0
        def progress():
            nonlocal instructions
            instructions += 1
            return int(instructions > 5000)
        self.store._connection.set_progress_handler(progress, 1)
        try:
            page = self.store.telemetry_retention_page(limit=1, payload_only=True)
        finally:
            self.store._connection.set_progress_handler(None, 0)
        self.assertEqual([(row['boot_id'], row['batch_seq']) for row in page], [(BOOT_ID, 1)])
        self.assertLess(instructions, 5000)
        self.assertEqual(self.retire(limit=1).samples_removed, 6)

    async def test_rejected_or_legacy_receipt_is_never_retired(self):
        await self.ready()
        item = self.store.outbox_record_by_key(f'telemetry:{BOOT_ID}:1:0')
        self.change_receipt(item['id'], status='rejected', error={'code': 'fixture.rejected'})
        before = self.dump()
        self.assertEqual(self.retire().samples_removed, 0)
        self.assertEqual(self.dump(), before)
        self.store._execute('UPDATE outbox SET receipt_status=NULL,receipt_json=NULL WHERE id=?', (item['id'],))
        before = self.dump()
        self.assertEqual(self.retire().samples_removed, 0)
        self.assertEqual(self.dump(), before)
