from contextlib import closing
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import sqlite3
import unittest
from unittest.mock import patch

from hydrobox_edge.application.automation_planner import AutomationPlanner
from hydrobox_edge.domain.automation_planning import calendar_action_group_key
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.automation_omission_v2 import OUTBOX_TOPIC
from hydrobox_edge.domain.errors import StoreError
from . import test_automation_feed as feed


NOW = datetime(2026, 11, 5, 12, tzinfo=timezone.utc)
DUE = NOW.isoformat(timespec='microseconds').replace('+00:00', 'Z')
SCOPE = dict(site_key='site-demo', device_key='edge-demo', actuator_key='fan', scheduled_for=DUE)


def timed(number, seconds):
    value = feed.rule(number)
    value.update(updated_at=DUE)
    value['action'] = dict(actuator_key='fan', action_key='run_for', duration_seconds=seconds)
    value['schedule'] = dict(schedule_type='once', once_at=DUE, misfire_grace_seconds=300)
    return value


class CalendarDurationConflictTests(feed.StoreFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.definitions = [timed(1, 30), timed(2, 60), timed(3, 30)]
        self.store.replace_automations(self.definitions, updated_at=DUE, revision='a' * 64, expected_revision=None)
        self.planner = AutomationPlanner(store=self.store)

    def resolve(self, now=NOW):
        return self.planner.resolve_duration_conflict(**SCOPE, now=now)

    def snapshot(self):
        with closing(sqlite3.connect(self.path)) as db:
            return {table: db.execute('SELECT * FROM ' + table + ' ORDER BY rowid').fetchall()
                    for table in ('journal', 'automation_cursors_local', 'automation_occurrences_local', 'command_inbox', 'outbox')}

    def test_conflict_advances_all_cursors_and_records_originals_without_commands_or_acks(self):
        result = self.resolve()
        self.assertEqual(result['reason'], 'duration_conflict')
        self.assertEqual({item['duration_seconds'] for item in result['occurrences']}, {30, 60})
        self.assertEqual(result['decided_at'], DUE)
        self.assertNotIn('winner_command_uuid', result)
        self.assertEqual(len(list(self.store.journal_events(event_type='automations.duration_conflicted'))), 1)
        for definition in self.definitions:
            occurrence = self.store.automation_occurrence(occurrence_id(definition['rule_uuid'], DUE))
            self.assertEqual(occurrence['definition'], definition)
            self.assertEqual(occurrence['status_key'], 'recorded')
            self.assertIsNone(self.store.automation_cursor(definition['rule_uuid']).next_due_at)
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})
        items = list(self.store.pending_outbox(100))
        self.assertEqual(len(items), 3)
        self.assertTrue(all(item['topic'] == OUTBOX_TOPIC for item in items))
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT command_uuid FROM outbox').fetchall(), [(None,)] * 3)
        self.assertEqual(list(self.store.journal_events(event_type='command.dispatch_attempt')), [])
        self.assertEqual(list(self.store.journal_events(event_type='automations.occurrence_omitted')), [])

    def test_restart_duplicate_pause_edit_and_later_clock_keep_resolution_and_never_replay(self):
        original = self.resolve()
        before = self.snapshot()
        self.store.close()
        self.store.open()
        changed = deepcopy(self.definitions)
        changed[0]['version'] = 2
        changed[0]['action']['duration_seconds'] = 90
        # Disabled calendars are absent from the enabled-only canonical feed.
        changed.pop(1)
        self.store.replace_automations(changed, updated_at=DUE, revision='b' * 64, expected_revision='a' * 64)
        after_edit = self.snapshot()
        self.assertEqual(self.resolve(NOW + timedelta(hours=1)), original)
        self.assertEqual(self.snapshot(), after_edit)
        for definition in changed:
            self.assertNotEqual(self.planner.plan_one(definition['rule_uuid'], now=NOW + timedelta(hours=1)).status, 'due')
        self.assertEqual(len(before['automation_occurrences_local']), 3)
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})

    def test_cursor_or_final_journal_failure_rolls_back_the_entire_group(self):
        before = self.snapshot()
        append = self.store.append_journal
        for failed_event in ('automations.cursor_initialized', 'automations.duration_conflicted',
                             'automations.duration_conflict_member'):
            def fail(event, payload, **kwargs):
                if event == failed_event:
                    raise StoreError('synthetic journal failure')
                return append(event, payload, **kwargs)
            with patch.object(self.store, 'append_journal', side_effect=fail), self.assertRaises(StoreError):
                self.resolve()
            self.assertEqual(self.snapshot(), before)
        self.assertIsNotNone(self.resolve())

    def test_second_cursor_failure_cannot_leave_first_occurrence_consumed(self):
        before = self.snapshot()
        save = self.store.save_automation_cursor
        calls = []
        def fail(cursor, **kwargs):
            calls.append(cursor.rule_uuid)
            if len(calls) == 2:
                raise StoreError('synthetic cursor failure')
            return save(cursor, **kwargs)
        with patch.object(self.store, 'save_automation_cursor', side_effect=fail), self.assertRaises(StoreError):
            self.resolve()
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.snapshot(), before)

    def test_off_prevents_duration_conflict_and_does_not_consume_any_cursor(self):
        off = timed(4, 30)
        off['action'] = dict(actuator_key='fan', action_key='set_state', target_state=0)
        self.store.replace_automations([*self.definitions, off], updated_at=DUE, revision='b' * 64, expected_revision='a' * 64)
        before = self.snapshot()
        self.assertIsNone(self.resolve())
        self.assertEqual(self.snapshot(), before)

    def test_other_actuators_and_other_due_times_are_not_consumed(self):
        other = timed(4, 90)
        other['action']['actuator_key'] = 'water_pump'
        later = timed(5, 120)
        later['schedule']['once_at'] = '2026-11-05T12:00:00.000001Z'
        self.store.replace_automations([*self.definitions, other, later], updated_at=DUE,
            revision='b' * 64, expected_revision='a' * 64)
        self.resolve()
        for definition in (other, later):
            self.assertIsNone(self.store.automation_cursor(definition['rule_uuid']))

    def test_prior_admission_cannot_be_reclassified_as_conflict(self):
        self.store.append_journal('automations.state_admitted', {'synthetic': True},
            aggregate_id=calendar_action_group_key(**SCOPE))
        before = self.snapshot()
        with self.assertRaises(StoreError):
            self.resolve()
        self.assertEqual(self.snapshot(), before)

    def test_corrupt_original_duration_or_membership_is_not_presented_as_valid_history(self):
        result = self.resolve()
        for change in ('duration', 'membership', 'extra'):
            corrupt = deepcopy(result)
            if change == 'duration':
                corrupt['occurrences'][0]['duration_seconds'] = 999
            elif change == 'membership':
                corrupt['occurrences'].pop()
            else:
                corrupt['winner_command_uuid'] = 'fictitious'
            with closing(sqlite3.connect(self.path)) as db:
                db.execute("UPDATE journal SET payload_json=? WHERE event_type='automations.duration_conflicted'",
                           (json.dumps(corrupt),))
                db.commit()
            with self.assertRaises(StoreError):
                self.store.automation_duration_conflict(**SCOPE)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE journal SET payload_json=? WHERE event_type='automations.duration_conflicted'", (json.dumps(result),))
            db.commit()
        self.assertEqual(self.store.automation_duration_conflict(**SCOPE), result)

    def test_existing_resolution_cannot_be_rewritten_or_recorded_outside_transaction(self):
        original = self.resolve()
        ids = [item['execution_uuid'] for item in original['occurrences']]
        with self.assertRaises(StoreError):
            self.store.record_automation_duration_conflict(ids, **SCOPE, decided_at=DUE)
        with self.store.transaction():
            self.assertEqual(self.store.record_automation_duration_conflict(list(reversed(ids)), **SCOPE,
                decided_at='2026-11-05T12:01:00.000000Z'), original)
        with self.assertRaises(StoreError), self.store.transaction():
            self.store.record_automation_duration_conflict(ids[:2], **SCOPE, decided_at=DUE)

    def test_missing_or_duplicate_membership_evidence_fails_closed(self):
        result = self.resolve()
        identifier = result['occurrences'][0]['execution_uuid']
        event = list(self.store.journal_events(aggregate_id=identifier,
            event_type='automations.duration_conflict_member'))[0]
        self.store.append_journal(event['event_type'], event['payload'], aggregate_id=identifier)
        with self.assertRaises(StoreError):
            self.store.automation_duration_conflict(**SCOPE)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("DELETE FROM journal WHERE event_type='automations.duration_conflict_member' AND aggregate_id=?", (identifier,))
            db.commit()
        with self.assertRaises(StoreError):
            self.store.automation_duration_conflict(**SCOPE)

    def test_mixed_activation_is_resolved_without_inventing_a_duration_or_winner(self):
        on = timed(4, 30)
        on['action'] = dict(actuator_key='fan', action_key='set_state', target_state=1)
        self.store.replace_automations([*self.definitions, on], updated_at=DUE,
            revision='b' * 64, expected_revision='a' * 64)
        result = self.resolve()
        self.assertEqual(result['reason'], 'activation_conflict')
        self.assertEqual(len(result['occurrences']), 4)
        member = next(item for item in result['occurrences'] if item['rule_uuid'] == on['rule_uuid'])
        self.assertEqual(member['target_state'], 1)
        self.assertNotIn('duration_seconds', member)
        self.assertEqual(self.store.operational_metrics()['commands_by_status'], {})
        self.assertEqual(len(list(self.store.pending_outbox(100))), 4)

    def test_identical_durations_or_stale_occurrences_do_not_create_conflict(self):
        same = [timed(1, 30), timed(2, 30)]
        same[1]['version'] = 2
        self.store.replace_automations(same, updated_at=DUE, revision='b' * 64, expected_revision='a' * 64)
        before = self.snapshot()
        self.assertIsNone(self.resolve())
        self.assertIsNone(self.resolve(NOW + timedelta(seconds=301)))
        self.assertEqual(self.snapshot(), before)
