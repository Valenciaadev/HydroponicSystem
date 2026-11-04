from copy import deepcopy
from dataclasses import replace
from itertools import permutations
import json
from pathlib import Path
import unittest

from hydrobox_edge.domain.automation_planning import CalendarStateCandidate, arbitrate_calendar_states
from hydrobox_edge.domain.errors import ProtocolViolation

DUE = "2026-11-04T14:30:00.000000Z"
GOLDEN = json.loads((Path(__file__).parents[3] / "protocol/automation/v1/golden_definitions.json").read_bytes())["definitions"][0]


def candidate(number, state, instant=DUE, actuator="fan", version=1):
    definition = deepcopy(GOLDEN)
    definition.update(rule_uuid=f"00000000-0000-4000-8000-{number:012x}", version=version)
    definition["action"] = {"action_key": "set_state", "actuator_key": actuator, "target_state": state}
    return CalendarStateCandidate.from_definition(definition, instant)


class CalendarStateArbitrationTests(unittest.TestCase):
    def test_off_wins_every_input_order_and_other_off_is_redundant(self):
        on, off, another_off = candidate(1, 1), candidate(2, 0), candidate(3, 0)
        expected = None
        for values in permutations((on, off, another_off)):
            result = arbitrate_calendar_states(values)
            self.assertEqual([item.candidate for item in result if item.selected], [off])
            reasons = {item.candidate.execution_uuid: item.reason for item in result}
            self.assertEqual(reasons, {on.execution_uuid: "simultaneous_off", off.execution_uuid: None,
                                      another_off.execution_uuid: "redundant_state"})
            if expected is not None:
                self.assertEqual(result, expected)
            expected = result

    def test_different_microseconds_and_actuators_do_not_suppress_each_other(self):
        values = (candidate(1, 1), candidate(2, 0, "2026-11-04T14:30:00.000001Z"),
                  candidate(3, 0, actuator="led_lamp"))
        self.assertTrue(all(item.selected for item in arbitrate_calendar_states(values)))

    def test_same_state_uses_uuid_tie_break_not_version_or_arrival(self):
        first, second = candidate(1, 1, version=2), candidate(2, 1, version=99)
        result = arbitrate_calendar_states((second, first))
        self.assertEqual([item.candidate for item in result if item.selected], [first])
        self.assertEqual(result[1].reason, "redundant_state")

    def test_identical_duplicate_is_coalesced_without_mutating_inputs(self):
        value = candidate(1, 1)
        values = [value, deepcopy(value)]
        before = deepcopy(values)
        result = arbitrate_calendar_states(values)
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0].selected)
        self.assertEqual(values, before)

    def test_different_versions_of_same_occurrence_are_a_conflict_not_two_commands(self):
        with self.assertRaises(ProtocolViolation):
            arbitrate_calendar_states((candidate(1, 1), candidate(1, 0, version=2)))

    def test_invalid_candidates_fail_closed_without_coercion(self):
        value = candidate(1, 1)
        for changed in (replace(value, target_state=True), replace(value, target_state="0"),
                        replace(value, rule_version=True), replace(value, definition_hash="0" * 63),
                        replace(value, actuator_key=[]), replace(value, scheduled_for="2026-02-30T12:00:00.000000Z"), None):
            with self.subTest(value=changed), self.assertRaises(ProtocolViolation):
                arbitrate_calendar_states((changed,))

    def test_empty_set_has_no_decision(self):
        self.assertEqual(arbitrate_calendar_states(()), ())
