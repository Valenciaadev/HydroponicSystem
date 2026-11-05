from copy import deepcopy
import json
import sqlite3
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.simulation import FakeCentralApi, FakeClock
from hydrobox_edge.application.automation_conflicts import original_conflict_omission
from hydrobox_edge.application.automation_planner import AutomationPlanner
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain import automation_omission_v2 as omission
from hydrobox_edge.domain.errors import StoreError, TransientAdapterError
from . import test_automation_feed as feed
from . import test_calendar_duration_conflict as conflicts


class CalendarConflictSyncTests(feed.StoreFixture, unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        super().setUp()
        self.definitions = [conflicts.timed(1, 30), conflicts.timed(2, 60), conflicts.timed(3, 30)]
        self.store.replace_automations(self.definitions, updated_at=conflicts.DUE,
            revision='a' * 64, expected_revision=None)
        self.planner = AutomationPlanner(store=self.store)
        self.clock = FakeClock(conflicts.NOW)

    async def asyncSetUp(self):
        self.api = FakeCentralApi()
        await self.api.connect()

    async def asyncTearDown(self):
        await self.api.close()

    def resolve(self):
        return self.planner.resolve_duration_conflict(**conflicts.SCOPE, now=self.clock.now_utc())

    def sync(self):
        return SyncCoordinator(store=self.store, central_api=self.api, clock=self.clock, jitter_ratio=0,
            mapper=SyncV1EventMapper(store=self.store, site_key=conflicts.SCOPE['site_key'],
                                     device_key=conflicts.SCOPE['device_key']))

    def original(self, identifier):
        return original_conflict_omission(self.store, identifier, site_key=conflicts.SCOPE['site_key'],
            device_key=conflicts.SCOPE['device_key'])

    def snapshot(self):
        return conflicts.CalendarDurationConflictTests.snapshot(self)

    async def test_atomic_original_outbox_uses_flat_payload2_facts_without_commands_or_authority(self):
        group = self.resolve()
        items = list(self.store.pending_outbox(100))
        self.assertEqual(len(items), 3)
        for item in items:
            payload = item['payload']
            self.assertEqual(item['topic'], omission.OUTBOX_TOPIC)
            with sqlite3.connect(self.path) as db:
                self.assertIsNone(db.execute('SELECT command_uuid FROM outbox WHERE id=?', (item['id'],)).fetchone()[0])
            self.assertEqual(payload, self.original(payload['execution_uuid']))
            self.assertNotIn('winner_command_uuid', payload)
            self.assertNotIn('occurrences', payload)
            expected = min(peer['execution_uuid'] for peer in group['occurrences']
                           if peer['duration_seconds'] != payload['duration_seconds'])
            self.assertEqual(payload['witness']['execution_uuid'], expected)
        await self.sync().flush_once()
        batch = self.api.ingest_calls[0]
        self.assertEqual(batch['payload_version'], 2)
        self.assertTrue(all(event['payload_version'] == 2 and event['correlation_uuid'] is None
                            and event['occurred_at'] == group['decided_at'] for event in batch['events']))
        self.assertEqual(self.api.authority_calls, [])
        self.assertEqual(self.api.registration_calls, [])
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})

    async def test_mixed_originals_keep_opposite_type_witness_and_no_invented_duration_after_restart(self):
        on = conflicts.timed(4, 30)
        on['action'] = {'actuator_key': 'fan', 'action_key': 'set_state', 'target_state': 1}
        self.store.replace_automations([*self.definitions, on], updated_at=conflicts.DUE,
            revision='b' * 64, expected_revision='a' * 64)
        group = self.resolve()
        self.assertEqual(group['reason'], 'activation_conflict')
        mapper = SyncV1EventMapper(store=self.store, site_key=conflicts.SCOPE['site_key'],
                                  device_key=conflicts.SCOPE['device_key'])
        expected = deepcopy(mapper.pending_batch().batch)
        for event in expected['events']:
            body = event['payload']
            self.assertEqual(('duration_seconds' in body), ('target_state' in body['witness']))
            self.assertEqual(('target_state' in body), ('duration_seconds' in body['witness']))
            if 'target_state' in body:
                self.assertEqual(body['target_state'], 1)
                self.assertNotIn('duration_seconds', body)
            self.assertIsNone(event['correlation_uuid'])
        self.store.close()
        self.store.open()
        self.store.replace_automations([], updated_at=conflicts.DUE, revision='c' * 64, expected_revision='b' * 64)
        self.clock.advance_ms(120000)
        await self.sync().flush_once()
        self.assertEqual(self.api.ingest_calls[-1], expected)
        self.assertEqual(self.store.automation_duration_conflict(**conflicts.SCOPE), group)
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})

    async def test_last_outbox_failure_rolls_back_every_cursor_member_and_resolution(self):
        before = self.snapshot()
        enqueue = self.store.enqueue_outbox
        calls = []
        def fail(topic, payload, key):
            result = enqueue(topic, payload, key)
            calls.append(key)
            if len(calls) == 3:
                raise StoreError('synthetic final outbox failure')
            return result
        with patch.object(self.store, 'enqueue_outbox', side_effect=fail), self.assertRaises(StoreError):
            self.resolve()
        self.assertEqual(len(calls), 3)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.api.ingest_calls, [])

    async def test_response_loss_and_restart_repeat_only_identical_history_after_catalog_changes(self):
        original = self.resolve()
        sync = self.sync()
        ingest = self.api.ingest_events
        async def lose_response(batch):
            await ingest(batch)
            raise TransientAdapterError('synthetic response loss')
        with patch.object(self.api, 'ingest_events', side_effect=lose_response), self.assertRaises(TransientAdapterError):
            await sync.flush_once()
        first = deepcopy(self.api.ingest_calls[-1])
        self.store.close()
        self.store.open()
        self.store.replace_automations([], updated_at=conflicts.DUE, revision='b' * 64, expected_revision='a' * 64)
        self.clock.advance_ms(120000)
        self.api.next_ingest_receipts = [{'event_uuid': event['event_uuid'], 'status': 'duplicate',
            'received_at': event['occurred_at'], 'error': None} for event in first['events']]
        await sync.flush_once()
        self.assertEqual(self.api.ingest_calls[-1], first)
        self.assertEqual(self.store.automation_duration_conflict(**conflicts.SCOPE), original)
        self.assertEqual(list(self.store.pending_outbox(100)), [])
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})

    async def test_pre_upgrade_resolution_recovers_in_bounded_flushes_without_new_clock_or_winner(self):
        with patch('hydrobox_edge.application.automation_conflicts.enqueue_original_conflict'):
            original = self.resolve()
        self.assertEqual(len(list(self.store.unpublished_automation_duration_conflicts(1))), 1)
        self.store.close()
        self.store.open()
        self.clock.advance_ms(120000)
        sync = self.sync()
        for _ in range(3):
            await sync.flush_once(limit=1)
        self.assertEqual(len(self.api.ingest_calls), 3)
        self.assertTrue(all(len(batch['events']) == 1 for batch in self.api.ingest_calls))
        self.assertTrue(all(batch['events'][0]['occurred_at'] == original['decided_at'] for batch in self.api.ingest_calls))
        self.assertEqual(list(self.store.unpublished_automation_duration_conflicts(100)), [])
        await sync.flush_once()
        self.assertEqual(len(self.api.ingest_calls), 3)
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})

    async def test_changed_outbox_or_scope_cannot_publish_a_reinterpreted_resolution(self):
        self.resolve()
        item = list(self.store.pending_outbox(100))[0]
        before = self.snapshot()
        with self.assertRaises(StoreError):
            original_conflict_omission(self.store, item['payload']['execution_uuid'],
                site_key='other-site', device_key=conflicts.SCOPE['device_key'])
        self.assertEqual(self.snapshot(), before)
        changed = {**item['payload'], 'definition_hash': 'f' * 64}
        with sqlite3.connect(self.path) as db:
            db.execute('UPDATE outbox SET payload_json=? WHERE id=?', (json.dumps(changed), item['id']))
        with self.assertRaises(StoreError):
            await self.sync().flush_once()
        self.assertEqual(self.api.ingest_calls, [])

    async def test_permanent_receipts_do_not_reenqueue_conflicts_or_hide_legacy_health(self):
        self.resolve()
        mapper = SyncV1EventMapper(store=self.store, site_key=conflicts.SCOPE['site_key'],
                                  device_key=conflicts.SCOPE['device_key'])
        mapped = mapper.pending_batch()
        self.api.next_ingest_receipts = [{'event_uuid': event['event_uuid'], 'status': 'rejected',
            'received_at': event['occurred_at'], 'error': {'code': 'sync.projection_conflict', 'message': 'synthetic'}}
            for event in mapped.batch['events']]
        sync = self.sync()
        await sync.flush_once()
        self.assertEqual(list(self.store.unpublished_automation_duration_conflicts(100)), [])
        self.assertEqual(list(self.store.pending_outbox(100)), [])
        for identifier in mapped.item_ids:
            self.assertEqual(self.store.outbox_record(identifier)['receipt_status'], 'rejected')
        self.clock.advance_ms(120000)
        await sync.flush_once()
        self.assertEqual(len(self.api.ingest_calls), 1)
        stamp = self.clock.now_utc().isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        self.store.enqueue_outbox('health', {'status': 'ready', 'observed_at': stamp,
            'components': [{'component_key': 'remote_api', 'state': 'online', 'detail_code': 'ONLINE', 'updated_at': stamp}]},
            'health-after-conflict')
        await sync.flush_once()
        self.assertEqual(self.api.ingest_calls[-1]['payload_version'], 1)
        self.assertEqual(self.api.ingest_calls[-1]['events'][0]['event_type'], 'device.health_reported')
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})
