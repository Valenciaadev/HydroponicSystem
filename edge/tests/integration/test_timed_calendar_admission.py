"""Timed calendars use the same guarded writer and durable winning omissions."""
from copy import deepcopy
from unittest.mock import patch
import unittest
from uuid import uuid4

from hydrobox_edge.application.automation_omissions import original_timed_omission
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.adapters.simulation.central_api import FakeCentralApi
from hydrobox_edge.domain import automation_registration as calendar
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.errors import CommandAuthorityBlocked, CommandHandoffBlocked, ProtocolViolation, StoreError, TransientAdapterError
from . import test_calendar_physical_admission as base


class TimedCalendarAdmissionTests(unittest.IsolatedAsyncioTestCase):
    submit = base.CalendarPhysicalAdmissionTests.submit
    frames = base.CalendarPhysicalAdmissionTests.frames
    record = base.CalendarPhysicalAdmissionTests.record
    commands = base.CalendarPhysicalAdmissionTests.commands
    assert_not_admitted = base.CalendarPhysicalAdmissionTests.assert_not_admitted
    queue = base.CalendarPhysicalAdmissionTests.queue
    release = base.CalendarPhysicalAdmissionTests.release
    start_writer_blocker = base.CalendarPhysicalAdmissionTests.start_writer_blocker
    intervene = base.CalendarPhysicalAdmissionTests.intervene
    coordinator_for = base.CalendarPhysicalAdmissionTests.coordinator_for

    test_wait_reduces_remaining_ttl_and_never_renews_original_deadline = base.CalendarPhysicalAdmissionTests.test_wait_reduces_remaining_ttl_and_never_renews_original_deadline
    test_manual_authority_change_while_waiting_leaves_no_admission = base.CalendarPhysicalAdmissionTests.test_manual_authority_change_while_waiting_leaves_no_admission
    test_new_physical_session_keeps_original_evidence_without_query_or_command = base.CalendarPhysicalAdmissionTests.test_new_physical_session_keeps_original_evidence_without_query_or_command
    test_each_persistence_boundary_rolls_back_cursor_reservation_and_attempt = base.CalendarPhysicalAdmissionTests.test_each_persistence_boundary_rolls_back_cursor_reservation_and_attempt

    async def asyncSetUp(self):
        await base.CalendarPhysicalAdmissionTests.asyncSetUp(self)
        self.definition['action'] = dict(action_key='run_for', actuator_key='fan', duration_seconds=30)
        self.definition['version'] += 1
        self.install([self.definition], 'b', 'a')

    async def asyncTearDown(self):
        await base.CalendarPhysicalAdmissionTests.asyncTearDown(self)

    def install(self, definitions, revision='c', previous='b'):
        self.store.replace_automations(definitions, updated_at=self.due,
            revision=revision * 64, expected_revision=previous * 64)

    def other(self, action):
        value = deepcopy(self.definition)
        value['rule_uuid'] = 'ffffffff-ffff-4fff-8fff-ffffffffffff'
        value['action'] = action
        return value

    async def test_original_v3_duration_and_attempt_commit_before_first_byte(self):
        send = self.serial.send
        async def inspect(wire):
            frame = base.physical.decode_frame(wire)
            if frame.message_type == 'COMMAND':
                row = self.record()
                registration = row['payload']['local_registration']
                self.assertEqual(registration['schema'], calendar.TIMED_SCHEMA)
                self.assertEqual(registration['duration_ms'], 30000)
                self.assertNotIn('target_state', registration)
                self.assertEqual(self.store.command_attempt_count(self.uuid), 1)
            await send(wire)
        with patch.object(self.serial, 'send', side_effect=inspect):
            result = await self.submit()
        self.assertTrue(result.sent)
        self.assertEqual(self.commands()[0].fields['duration_ms'], '30000')
        self.assertNotIn('state', self.commands()[0].fields)
        self.assertIsNone(self.store.reported_state('fan'))

    async def test_lost_result_restart_and_intervention_only_query_original(self):
        await self.submit()
        original = deepcopy(self.record()['payload'])
        self.intervene()
        self.store.close()
        self.store.open()
        self.assertFalse((await self.submit()).sent)
        self.assertEqual(len(self.commands()), 1)
        self.assertEqual(len(self.frames('QUERY')), 1)
        self.assertEqual(self.record()['payload'], original)
        self.assertEqual(self.store.command_attempt_count(self.uuid), 1)

    async def test_negotiated_capability_and_max_on_are_not_bypassed(self):
        capability = self.session.capabilities['fan']
        for replacement in ({**capability, 'max_on_ms': '29000'},
                            {**capability, 'operations': 'set_state'}):
            with patch.dict(self.session.capabilities, {'fan': replacement}):
                with self.assertRaises(ProtocolViolation):
                    await self.submit()
            self.assert_not_admitted()

    async def test_capability_change_during_wait_revalidates_before_admission(self):
        tasks = await self.queue()
        self.session.capabilities['fan']['max_on_ms'] = '29000'
        results = await self.release(tasks)
        self.assertIsInstance(results[-1], ProtocolViolation)
        self.assert_not_admitted()

    async def test_same_duration_chooses_one_winner_and_sync_waits_for_its_receipts(self):
        other = self.other(deepcopy(self.definition['action']))
        self.install([self.definition, other])
        with self.assertRaises(CommandAuthorityBlocked):
            await self.coordinator.submit_calendar(other, scheduled_for=self.due,
                authority_change_uuid=self.initial['change_uuid'])
        await self.submit()
        omitted = occurrence_id(other['rule_uuid'], self.due)
        original = original_timed_omission(self.store, omitted,
            site_key=self.initial['site_key'], device_key=self.initial['device_key'])
        self.assertEqual(original['reason'], 'redundant_duration')
        item = next(i for i in self.store.pending_outbox(100) if i['topic'] == 'automation_omission_v2')
        self.assertEqual(item['payload']['winner_command_uuid'], self.uuid)
        self.assertEqual(list(self.store.pending_sync_outbox(1)), [])
        api = FakeCentralApi()
        await api.connect()
        try:
            sync = SyncCoordinator(store=self.store, central_api=api, clock=self.clock, jitter_ratio=0,
                mapper=SyncV1EventMapper(store=self.store, site_key=self.initial['site_key'], device_key=self.initial['device_key']))
            await sync.flush_once()
            self.assertEqual(api.ingest_calls, [])
            await sync.flush_once()
            event = api.ingest_calls[0]['events'][0]
            self.assertEqual(event['payload_version'], 2)
            self.assertEqual(event['payload'], original)
            self.assertEqual(event['correlation_uuid'], self.uuid)
        finally:
            await api.close()
        self.assertEqual(len(self.commands()), 1)
        self.assertIsNone(self.store.command_record(calendar.command_id(omitted)))

    async def test_off_wins_over_timed_and_indefinite_with_original_omissions(self):
        off = self.other(dict(action_key='set_state', actuator_key='fan', target_state=0))
        on = deepcopy(off)
        on['rule_uuid'] = str(uuid4())
        on['action']['target_state'] = 1
        self.install([self.definition, off, on])
        with self.assertRaises(CommandAuthorityBlocked):
            await self.submit()
        await self.coordinator.submit_calendar(off, scheduled_for=self.due,
            authority_change_uuid=self.initial['change_uuid'])
        self.assertEqual(self.store.timed_automation_omission(self.execution_uuid)['reason'], 'simultaneous_off')
        self.assertEqual(self.store.automation_omission(occurrence_id(on['rule_uuid'], self.due))['reason'], 'simultaneous_off')
        self.assertEqual([f.fields['state'] for f in self.frames()], ['0'])
        self.assertIsNone(self.record())

    async def test_duration_or_activation_conflict_cannot_admit_any_member(self):
        for index, action in enumerate((dict(action_key='run_for', actuator_key='fan', duration_seconds=60),
                       dict(action_key='set_state', actuator_key='fan', target_state=1))):
            other = self.other(action)
            other['version'] += index
            self.install([self.definition, other], 'c' if index == 0 else 'd', 'b' if index == 0 else 'c')
            for definition in (self.definition, other):
                with self.assertRaises(CommandAuthorityBlocked):
                    await self.coordinator.submit_calendar(definition, scheduled_for=self.due,
                        authority_change_uuid=self.initial['change_uuid'])
            self.assert_not_admitted()

    async def test_omission_or_outbox_failure_rolls_back_winner_loser_and_cursors(self):
        other = self.other(deepcopy(self.definition['action']))
        self.install([self.definition, other])
        before = list(self.store.pending_outbox(100))
        for method in ('record_timed_automation_omission', 'enqueue_outbox'):
            original_method = getattr(self.store, method)
            def fail_last(*args, **kwargs):
                if method != 'enqueue_outbox' or args[0] == 'automation_omission_v2':
                    raise StoreError('synthetic last boundary')
                return original_method(*args, **kwargs)
            with patch.object(self.store, method, side_effect=fail_last):
                with self.assertRaises(StoreError):
                    await self.submit()
            self.assert_not_admitted()
            self.assertIsNone(self.store.automation_cursor(other['rule_uuid']))
            self.assertEqual(list(self.store.pending_outbox(100)), before)

    async def test_original_deadline_is_not_renewed_while_waiting(self):
        tasks = await self.queue()
        self.clock.advance_ms(4950)
        results = await self.release(tasks)
        self.assertIsInstance(results[-1], (CommandHandoffBlocked, TransientAdapterError))
        self.assert_not_admitted()

    async def test_new_off_during_wait_is_included_without_partial_timed_admission(self):
        tasks = await self.queue()
        off = self.other(dict(action_key='set_state', actuator_key='fan', target_state=0))
        self.install([self.definition, off])
        results = await self.release(tasks)
        self.assertIsInstance(results[-1], CommandAuthorityBlocked)
        self.assert_not_admitted()

    async def test_winner_omission_survives_lost_response_and_removed_catalog_without_io_replay(self):
        other = self.other(deepcopy(self.definition['action']))
        self.install([self.definition, other])
        await self.submit()
        omitted = occurrence_id(other['rule_uuid'], self.due)
        api = FakeCentralApi()
        await api.connect()
        def sync():
            return SyncCoordinator(store=self.store, central_api=api, clock=self.clock, jitter_ratio=0,
                mapper=SyncV1EventMapper(store=self.store, site_key=self.initial['site_key'], device_key=self.initial['device_key']))
        try:
            await sync().flush_once()
            ingest = api.ingest_events
            async def lose_response(batch):
                await ingest(batch)
                raise TransientAdapterError('synthetic response loss')
            with patch.object(api, 'ingest_events', side_effect=lose_response), self.assertRaises(TransientAdapterError):
                await sync().flush_once()
            expected = deepcopy(api.ingest_calls[-1])
            self.store.close()
            self.store.open()
            self.install([], 'd', 'c')
            self.clock.advance_ms(120000)
            await sync().flush_once()
            self.assertEqual(api.ingest_calls[-1], expected)
            self.assertEqual(self.store.timed_automation_omission(omitted)['duration_seconds'], 30)
            self.assertEqual(len(self.commands()), 1)
        finally:
            await api.close()

    async def test_missing_omission_outbox_is_recovered_once_with_original_decision(self):
        other = self.other(deepcopy(self.definition['action']))
        self.install([self.definition, other])
        await self.submit()
        item = next(i for i in self.store.pending_outbox(100) if i['topic'] == 'automation_omission_v2')
        self.store._execute('DELETE FROM outbox WHERE id=?', (item['id'],))
        self.store.close()
        self.store.open()
        api = FakeCentralApi()
        await api.connect()
        try:
            sync = SyncCoordinator(store=self.store, central_api=api, clock=self.clock, jitter_ratio=0,
                mapper=SyncV1EventMapper(store=self.store, site_key=self.initial['site_key'], device_key=self.initial['device_key']))
            await sync.flush_once(limit=1)
            recovered = next(i for i in self.store.pending_outbox(100) if i['topic'] == 'automation_omission_v2')
            self.assertEqual(recovered['payload'], item['payload'])
            await sync.flush_once(limit=1)
            await sync.flush_once(limit=1)
            self.assertEqual(list(self.store.unpublished_timed_automation_omissions(1)), [])
            self.assertEqual(len(self.commands()), 1)
        finally:
            await api.close()

    async def test_timed_winner_action_or_journal_corruption_is_not_reinterpreted(self):
        import json
        other = self.other(deepcopy(self.definition['action']))
        self.install([self.definition, other])
        await self.submit()
        omitted = occurrence_id(other['rule_uuid'], self.due)
        original = self.store.timed_automation_omission(omitted)
        changed = {**original, 'duration_seconds': 31}
        self.store._execute("UPDATE journal SET payload_json=? WHERE aggregate_id=? AND event_type='automations.timed_occurrence_omitted'",
            (json.dumps(changed), omitted))
        with self.assertRaises(StoreError):
            original_timed_omission(self.store, omitted,
                site_key=self.initial['site_key'], device_key=self.initial['device_key'])
        self.assertEqual(len(self.commands()), 1)
