"""Calendar priority reuses the existing durable hold without blocking later calendars."""
from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch
import unittest
from uuid import uuid4

from hydrobox_edge.application.smart_rule_runner import SmartRuleRunner
from hydrobox_edge.domain.errors import CommandAuthorityBlocked, StoreError
from . import test_calendar_physical_admission as calendar_base
from . import test_local_authority_timer as timer_fixture
from .test_smart_rule_runner import rule


class CalendarRuleHoldTests(unittest.IsolatedAsyncioTestCase):
    submit = calendar_base.CalendarPhysicalAdmissionTests.submit
    frames = calendar_base.CalendarPhysicalAdmissionTests.frames
    commands = calendar_base.CalendarPhysicalAdmissionTests.commands
    record = calendar_base.CalendarPhysicalAdmissionTests.record
    coordinator_for = calendar_base.CalendarPhysicalAdmissionTests.coordinator_for
    assert_not_admitted = calendar_base.CalendarPhysicalAdmissionTests.assert_not_admitted
    advance = timer_fixture.LocalAuthorityTimerTests.advance
    terminal = timer_fixture.LocalAuthorityTimerTests.terminal
    install_rule = timer_fixture.LocalAuthorityTimerTests.install_rule
    telemetry = timer_fixture.LocalAuthorityTimerTests.telemetry

    async def asyncSetUp(self):
        await calendar_base.CalendarPhysicalAdmissionTests.asyncSetUp(self)

    async def asyncTearDown(self):
        await calendar_base.CalendarPhysicalAdmissionTests.asyncTearDown(self)

    def now(self):
        return self.clock.now_utc().isoformat(timespec='milliseconds').replace('+00:00', 'Z')

    def hold(self):
        return self.store.active_external_hold('fan', now=self.now())

    async def test_calendar_holds_rules_then_reevaluates_evidence_at_original_boundary(self):
        self.install_rule(rule(active_state=0, inactive_state=1, freshness_seconds=1000))
        self.telemetry()
        await self.submit()
        self.terminal(self.uuid)
        original = deepcopy(self.hold())
        self.assertEqual(original['command_uuid'], self.uuid)
        admitted = self.record()['payload']['local_registration']['admitted_at']
        expected = (self.clock.now_utc() + timedelta(seconds=300)).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        self.assertEqual(original['hold_until'], expected)
        self.assertEqual(original['updated_at'], admitted[:23] + 'Z')
        runner = SmartRuleRunner(store=self.store, coordinator=self.coordinator, clock=self.clock)
        self.assertEqual((await runner.tick()).dispatched, 0)
        self.advance(299999)
        self.assertEqual((await runner.tick()).dispatched, 0)
        self.advance(1)
        self.assertEqual((await runner.tick()).dispatched, 1)
        self.assertEqual(len(self.frames()), 2)

    async def test_restart_and_duplicate_do_not_extend_calendar_hold(self):
        await self.submit()
        original = deepcopy(self.hold())
        self.store.close()
        self.store.open()
        self.advance(1000)
        self.assertFalse((await self.submit()).sent)
        self.assertEqual(self.hold(), original)
        self.assertEqual(len(self.commands()), 1)

    async def test_next_calendar_is_not_suppressed_by_earlier_calendar_hold(self):
        await self.submit()
        self.terminal(self.uuid)
        previous = deepcopy(self.hold())
        self.advance(1000)
        later = deepcopy(self.definition)
        later['rule_uuid'] = str(uuid4())
        later['schedule']['once_at'] = self.clock.now_utc().isoformat(timespec='microseconds').replace('+00:00', 'Z')
        later['action']['target_state'] = 0
        self.store.replace_automations([self.definition, later], updated_at=later['schedule']['once_at'],
            revision='b' * 64, expected_revision='a' * 64)
        result = await self.coordinator.submit_calendar(later, scheduled_for=later['schedule']['once_at'],
            authority_change_uuid=self.initial['change_uuid'])
        self.assertTrue(result.sent)
        self.assertNotEqual(self.hold()['command_uuid'], previous['command_uuid'])
        self.assertEqual([f.fields['state'] for f in self.frames()], ['1', '0'])

    async def test_shorter_global_intervention_is_not_hidden_by_calendar_hold(self):
        await self.submit()
        self.terminal(self.uuid)
        self.advance(1000)
        now = self.clock.now_utc()
        with self.store.transaction():
            self.store.record_external_hold('*', str(uuid4()),
                hold_until=(now + timedelta(seconds=30)).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
                updated_at=self.now())
        later = deepcopy(self.definition)
        later['rule_uuid'] = str(uuid4())
        later['schedule']['once_at'] = now.isoformat(timespec='microseconds').replace('+00:00', 'Z')
        self.store.replace_automations([self.definition, later], updated_at=later['schedule']['once_at'],
            revision='b' * 64, expected_revision='a' * 64)
        with self.assertRaises(CommandAuthorityBlocked):
            await self.coordinator.submit_calendar(later, scheduled_for=later['schedule']['once_at'],
                authority_change_uuid=self.initial['change_uuid'])
        self.assertEqual(len(self.frames()), 1)
        self.assertIsNone(self.store.automation_cursor(later['rule_uuid']).next_due_at)
        self.assertIsNotNone(self.store.active_external_hold('*', now=self.now()))

    async def test_uncertain_calendar_still_blocks_a_contradictory_later_calendar(self):
        await self.submit()
        self.advance(1000)
        later = deepcopy(self.definition)
        later['rule_uuid'] = str(uuid4())
        later['schedule']['once_at'] = self.clock.now_utc().isoformat(timespec='microseconds').replace('+00:00', 'Z')
        later['action']['target_state'] = 0
        self.store.replace_automations([self.definition, later], updated_at=later['schedule']['once_at'],
            revision='b' * 64, expected_revision='a' * 64)
        with self.assertRaises(CommandAuthorityBlocked):
            await self.coordinator.submit_calendar(later, scheduled_for=later['schedule']['once_at'],
                authority_change_uuid=self.initial['change_uuid'])
        self.assertEqual(len(self.frames()), 1)

    async def test_hold_write_and_last_group_failure_roll_back_every_admission_fact(self):
        for method in ('record_external_hold', 'append_journal'):
            original = getattr(self.store, method)
            def fail(*args, **kwargs):
                result = original(*args, **kwargs)
                if method == 'record_external_hold' or args[0] == 'automations.state_admitted':
                    raise StoreError('synthetic final hold/group failure')
                return result
            with patch.object(self.store, method, side_effect=fail), self.assertRaises(StoreError):
                await self.submit()
            self.assert_not_admitted()
            self.assertIsNone(self.hold())
