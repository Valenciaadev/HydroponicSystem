"""Local terminal calendar policy decisions preserve originals without commands."""
from copy import deepcopy
from datetime import timedelta
import json
from unittest.mock import patch
import unittest
from uuid import uuid4

from hydrobox_edge.application.automation_planner import AutomationPlanner
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.errors import CommandAuthorityBlocked, StoreError
from . import test_local_authority_timer as timer
from . import test_calendar_physical_admission as calendar_base
from .test_automation_feed import rule


class CalendarPolicySkipTests(unittest.IsolatedAsyncioTestCase):
    coordinator_for = timer.LocalAuthorityTimerTests.coordinator_for
    frames = timer.LocalAuthorityTimerTests.frames
    advance = timer.LocalAuthorityTimerTests.advance
    manual_submit = timer.LocalAuthorityTimerTests.submit
    record = timer.LocalAuthorityTimerTests.record

    async def asyncSetUp(self):
        await timer.LocalAuthorityTimerTests.asyncSetUp(self)
        self.due = self.clock.now_utc().isoformat(timespec='microseconds').replace('+00:00', 'Z')
        self.definition = rule()
        self.definition['updated_at'] = self.due
        self.definition['schedule'] = dict(schedule_type='once', once_at=self.due, misfire_grace_seconds=300)
        self.store.replace_automations([self.definition], updated_at=self.due, revision='a' * 64, expected_revision=None)
        self.execution = occurrence_id(self.definition['rule_uuid'], self.due)
        self.planner = AutomationPlanner(store=self.store)
        self.scope = dict(site_key=self.initial['site_key'], device_key=self.initial['device_key'])

    async def asyncTearDown(self):
        await timer.LocalAuthorityTimerTests.asyncTearDown(self)

    def resolve(self, proof=None, **scope):
        return self.planner.resolve_policy_skip(self.definition['rule_uuid'], scheduled_for=self.due,
            now=self.clock.now_utc(), proof=proof, **(scope or self.scope))

    def head(self):
        return self.store.authority_head(self.scope['site_key'], self.scope['device_key'], 'fan')

    def assert_unconsumed(self):
        self.assertIsNone(self.store.automation_cursor(self.definition['rule_uuid']))
        self.assertIsNone(self.store.automation_occurrence(self.execution))
        self.assertIsNone(self.store.automation_policy_skip(self.execution))

    async def test_misfire_records_original_once_with_metadata_outbox_without_command(self):
        self.advance(300001)
        before = list(self.store.pending_outbox(100))
        result = self.resolve()
        self.assertEqual(result['reason'], 'misfire')
        self.assertEqual(result['scheduled_for'], self.due)
        self.assertEqual(result['action'], self.definition['action'])
        self.assertEqual(result['proof'], {'kind': 'misfire', 'grace_seconds': 300})
        self.assertIsNone(self.store.automation_cursor(self.definition['rule_uuid']).next_due_at)
        self.assertEqual(self.frames(), [])
        pending = list(self.store.pending_outbox(100))
        self.assertEqual(pending[:-1], before)
        self.assertEqual(pending[-1]['topic'], 'automation_policy_omission')
        self.assertEqual(pending[-1]['payload']['reason'], 'misfire')
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})

    async def test_exact_misfire_boundary_or_unknown_policy_cannot_consume_due_task(self):
        self.advance(300000)
        for proof in (None, [], {'kind': 'misfire', 'grace_seconds': 300}, {'kind': 'invented'}):
            with self.assertRaises(StoreError):
                self.resolve(proof)
            self.assert_unconsumed()

    async def test_original_local_priority_survives_expiry_restart_and_catalog_removal(self):
        await self.manual_submit()
        proof = {'kind': 'local_priority', 'change_uuid': self.head()['change_uuid']}
        result = self.resolve(proof)
        self.advance(300000)
        self.coordinator.expire_local_authorities()
        self.store.replace_automations([], updated_at=self.due, revision='b' * 64, expected_revision='a' * 64)
        self.store.close()
        self.store.open()
        self.assertEqual(self.store.automation_policy_skip(self.execution), result)
        self.assertEqual(self.resolve(), result)
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(len(list(self.store.journal_events(aggregate_id=self.execution, event_type='automations.policy_skipped'))), 1)

    async def test_automatic_or_wrong_scope_authority_rolls_back_cursor_and_occurrence(self):
        for proof in ({'kind': 'local_priority', 'change_uuid': self.initial['change_uuid']},
                      {'kind': 'local_priority', 'change_uuid': str(uuid4())}):
            with self.assertRaises(StoreError):
                self.resolve(proof)
            self.assert_unconsumed()
        await self.manual_submit()
        with self.assertRaises(StoreError):
            self.resolve({'kind': 'local_priority', 'change_uuid': self.head()['change_uuid']},
                site_key='other-site', device_key=self.scope['device_key'])
        self.assert_unconsumed()

    async def test_observed_new_generation_requires_original_automatic_ancestor(self):
        await self.manual_submit()
        self.advance(300000)
        self.coordinator.expire_local_authorities()
        observed = self.head()['change_uuid']
        bad = {'kind': 'authority_changed', 'requested_change_uuid': str(uuid4()), 'observed_change_uuid': observed}
        with self.assertRaises(StoreError):
            self.resolve(bad)
        self.assert_unconsumed()
        result = self.resolve({**bad, 'requested_change_uuid': self.initial['change_uuid']})
        self.assertEqual(result['reason'], 'authority_changed')
        self.assertEqual(self.store.automation_policy_skip(self.execution), result)
        self.assertEqual(len(self.frames()), 1)

    async def test_external_hold_is_original_scoped_fact_not_a_later_clock_or_head(self):
        now = self.clock.now_utc()
        with self.store.transaction():
            self.store.record_external_hold('*', str(uuid4()),
                hold_until=(now+timedelta(seconds=30)).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
                updated_at=now.isoformat(timespec='milliseconds').replace('+00:00', 'Z'))
        hold = self.store.active_external_hold('*', now=now.isoformat(timespec='milliseconds').replace('+00:00', 'Z'))
        result = self.resolve({'kind': 'external_hold', 'hold': hold})
        self.advance(31000)
        self.assertEqual(self.store.automation_policy_skip(self.execution), result)
        self.assertEqual(self.frames(), [])

    async def test_edited_or_inactive_original_hold_cannot_consume_calendar(self):
        now = self.clock.now_utc()
        hold = dict(actuator_key='fan', command_uuid=str(uuid4()),
            hold_until=(now+timedelta(seconds=30)).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
            updated_at=now.isoformat(timespec='milliseconds').replace('+00:00', 'Z'))
        with self.assertRaises(StoreError):
            self.resolve({'kind': 'external_hold', 'hold': hold})
        self.assert_unconsumed()
        with self.store.transaction():
            self.store.record_external_hold(**hold)
        changed = {**hold, 'command_uuid': str(uuid4())}
        with self.assertRaises(StoreError):
            self.resolve({'kind': 'external_hold', 'hold': changed})
        self.assert_unconsumed()

    async def test_failure_of_terminal_journal_rolls_back_occurrence_and_cursor(self):
        self.advance(300001)
        original = self.store.append_journal
        def fail(kind, *args, **kwargs):
            if kind == 'automations.policy_skipped':
                raise StoreError('synthetic policy write failure')
            return original(kind, *args, **kwargs)
        with patch.object(self.store, 'append_journal', side_effect=fail), self.assertRaises(StoreError):
            self.resolve()
        self.assert_unconsumed()

    async def test_corrupt_action_or_reason_is_not_reconstructed_from_current_catalog(self):
        self.advance(300001)
        original = self.resolve()
        for changed in ({**original, 'action': {**original['action'], 'target_state': 1-original['action']['target_state']}},
                        {**original, 'reason': 'local_priority'}, {**original, 'unknown': 1}):
            self.store._execute("UPDATE journal SET payload_json=? WHERE aggregate_id=? AND event_type='automations.policy_skipped'",
                (json.dumps(changed), self.execution))
            with self.assertRaises(StoreError):
                self.store.automation_policy_skip(self.execution)
        self.assertEqual(self.frames(), [])

    async def test_duplicate_cannot_retarget_scope_or_mutate_original_proof(self):
        self.advance(300001)
        original = self.resolve()
        with self.assertRaises(StoreError):
            self.resolve(site_key='other-site', device_key=self.scope['device_key'])
        with self.store.transaction(), self.assertRaises(StoreError):
            self.store.record_automation_policy_skip(self.execution, **self.scope,
                decided_at=original['decided_at'], proof={'kind': 'misfire', 'grace_seconds': 1})
        self.assertEqual(self.store.automation_policy_skip(self.execution), original)

    async def test_preexisting_misfire_recovers_only_its_original_recording_date(self):
        self.advance(300001)
        plan = self.planner.plan_one(self.definition['rule_uuid'], now=self.clock.now_utc())
        self.assertEqual(plan.status, 'skipped')
        original = deepcopy(plan.occurrence)
        self.assertIsNone(self.store.automation_policy_skip(self.execution))
        self.advance(1000)
        self.store.replace_automations([], updated_at=self.due, revision='b' * 64, expected_revision='a' * 64)
        self.store.close()
        self.store.open()
        result = self.resolve()
        self.assertEqual(result['decided_at'], original['recorded_at'])
        self.assertEqual(result['action'], original['definition']['action'])
        self.assertEqual(self.frames(), [])


class CalendarPolicyWriterTests(unittest.IsolatedAsyncioTestCase):
    coordinator_for = calendar_base.CalendarPhysicalAdmissionTests.coordinator_for
    frames = calendar_base.CalendarPhysicalAdmissionTests.frames
    commands = calendar_base.CalendarPhysicalAdmissionTests.commands
    record = calendar_base.CalendarPhysicalAdmissionTests.record
    submit = calendar_base.CalendarPhysicalAdmissionTests.submit
    queue = calendar_base.CalendarPhysicalAdmissionTests.queue
    release = calendar_base.CalendarPhysicalAdmissionTests.release
    start_writer_blocker = calendar_base.CalendarPhysicalAdmissionTests.start_writer_blocker
    intervene = calendar_base.CalendarPhysicalAdmissionTests.intervene
    assert_not_admitted = calendar_base.CalendarPhysicalAdmissionTests.assert_not_admitted

    async def asyncSetUp(self):
        await calendar_base.CalendarPhysicalAdmissionTests.asyncSetUp(self)

    async def asyncTearDown(self):
        await calendar_base.CalendarPhysicalAdmissionTests.asyncTearDown(self)

    async def test_queued_manual_priority_is_committed_without_command_and_cannot_replay_after_return(self):
        tasks = await self.queue()
        local = self.intervene()
        results = await self.release(tasks)
        self.assertIsInstance(results[-1], CommandAuthorityBlocked)
        calendar_base.CalendarPhysicalAdmissionTests.assert_policy_skipped(self, 'local_priority')
        original = deepcopy(self.store.automation_policy_skip(self.execution_uuid))
        calendar_base.physical.FencedPhysicalAdmissionTests.return_automatic(self, local)
        self.store.close()
        self.store.open()
        with self.assertRaises(CommandAuthorityBlocked):
            await self.submit()
        self.assertEqual(self.store.automation_policy_skip(self.execution_uuid), original)
        self.assertEqual(self.commands(), [])

    async def test_manual_period_that_started_and_returned_during_wait_still_consumes_old_request(self):
        tasks = await self.queue()
        local = self.intervene()
        calendar_base.physical.FencedPhysicalAdmissionTests.return_automatic(self, local)
        results = await self.release(tasks)
        self.assertIsInstance(results[-1], CommandAuthorityBlocked)
        calendar_base.CalendarPhysicalAdmissionTests.assert_policy_skipped(self, 'authority_changed')
        self.assertEqual(self.store.automation_policy_skip(self.execution_uuid)['proof']['requested_change_uuid'],
            self.initial['change_uuid'])

    async def test_policy_journal_failure_rolls_back_without_hiding_the_original_intervention(self):
        tasks = await self.queue()
        local = self.intervene()
        append = self.store.append_journal
        def fail(kind, *args, **kwargs):
            result = append(kind, *args, **kwargs)
            if kind == 'automations.policy_skipped':
                raise StoreError('synthetic final policy failure')
            return result
        with patch.object(self.store, 'append_journal', side_effect=fail):
            results = await self.release(tasks)
        self.assertIsInstance(results[-1], StoreError)
        self.assert_not_admitted()
        self.assertEqual(self.store.authority_head(self.initial['site_key'], self.initial['device_key'], 'fan'), local)

    async def test_misfire_during_short_writer_wait_is_terminal_without_deadline_renewal(self):
        self.definition['version'] += 1
        self.definition['schedule']['misfire_grace_seconds'] = 1
        self.store.replace_automations([self.definition], updated_at=self.due,
            revision='b' * 64, expected_revision='a' * 64)
        tasks = await self.queue()
        timer.LocalAuthorityTimerTests.advance(self, 1001)
        results = await self.release(tasks)
        self.assertIsInstance(results[-1], CommandAuthorityBlocked)
        calendar_base.CalendarPhysicalAdmissionTests.assert_policy_skipped(self, 'misfire')
        self.assertEqual(self.store.automation_occurrence(self.execution_uuid)['status_key'], 'skipped')

    async def test_manual_global_hold_installed_during_wait_is_consumed_without_old_activation(self):
        tasks = await self.queue()
        now = self.clock.now_utc()
        with self.store.transaction():
            self.store.record_external_hold('*', str(uuid4()),
                hold_until=(now+timedelta(seconds=30)).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
                updated_at=now.isoformat(timespec='milliseconds').replace('+00:00', 'Z'))
        results = await self.release(tasks)
        self.assertIsInstance(results[-1], CommandAuthorityBlocked)
        calendar_base.CalendarPhysicalAdmissionTests.assert_policy_skipped(self, 'external_hold')
        self.assertEqual(self.store.automation_policy_skip(self.execution_uuid)['proof']['hold']['actuator_key'], '*')
