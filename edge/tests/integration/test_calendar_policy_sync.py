"""Policy history uses the existing durable Sync path; all I/O is simulated."""
from copy import deepcopy
from datetime import timedelta
import json
import unittest
from unittest.mock import patch
from uuid import uuid4

from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.adapters.simulation import FakeCentralApi
from hydrobox_edge.application.automation_omissions import original_policy_omission
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain import automation_policy_omission as policy
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.errors import StoreError, TransientAdapterError
from . import test_calendar_policy_skip as base


class CalendarPolicySyncTests(unittest.IsolatedAsyncioTestCase):
    coordinator_for = base.CalendarPolicySkipTests.coordinator_for
    frames = base.CalendarPolicySkipTests.frames
    advance = base.CalendarPolicySkipTests.advance
    manual_submit = base.CalendarPolicySkipTests.manual_submit
    record = base.CalendarPolicySkipTests.record
    resolve = base.CalendarPolicySkipTests.resolve
    head = base.CalendarPolicySkipTests.head
    assert_unconsumed = base.CalendarPolicySkipTests.assert_unconsumed

    async def asyncSetUp(self):
        await base.CalendarPolicySkipTests.asyncSetUp(self)
        self.api = FakeCentralApi()
        await self.api.connect()

    async def asyncTearDown(self):
        await self.api.close()
        await base.CalendarPolicySkipTests.asyncTearDown(self)

    def sync(self):
        return SyncCoordinator(store=self.store, central_api=self.api, clock=self.clock, jitter_ratio=0,
            mapper=SyncV1EventMapper(store=self.store, **self.scope))

    def original(self, **kwargs):
        return original_policy_omission(self.store, self.execution, **self.scope, **kwargs)

    def item(self):
        return next(item for item in self.store.pending_outbox(100) if item['topic'] == policy.OUTBOX_TOPIC)

    def health(self):
        now = self.clock.now_utc().isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        return self.store.enqueue_outbox('health', {'status': 'ready', 'observed_at': now,
            'components': [{'component_key': 'remote_api', 'state': 'online', 'detail_code': 'ONLINE', 'updated_at': now}]}, 'health:policy')

    async def test_misfire_is_atomic_original_metadata_and_terminal_receipt_prevents_replay(self):
        self.advance(300001)
        fact = self.resolve()
        original = deepcopy(self.original())
        item = self.item()
        self.assertEqual(set(item['payload']), policy.FIELDS)
        self.assertEqual(item['idempotency_key'], policy.omission_key(self.execution))
        await self.sync().flush_once()
        event = self.api.ingest_calls[-1]['events'][0]
        self.assertEqual(event['payload'], original)
        self.assertEqual((event['payload_version'], self.api.ingest_calls[-1]['payload_version']), (2, 2))
        self.assertIsNone(event['correlation_uuid'])
        self.assertIsNone(event['causation_uuid'])
        self.assertEqual(self.store.outbox_record(item['id'])['receipt_status'], 'accepted')
        self.assertEqual(self.resolve(), fact)
        self.assertEqual(list(self.store.unpublished_automation_policy_skips(1)), [])
        await self.sync().flush_once()
        self.assertEqual(len(self.api.ingest_calls), 1)
        self.assertEqual(self.frames(), [])
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)

    async def test_original_local_priority_waits_for_receipts_after_return_and_catalog_removal(self):
        await self.manual_submit()
        self.resolve({'kind': 'local_priority', 'change_uuid': self.head()['change_uuid']})
        original = deepcopy(self.original())
        self.assertEqual(list(self.store.pending_sync_outbox(1)), [])
        with self.assertRaises(StoreError):
            self.original(require_receipts=True)
        self.advance(300000)
        self.coordinator.expire_local_authorities()
        self.store.replace_automations([], updated_at=self.due, revision='b'*64, expected_revision='a'*64)
        self.store.close()
        self.store.open()
        sync = self.sync()
        for _ in range(4):
            await sync.flush_once()
        events = [event for batch in self.api.ingest_calls for event in batch['events'] if event['event_type'] == policy.EVENT_TYPE]
        self.assertEqual([event['payload'] for event in events], [original])
        self.assertEqual(self.original(require_receipts=True), original)
        self.assertEqual(len(self.frames()), 1)

    async def test_changed_authority_waits_for_both_original_generations(self):
        await self.manual_submit()
        self.advance(300000)
        self.coordinator.expire_local_authorities()
        self.resolve({'kind': 'authority_changed', 'requested_change_uuid': self.initial['change_uuid'],
            'observed_change_uuid': self.head()['change_uuid']})
        original = deepcopy(self.original())
        sync = self.sync()
        for _ in range(2):
            await sync.flush_once()
        self.assertFalse(any(event['event_type'] == policy.EVENT_TYPE for batch in self.api.ingest_calls for event in batch['events']))
        await sync.flush_once()
        event = next(event for event in self.api.ingest_calls[-1]['events'] if event['event_type'] == policy.EVENT_TYPE)
        self.assertEqual(event['payload'], original)
        self.assertEqual(len(self.frames()), 1)

    async def test_observed_global_hold_needs_no_invented_central_command(self):
        now = self.clock.now_utc()
        with self.store.transaction():
            self.store.record_external_hold('*', str(uuid4()),
                hold_until=(now+timedelta(seconds=30)).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
                updated_at=now.isoformat(timespec='milliseconds').replace('+00:00', 'Z'))
        hold = self.store.active_external_hold('*', now=now.isoformat(timespec='milliseconds').replace('+00:00', 'Z'))
        self.resolve({'kind': 'external_hold', 'hold': hold})
        self.advance(31000)
        await self.sync().flush_once()
        self.assertEqual(self.api.ingest_calls[-1]['events'][0]['payload']['proof']['hold'], hold)
        self.assertEqual(self.api.registration_calls, [])
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})
        self.assertEqual(self.frames(), [])

    async def test_lost_response_and_restart_retry_identical_metadata_without_physical_io(self):
        self.advance(300001)
        self.resolve()
        item = self.item()
        ingest = self.api.ingest_events
        async def lose_response(batch):
            await ingest(batch)
            raise TransientAdapterError('synthetic policy response loss')
        with patch.object(self.api, 'ingest_events', side_effect=lose_response), self.assertRaises(TransientAdapterError):
            await self.sync().flush_once()
        original = deepcopy(self.api.ingest_calls[-1])
        self.store.close()
        self.store.open()
        self.clock.advance_ms(120000)
        event = original['events'][0]
        self.api.next_ingest_receipts = [{'event_uuid': event['event_uuid'], 'status': 'duplicate',
            'received_at': event['occurred_at'], 'error': None}]
        await self.sync().flush_once()
        self.assertEqual(self.api.ingest_calls[-1], original)
        self.assertEqual(self.store.outbox_record(item['id'])['receipt_status'], 'duplicate')
        self.assertEqual(self.frames(), [])

    async def test_journal_recovery_uses_original_time_once_and_terminal_rejection_stays_terminal(self):
        self.advance(300001)
        with patch('hydrobox_edge.application.automation_omissions.enqueue_original_policy_omission'):
            self.resolve()
        original = deepcopy(self.original())
        self.assertEqual(list(self.store.unpublished_automation_policy_skips(1)), [self.execution])
        self.store.close()
        self.store.open()
        self.advance(120000)
        self.api.fail_next_ingest = TransientAdapterError('synthetic network outage')
        with self.assertRaises(TransientAdapterError):
            await self.sync().flush_once()
        item = self.item()
        self.assertEqual(item['payload'], original)
        mapped = SyncV1EventMapper(store=self.store, **self.scope).pending_batch()
        event = mapped.batch['events'][0]
        self.api.next_ingest_receipts = [{'event_uuid': event['event_uuid'], 'status': 'rejected',
            'received_at': event['occurred_at'], 'error': {'code': 'sync.projection_conflict'}}]
        self.advance(120000)
        await self.sync().flush_once()
        self.assertEqual(self.store.outbox_record(item['id'])['receipt_status'], 'rejected')
        self.assertEqual(list(self.store.unpublished_automation_policy_skips(1)), [])
        calls = len(self.api.ingest_calls)
        self.resolve()
        await self.sync().flush_once()
        self.assertEqual(len(self.api.ingest_calls), calls)
        self.assertEqual(self.frames(), [])

    async def test_enqueue_failure_rolls_back_cursor_occurrence_and_decision(self):
        self.advance(300001)
        enqueue = self.store.enqueue_outbox
        def fail(topic, payload, key):
            result = enqueue(topic, payload, key)
            if topic == policy.OUTBOX_TOPIC:
                raise StoreError('synthetic policy outbox disk failure')
            return result
        with patch.object(self.store, 'enqueue_outbox', side_effect=fail), self.assertRaises(StoreError):
            self.resolve()
        self.assert_unconsumed()
        self.assertFalse(any(item['topic'] == policy.OUTBOX_TOPIC for item in self.store.pending_outbox(100)))
        self.assertEqual(self.frames(), [])

    async def test_corrupt_outbox_or_original_scope_fails_before_http(self):
        self.advance(300001)
        self.resolve()
        with self.assertRaises(StoreError):
            original_policy_omission(self.store, self.execution, site_key='other-site', device_key=self.scope['device_key'])
        item = self.item()
        self.store._execute('UPDATE outbox SET payload_json=? WHERE id=?',
            (json.dumps({**item['payload'], 'decided_at': self.due}), item['id']))
        with self.assertRaises(StoreError):
            await self.sync().flush_once()
        self.assertEqual(self.api.ingest_calls, [])
        self.assertEqual(self.frames(), [])

    async def test_waiting_and_rejected_policy_backlog_is_filtered_before_limit(self):
        await self.manual_submit()
        self.resolve({'kind': 'local_priority', 'change_uuid': self.head()['change_uuid']})
        original = self.original()
        with self.store.transaction():
            # Additional unready rows exercise SQL admission only; the mapper must
            # never read them ahead of the unrelated ready health event.
            for _ in range(1001):
                identifier = occurrence_id(str(uuid4()), self.due)
                self.store.enqueue_outbox(policy.OUTBOX_TOPIC, {**original, 'execution_uuid': identifier}, policy.omission_key(identifier))
        health = self.health()
        self.assertEqual([item['id'] for item in self.store.pending_sync_outbox(1)], [health])
        publication = self.store.authority_publication(original['proof']['change_uuid'])
        with self.store.transaction():
            self.store.block_authority_publication(publication['id'])
        self.assertEqual([item['id'] for item in self.store.pending_sync_outbox(1)], [health])
        batch = SyncV1EventMapper(store=self.store, **self.scope).pending_batch(limit=1)
        self.assertEqual(batch.batch['events'][0]['event_type'], 'device.health_reported')
        self.assertEqual(len(self.frames()), 1)

    async def test_logical_dose_keeps_exact_three_decimal_wire_quantity_without_actuation(self):
        for index, quantity in enumerate([0.001, 1.25, 9999999.999]):
            with self.subTest(quantity=quantity):
                definition = deepcopy(self.definition)
                definition['rule_uuid'] = str(uuid4())
                definition['action'] = {'action_key': 'nutrient_dose', 'actuator_key': 'flora_grow_pump',
                    'nutrient_key': 'flora_grow', 'amount_ml': quantity}
                revision = str(index+1)*64
                self.store.replace_automations([definition], updated_at=self.due, revision=revision, expected_revision='a'*64 if index == 0 else str(index)*64)
                self.advance(300001)
                self.planner.resolve_policy_skip(definition['rule_uuid'], scheduled_for=self.due,
                    now=self.clock.now_utc(), **self.scope)
                identifier = occurrence_id(definition['rule_uuid'], self.due)
                original = original_policy_omission(self.store, identifier, **self.scope)
                self.assertEqual(original['action']['amount_ml'], format(quantity, '.3f'))
                self.assertEqual(self.store.automation_policy_skip(identifier)['action']['amount_ml'], quantity)
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})
        self.assertEqual(self.frames(), [])

    async def test_corrupt_original_authority_receipt_is_not_treated_as_acknowledged(self):
        await self.manual_submit()
        self.resolve({'kind': 'local_priority', 'change_uuid': self.head()['change_uuid']})
        sync = self.sync()
        await sync.flush_once()
        self.api.fail_next_ingest = TransientAdapterError('synthetic outage after authority publication')
        with self.assertRaises(TransientAdapterError):
            await sync.flush_once()
        publication = self.store.authority_publication(self.head()['change_uuid'])
        receipt = {**publication['receipt'], 'change_hash': '0'*64}
        self.store._execute('UPDATE outbox SET receipt_json=? WHERE id=?', (json.dumps(receipt), publication['id']))
        self.advance(120000)
        calls = len(self.api.ingest_calls)
        with self.assertRaises(StoreError):
            await sync.flush_once()
        self.assertEqual(len(self.api.ingest_calls), calls)
        self.assertEqual(len(self.frames()), 1)

    async def test_invalid_remote_response_retries_original_metadata_without_confirming_or_acting(self):
        from hydrobox_edge.domain.errors import RemoteProtocolViolation
        self.advance(300001)
        self.resolve()
        item = self.item()
        captured = []
        async def invalid(batch):
            captured.append(deepcopy(batch))
            raise RemoteProtocolViolation('SECRET synthetic server response detail')
        with patch.object(self.api, 'ingest_events', side_effect=invalid), self.assertRaises(RemoteProtocolViolation):
            await self.sync().flush_once()
        pending = self.store.outbox_record(item['id'])
        self.assertEqual(pending['status'], 'pending')
        self.assertIsNone(pending['receipt'])
        self.assertEqual(pending['last_error_code'], 'sync.remote_response_invalid')
        self.store.close()
        self.store.open()
        self.advance(120000)
        await self.sync().flush_once()
        self.assertEqual(self.api.ingest_calls[-1], captured[0])
        self.assertEqual(self.store.outbox_record(item['id'])['receipt_status'], 'accepted')
        self.assertEqual(self.frames(), [])
