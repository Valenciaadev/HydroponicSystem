"""Prepared headless ticks use cached calendars and the existing simulated owner."""
import asyncio
import json
from copy import deepcopy
from datetime import datetime
from unittest.mock import patch
from uuid import uuid4
import unittest

from hydrobox_edge.application.automation_runner import AutomationRunner
from hydrobox_edge.domain.automation_planning import CalendarClockUnavailable
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.errors import CommandHandoffBlocked, StoreError, TransientAdapterError
from hydrobox_edge.domain.local_command_registration import intent_hash
from . import test_calendar_physical_admission as base
from . import test_local_authority_timer as timer
from .test_automation_feed import rule
from .test_physical_link import eventually


class AutomationRunnerTests(unittest.IsolatedAsyncioTestCase):
    coordinator_for = base.CalendarPhysicalAdmissionTests.coordinator_for
    frames = base.CalendarPhysicalAdmissionTests.frames
    commands = base.CalendarPhysicalAdmissionTests.commands
    record = base.CalendarPhysicalAdmissionTests.record
    intervene = base.CalendarPhysicalAdmissionTests.intervene
    start_writer_blocker = base.CalendarPhysicalAdmissionTests.start_writer_blocker
    advance = timer.LocalAuthorityTimerTests.advance
    terminal = timer.LocalAuthorityTimerTests.terminal

    async def asyncSetUp(self):
        await base.CalendarPhysicalAdmissionTests.asyncSetUp(self)
        self.runner = self.make_runner()

    async def asyncTearDown(self):
        await base.CalendarPhysicalAdmissionTests.asyncTearDown(self)

    def make_runner(self, **kwargs):
        return AutomationRunner(store=self.store, coordinator=self.coordinator, clock=self.clock,
            site_key=kwargs.pop('site_key', self.initial['site_key']),
            device_key=self.initial['device_key'], **kwargs)

    def install(self, definitions, revision='b', previous='a', received=None):
        self.store.replace_automations(definitions, updated_at=received or self.due,
            revision=revision * 64, expected_revision=previous * 64)

    def other(self, number, action):
        value = rule(number)
        value['updated_at'] = self.due
        value['schedule'] = deepcopy(self.definition['schedule'])
        value['action'] = action
        return value

    async def test_cached_once_executes_without_api_and_never_replays_on_second_tick_or_restart(self):
        first = await self.runner.tick()
        self.assertEqual((first.dispatched, first.suppressed, first.blocked), (1, 0, 0))
        original = deepcopy(self.record()['payload'])
        self.assertEqual((await self.runner.tick()).dispatched, 0)
        self.store.close()
        self.store.open()
        self.assertEqual((await self.make_runner().tick()).dispatched, 0)
        self.assertEqual(len(self.commands()), 1)
        self.assertEqual(self.record()['payload'], original)
        self.assertIsNone(self.store.reported_state('fan'))

    async def test_same_duration_coalesces_and_persists_original_timed_omission(self):
        action = dict(action_key='run_for', actuator_key='fan', duration_seconds=30)
        one, two = self.other(2, action), self.other(3, deepcopy(action))
        self.install([one, two])
        result = await self.runner.tick()
        self.assertEqual((result.dispatched, result.suppressed), (1, 1))
        self.assertEqual(self.frames()[0].fields['duration_ms'], '30000')
        omitted = self.store.timed_automation_omission(occurrence_id(two['rule_uuid'], self.due))
        self.assertEqual(omitted['reason'], 'redundant_duration')
        self.assertEqual((await self.runner.tick()).dispatched, 0)
        self.assertEqual(len(self.frames()), 1)

    async def test_conflicting_durations_have_no_winner_or_commands(self):
        one = self.other(2, dict(action_key='run_for', actuator_key='led_lamp', duration_seconds=30))
        two = self.other(3, dict(action_key='run_for', actuator_key='led_lamp', duration_seconds=60))
        self.install([one, two])
        result = await self.runner.tick()
        self.assertEqual((result.dispatched, result.suppressed), (0, 2))
        self.assertIsNone(self.store.authority_head(self.initial['site_key'], self.initial['device_key'], 'led_lamp'))
        self.assertEqual(self.frames(), [])
        self.assertEqual((await self.runner.tick()).suppressed, 0)

    async def test_off_precedes_indefinite_and_timed_and_omissions_never_replay(self):
        off = self.other(2, dict(action_key='set_state', actuator_key='fan', target_state=0))
        timed = self.other(3, dict(action_key='run_for', actuator_key='fan', duration_seconds=30))
        self.install([self.definition, off, timed])
        result = await self.runner.tick()
        self.assertEqual((result.dispatched, result.suppressed), (1, 2))
        self.assertEqual([f.fields['state'] for f in self.frames()], ['0'])
        self.assertEqual((await self.runner.tick()).dispatched, 0)

    async def test_missing_head_initializes_once_in_same_owner_without_recovery_login(self):
        definition = self.other(2, dict(action_key='set_state', actuator_key='led_lamp', target_state=1))
        self.install([definition])
        result = await self.runner.tick()
        self.assertEqual(result.dispatched, 1)
        head = self.store.authority_head(self.initial['site_key'], self.initial['device_key'], 'led_lamp')
        self.assertEqual((head['mode'], head['reason'], head['command_uuid']), ('automatic', 'initialized', None))
        original = deepcopy(head)
        self.assertEqual((await self.runner.tick()).dispatched, 0)
        self.assertEqual(self.store.authority_head(self.initial['site_key'], self.initial['device_key'], 'led_lamp'), original)
        self.assertEqual(len(self.frames()), 1)

    async def test_manual_priority_consumes_due_calendar_and_return_does_not_run_it_late(self):
        local = self.intervene()
        result = await self.runner.tick()
        self.assertEqual((result.dispatched, result.suppressed), (0, 1))
        base.physical.FencedPhysicalAdmissionTests.return_automatic(self, local)
        self.assertEqual((await self.runner.tick()).dispatched, 0)
        self.assertEqual(self.store.automation_policy_skip(self.execution_uuid)['reason'], 'local_priority')
        self.assertEqual(self.commands(), [])

    async def test_manual_period_seen_after_it_ended_still_omits_a_calendar_due_inside_it(self):
        local = self.intervene()
        base.physical.FencedPhysicalAdmissionTests.return_automatic(self, local)
        definition = self.other(2, deepcopy(self.definition['action']))
        definition['updated_at'] = '2026-10-24T12:00:00.000000Z'
        definition['schedule'] = dict(schedule_type='once', once_at='2026-10-24T12:02:00.000000Z', misfire_grace_seconds=3600)
        self.install([definition], received=definition['updated_at'])
        result = await self.runner.tick()
        self.assertEqual((result.dispatched, result.suppressed), (0, 1))
        identifier = occurrence_id(definition['rule_uuid'], definition['schedule']['once_at'])
        self.assertEqual(self.store.automation_policy_skip(identifier)['reason'], 'authority_changed')
        self.assertEqual(self.frames(), [])

    async def test_calendar_exactly_at_priority_return_boundary_can_run_under_new_generation(self):
        local = self.intervene()
        returned = base.physical.FencedPhysicalAdmissionTests.return_automatic(self, local)
        definition = self.other(2, deepcopy(self.definition['action']))
        definition['updated_at'] = '2026-10-24T12:00:00.000000Z'
        definition['schedule'] = dict(schedule_type='once',
            once_at=returned['occurred_at'][:-1]+'000Z', misfire_grace_seconds=3600)
        self.install([definition], received=definition['updated_at'])
        result = await self.runner.tick()
        self.assertEqual(result.dispatched, 1)
        self.assertEqual(len(self.frames()), 1)

    async def test_manual_intervention_while_tick_waits_is_terminal_instead_of_resubmitted(self):
        blocker = await self.start_writer_blocker()
        task = asyncio.create_task(self.runner.tick())
        await eventually(lambda: self.link._pending_sends == 2)
        self.intervene()
        self.serial.release_commands.set()
        await blocker
        result = await task
        self.assertEqual((result.dispatched, result.suppressed), (0, 1))
        self.assertEqual((await self.runner.tick()).dispatched, 0)
        self.assertEqual(self.commands(), [])

    async def test_idle_tick_does_not_write_cursors_or_repeated_journal_metadata(self):
        future = deepcopy(self.definition)
        future['version'] += 1
        future['schedule']['once_at'] = '2026-10-25T12:07:30.000000Z'
        self.install([future])
        before = list(self.store.journal_events(limit=1000))
        for _ in range(3):
            self.assertEqual((await self.runner.tick()).dispatched, 0)
        self.assertEqual(list(self.store.journal_events(limit=1000)), before)
        self.assertIsNone(self.store.automation_cursor(future['rule_uuid']))
        self.assertEqual(self.frames(), [])

    async def test_first_receipt_after_once_instant_does_not_catch_up(self):
        old = deepcopy(self.definition)
        old['version'] += 1
        old['schedule']['once_at'] = '2026-10-24T12:00:00.000000Z'
        self.install([old])
        self.assertEqual((await self.runner.tick()).dispatched, 0)
        self.assertEqual(self.frames(), [])

    async def test_unsupported_physical_duration_stays_blocked_then_expires_without_action(self):
        definition = self.other(2, dict(action_key='run_for', actuator_key='fan', duration_seconds=61))
        self.install([definition])
        self.assertEqual((await self.runner.tick()).blocked, 1)
        self.assertIsNone(self.store.automation_cursor(definition['rule_uuid']))
        self.advance(300001)
        result = await self.runner.tick()
        self.assertEqual((result.dispatched, result.suppressed), (0, 1))
        self.assertEqual(self.frames(), [])

    async def test_scope_mismatch_or_naive_clock_cannot_bootstrap_or_dispatch(self):
        with self.assertRaises(CommandHandoffBlocked):
            await self.make_runner(site_key='other_site').tick()
        with patch.object(self.clock, 'now_utc', return_value=datetime(2026, 10, 24)), self.assertRaises(CalendarClockUnavailable):
            await self.runner.tick()
        self.assertEqual(self.frames(), [])
        self.assertIsNone(self.store.automation_cursor(self.definition['rule_uuid']))

    async def test_lost_physical_send_leaves_original_attempt_and_next_tick_never_repeats_it(self):
        send = self.serial.send
        async def lose(wire):
            await send(wire)
            raise TransientAdapterError('synthetic lost result')
        with patch.object(self.serial, 'send', side_effect=lose):
            self.assertEqual((await self.runner.tick()).blocked, 1)
        self.assertEqual((await self.runner.tick()).dispatched, 0)
        self.assertEqual(len(self.commands()), 1)
        self.assertEqual(self.store.command_attempt_count(self.uuid), 1)

    async def test_mixed_indefinite_and_timed_activation_is_resolved_without_authority_bootstrap(self):
        one = self.other(2, dict(action_key='run_for', actuator_key='led_lamp', duration_seconds=30))
        two = self.other(3, dict(action_key='set_state', actuator_key='led_lamp', target_state=1))
        self.install([one, two])
        result = await self.runner.tick()
        self.assertEqual((result.dispatched, result.suppressed), (0, 2))
        group = self.store.automation_duration_conflict(site_key=self.initial['site_key'],
            device_key=self.initial['device_key'], actuator_key='led_lamp', scheduled_for=self.due)
        self.assertEqual(group['reason'], 'activation_conflict')
        self.assertIsNone(self.store.authority_head(self.initial['site_key'], self.initial['device_key'], 'led_lamp'))
        self.assertEqual(self.frames(), [])

    async def test_renewed_local_period_covers_dates_before_its_last_renewal(self):
        self.intervene()
        renewed = deepcopy(base.physical.FIXTURE['valid'][2]['change'])
        registration = json.loads((base.physical.ROOT/'protocol/local-command/v1/golden_registrations.json').read_bytes())['valid'][0]['registration']
        registration['command_uuid'] = renewed['command_uuid']
        with self.store.transaction():
            self.store.register_command(renewed['command_uuid'], {'local_registration': registration,
                'local_intent_hash': intent_hash(registration), 'local_site_key': self.initial['site_key']},
                origin='local_recovery', actuator_key='fan')
            self.store.record_authority_change(renewed)
        base.physical.FencedPhysicalAdmissionTests.return_automatic(self, renewed)
        definition = self.other(2, deepcopy(self.definition['action']))
        definition['updated_at'] = '2026-10-24T12:00:00.000000Z'
        definition['schedule'] = dict(schedule_type='once', once_at='2026-10-24T12:00:02.000000Z', misfire_grace_seconds=3600)
        self.install([definition], received=definition['updated_at'])
        result = await self.runner.tick()
        self.assertEqual((result.dispatched, result.suppressed), (0, 1))
        self.assertEqual(self.frames(), [])

    async def test_uncertain_historical_utc_period_never_infers_permission_to_activate(self):
        local = self.intervene()
        returned = {**base.physical.FIXTURE['valid'][3]['change'], 'change_uuid': str(uuid4()),
            'previous_change_uuid': local['change_uuid'], 'occurred_at': '2026-10-24T11:59:00.000Z'}
        with self.store.transaction():
            self.store.record_authority_change(returned)
        definition = self.other(2, deepcopy(self.definition['action']))
        definition['updated_at'] = '2026-10-24T11:58:00.000000Z'
        definition['schedule'] = dict(schedule_type='once', once_at='2026-10-24T12:00:00.000000Z', misfire_grace_seconds=3600)
        self.install([definition], received=definition['updated_at'])
        with self.assertRaises(CalendarClockUnavailable):
            await self.runner.tick()
        self.assertEqual(self.frames(), [])
        self.assertIsNone(self.store.automation_cursor(definition['rule_uuid']))

    async def test_catalog_refresh_between_batches_cannot_send_an_old_on_before_new_off(self):
        idle = []
        for number in range(2, 42):
            definition = self.other(number, deepcopy(self.definition['action']))
            definition['schedule']['once_at'] = '2026-10-25T12:07:30.000000Z'
            idle.append(definition)
        self.install([self.definition, *idle])
        task = asyncio.create_task(self.runner.tick())
        await asyncio.sleep(0)
        off = self.other(99, dict(action_key='set_state', actuator_key='fan', target_state=0))
        self.install([self.definition, *idle, off], 'c', 'b')
        result = await task
        self.assertEqual((result.dispatched, result.blocked), (0, 1))
        self.assertEqual(self.frames(), [])
        self.assertEqual((await self.runner.tick()).dispatched, 1)
        self.assertEqual([frame.fields['state'] for frame in self.frames()], ['0'])

    async def test_corrupt_durable_admission_is_not_silently_counted_as_temporary_block(self):
        with patch.object(self.coordinator, 'submit_calendar', side_effect=StoreError('synthetic corrupt admission')):
            with self.assertRaises(StoreError):
                await self.runner.tick()
        self.assertEqual(self.frames(), [])
