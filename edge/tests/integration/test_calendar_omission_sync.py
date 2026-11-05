"""Omission publication through the existing owner/outbox/Sync, simulated I/O only."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.simulation import FakeCentralApi
from hydrobox_edge.application.automation_omissions import original_omission
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain.automation_omission import omission_key, OUTBOX_TOPIC
from hydrobox_edge.domain.errors import PermanentAdapterError, StoreError, TransientAdapterError
from . import test_calendar_state_group as group


class CalendarOmissionSyncTests(unittest.IsolatedAsyncioTestCase):
    coordinator_for = group.CalendarStateGroupTests.coordinator_for
    frames = group.CalendarStateGroupTests.frames
    submit = group.CalendarStateGroupTests.submit
    install_off = group.CalendarStateGroupTests.install_off
    submit_off = group.CalendarStateGroupTests.submit_off

    async def asyncSetUp(self):
        await group.CalendarStateGroupTests.asyncSetUp(self)
        self.api = FakeCentralApi()
        await self.api.connect()

    async def asyncTearDown(self):
        await self.api.close()
        await group.CalendarStateGroupTests.asyncTearDown(self)

    def sync(self):
        return SyncCoordinator(store=self.store, central_api=self.api, clock=self.clock, jitter_ratio=0,
            mapper=SyncV1EventMapper(store=self.store, site_key=self.initial['site_key'], device_key=self.initial['device_key']))

    def original(self, **kwargs):
        return original_omission(self.store, self.execution_uuid, site_key=self.initial['site_key'],
                                 device_key=self.initial['device_key'], **kwargs)

    def omission_item(self):
        return next(item for item in self.store.pending_outbox(100) if item['topic'] == OUTBOX_TOPIC)

    async def prepare(self):
        self.install_off()
        await self.submit_off()
        return deepcopy(self.original())

    def health(self, key):
        now = self.clock.now_utc().isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        return self.store.enqueue_outbox('health', {'status': 'ready', 'observed_at': now,
            'components': [{'component_key': 'remote_api', 'state': 'online', 'detail_code': 'ONLINE', 'updated_at': now}]}, key)

    async def test_atomic_original_outbox_waits_for_authority_and_winner_receipts(self):
        original = await self.prepare()
        item = self.omission_item()
        self.assertEqual(item['payload'], original)
        self.assertEqual(item['idempotency_key'], omission_key(self.execution_uuid))
        self.assertEqual(list(self.store.pending_sync_outbox(1)), [])
        sync = self.sync()
        await sync.flush_once()
        self.assertEqual(len(self.api.authority_calls), 1)
        self.assertEqual(self.api.registration_calls, [])
        self.assertEqual(self.api.ingest_calls, [])
        await sync.flush_once()
        self.assertEqual(len(self.api.registration_calls), 1)
        batch = self.api.ingest_calls[0]
        self.assertEqual(batch['payload_version'], 2)
        self.assertEqual(batch['events'][0]['payload'], original)
        self.assertEqual(batch['events'][0]['occurred_at'], original['decided_at'])
        self.assertEqual(self.store.outbox_record(item['id'])['status'], 'sent')
        self.assertEqual(len(self.frames()), 1)
        self.assertIsNone(self.store.command_record(self.uuid))

    async def test_waiting_or_rejected_winner_does_not_hide_unrelated_health(self):
        await self.prepare()
        first = self.health('health:omission:pending')
        self.assertEqual([item['id'] for item in self.store.pending_sync_outbox(1)], [first])
        sync = self.sync()
        await sync.flush_once()
        self.assertEqual(self.store.outbox_record(first)['status'], 'sent')
        self.api.fail_next_registration = PermanentAdapterError('synthetic rejected winner')
        second = self.health('health:omission:rejected')
        await sync.flush_once()
        self.assertEqual(self.store.outbox_record(second)['status'], 'sent')
        self.assertEqual(self.store.local_command_registration(self.off_uuid)['receipt_status'], 'rejected')
        self.assertEqual(self.store.outbox_record(self.omission_item()['id'])['status'], 'pending')
        self.assertTrue(all(batch['payload_version'] == 1 for batch in self.api.ingest_calls))
        self.assertEqual(len(self.frames()), 1)

    async def test_lost_response_reuses_original_batch_and_never_repeats_physical_io(self):
        original = await self.prepare()
        item = self.omission_item()
        sync = self.sync()
        await sync.flush_once()
        ingest = self.api.ingest_events
        async def lose_response(batch):
            await ingest(batch)
            raise TransientAdapterError('synthetic lost response')
        with patch.object(self.api, 'ingest_events', side_effect=lose_response), self.assertRaises(TransientAdapterError):
            await sync.flush_once()
        first = deepcopy(self.api.ingest_calls[-1])
        self.assertEqual(self.store.outbox_record(item['id'])['status'], 'pending')
        self.store.close()
        self.store.open()
        self.clock.advance_ms(120_000)
        event = first['events'][0]
        self.api.next_ingest_receipts = [{'event_uuid': event['event_uuid'], 'status': 'duplicate',
            'received_at': event['occurred_at'], 'error': None}]
        await sync.flush_once()
        self.assertEqual(self.api.ingest_calls[-1], first)
        self.assertEqual(self.store.outbox_record(item['id'])['payload'], original)
        self.assertEqual(self.store.outbox_record(item['id'])['receipt_status'], 'duplicate')
        self.assertEqual(len(self.frames()), 1)

    async def test_recovery_enqueues_pre_upgrade_journal_once_with_original_time(self):
        self.install_off()
        with patch('hydrobox_edge.application.command_coordinator.enqueue_original_omission'):
            await self.submit_off()
        original = deepcopy(self.original())
        self.assertEqual(list(self.store.unpublished_automation_omissions(1)), [self.execution_uuid])
        self.store.replace_automations([self.definition], updated_at=self.due,
                                      revision='c' * 64, expected_revision='b' * 64)
        self.store.close()
        self.store.open()
        self.clock.advance_ms(120_000)
        sync = self.sync()
        await sync.flush_once()
        self.assertEqual(self.omission_item()['payload'], original)
        self.assertEqual(list(self.store.unpublished_automation_omissions(1)), [])
        await sync.flush_once()
        self.assertEqual(self.api.ingest_calls[0]['events'][0]['payload'], original)
        self.assertEqual(len(self.frames()), 1)

    async def test_outbox_failure_rolls_back_winner_omission_and_cursors_before_io(self):
        self.install_off()
        enqueue = self.store.enqueue_outbox
        def fail(topic, payload, key):
            result = enqueue(topic, payload, key)
            if topic == OUTBOX_TOPIC:
                raise StoreError('synthetic omission disk failure')
            return result
        with patch.object(self.store, 'enqueue_outbox', side_effect=fail), self.assertRaises(StoreError):
            await self.submit_off()
        self.assertEqual(self.frames(), [])
        self.assertIsNone(self.store.command_record(self.off_uuid))
        self.assertIsNone(self.store.automation_omission(self.execution_uuid))
        self.assertIsNone(self.store.automation_cursor(self.definition['rule_uuid']))
        self.assertIsNone(self.store.automation_cursor(self.off['rule_uuid']))
        await self.submit_off()
        self.assertEqual(len(self.frames()), 1)

    async def test_corrupt_outbox_is_rejected_before_http_instead_of_rebuilt(self):
        await self.prepare()
        sync = self.sync()
        await sync.flush_once()
        item = self.omission_item()
        changed = {**item['payload'], 'definition_hash': '0' * 64}
        self.store._execute('UPDATE outbox SET payload_json=? WHERE id=?', (json.dumps(changed), item['id']))
        with self.assertRaises(StoreError):
            await sync.flush_once()
        self.assertEqual(self.api.ingest_calls, [])
        self.assertEqual(self.store.outbox_record(item['id'])['payload'], changed)
        self.assertEqual(len(self.frames()), 1)
