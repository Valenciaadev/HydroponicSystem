from copy import deepcopy
from dataclasses import replace
from itertools import permutations
import unittest

from hydrobox_edge.domain.automation_planning import (
    CalendarActionCandidate, arbitrate_calendar_actions, arbitrate_calendar_states,
)
from hydrobox_edge.domain.errors import ProtocolViolation
from . import test_calendar_state_arbitration as states


def candidate(number, duration=None, state=None, instant=states.DUE, actuator='fan'):
    original = states.candidate(number, 0 if state is None else state, instant, actuator)
    return CalendarActionCandidate(original.rule_uuid, original.rule_version, original.definition_hash,
        original.scheduled_for, original.actuator_key, 'run_for' if duration is not None else 'set_state',
        state, duration)


class CalendarActionArbitrationTests(unittest.TestCase):
    def test_different_durations_omit_every_activation_without_a_fictitious_winner(self):
        values = (candidate(1, 30), candidate(2, 60), candidate(3, 30))
        expected = None
        for ordered in permutations(values):
            result = arbitrate_calendar_actions(ordered)
            self.assertTrue(all(not item.selected and item.winner_execution_uuid is None
                                and item.reason == 'duration_conflict' for item in result))
            self.assertEqual(len(result), 3)
            if expected is not None:
                self.assertEqual(result, expected)
            expected = result

    def test_off_wins_over_timed_and_indefinite_on_regardless_of_arrival(self):
        off = candidate(4, state=0)
        values = (candidate(1, 30), candidate(2, 60), candidate(3, state=1), off)
        for ordered in permutations(values):
            result = arbitrate_calendar_actions(ordered)
            self.assertEqual([d.candidate for d in result if d.selected], [off])
            self.assertTrue(all(d.winner_execution_uuid == off.execution_uuid for d in result))
            self.assertTrue(all(d.reason == 'simultaneous_off' for d in result if not d.selected))

    def test_identical_durations_have_one_stable_winner_not_two_activations(self):
        first, second = candidate(1, 30), candidate(2, 30)
        result = arbitrate_calendar_actions((second, first))
        self.assertEqual([d.candidate for d in result if d.selected], [first])
        self.assertEqual(result[1].reason, 'redundant_duration')

    def test_state_only_results_preserve_existing_off_and_uuid_policy(self):
        for old in permutations((states.candidate(1, 1), states.candidate(2, 0), states.candidate(3, 0))):
            new = [CalendarActionCandidate(c.rule_uuid, c.rule_version, c.definition_hash,
                c.scheduled_for, c.actuator_key, 'set_state', c.target_state) for c in old]
            expected = [(d.candidate.execution_uuid, d.winner_execution_uuid, d.reason, d.selected)
                        for d in arbitrate_calendar_states(old)]
            actual = [(d.candidate.execution_uuid, d.winner_execution_uuid, d.reason, d.selected)
                      for d in arbitrate_calendar_actions(new)]
            self.assertEqual(actual, expected)

    def test_conflict_does_not_suppress_another_actuator_or_instant(self):
        other = (candidate(3, 90, actuator='water_pump'),
                 candidate(4, 120, instant='2026-11-04T14:30:00.000001Z'))
        result = arbitrate_calendar_actions((candidate(1, 30), candidate(2, 60), *other))
        self.assertEqual({d.candidate for d in result if d.selected}, set(other))

    def test_duplicate_is_coalesced_and_different_snapshot_cannot_create_new_identity(self):
        value = candidate(1, 30)
        values = [value, deepcopy(value)]
        self.assertEqual(len(arbitrate_calendar_actions(values)), 1)
        self.assertEqual(values, [value, value])
        for changed in (replace(value, duration_seconds=60), replace(value, rule_version=2),
                        replace(value, definition_hash='b' * 64)):
            with self.assertRaises(ProtocolViolation):
                arbitrate_calendar_actions((value, changed))

    def test_invalid_candidates_are_not_coerced_or_treated_as_physical_permission(self):
        value = candidate(1, 30)
        for changed in (None, replace(value, duration_seconds=True), replace(value, duration_seconds=0),
                        replace(value, duration_seconds=1.5), replace(value, target_state=1),
                        replace(value, action_key='nutrient_dose'), replace(value, actuator_key='flora_grow_pump'),
                        replace(value, rule_version=True), replace(value, definition_hash='x' * 64),
                        replace(value, rule_uuid='bad'), replace(value, scheduled_for='2026-02-30T00:00:00.000000Z')):
            with self.subTest(changed=changed), self.assertRaises(ProtocolViolation):
                arbitrate_calendar_actions((changed,))

    def test_mixed_indefinite_on_and_timed_without_off_omit_every_activation(self):
        values = (candidate(1, 30), candidate(2, state=1), candidate(3, 60))
        expected = None
        for ordered in permutations(values):
            result = arbitrate_calendar_actions(ordered)
            self.assertTrue(all(d.reason == 'activation_conflict' and not d.selected
                                and d.winner_execution_uuid is None for d in result))
            if expected is not None:
                self.assertEqual(result, expected)
            expected = result

    def test_definition_retains_duration_hash_and_feed_limit_not_physical_limits(self):
        definition = deepcopy(states.GOLDEN)
        definition['action'] = {'actuator_key': 'fan', 'action_key': 'run_for', 'duration_seconds': 4294967295}
        value = CalendarActionCandidate.from_definition(definition, states.DUE)
        self.assertEqual(value.duration_seconds, 4294967295)
        self.assertTrue(arbitrate_calendar_actions((value,))[0].selected)
        definition['action'] = {'actuator_key': 'flora_grow_pump', 'action_key': 'nutrient_dose',
                                'nutrient_key': 'flora_grow', 'amount_ml': 1}
        with self.assertRaises(ProtocolViolation):
            CalendarActionCandidate.from_definition(definition, states.DUE)

    def test_empty_has_no_decision(self):
        self.assertEqual(arbitrate_calendar_actions(()), ())
