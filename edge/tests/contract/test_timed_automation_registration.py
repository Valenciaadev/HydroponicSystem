from copy import deepcopy
import json
from pathlib import Path
import unittest

from hydrobox_edge.domain import automation_registration as calendar
from hydrobox_edge.domain import command_registration, local_command_registration
from hydrobox_edge.domain.sync_v1 import SyncContractError

FIXTURES = Path(__file__).parents[3] / 'protocol/local-command/v3/golden_registrations.json'


class TimedCalendarRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = json.loads(FIXTURES.read_bytes())

    def test_closed_timed_facts_match_php_hashes_and_original_receipts(self):
        for case in self.fixtures['valid']:
            value = deepcopy(case['registration'])
            calendar.validate_timed_registration(value, expected_device_key='edge_main')
            self.assertEqual(calendar.timed_intent_hash(value), case['intent_hash'])
            calendar.validate_timed_receipt(case['receipt'], registration=value)
            calendar.validate_timed_receipt({**case['receipt'], 'status': 'duplicate'}, registration=value)
            self.assertEqual(value, case['registration'])

    def test_every_negative_mutation_fails_without_coercion(self):
        for case in self.fixtures['invalid']:
            value = deepcopy(self.fixtures['valid'][0]['registration'])
            owner = value
            for key in case['path'][:-1]:
                owner = owner[key]
            key = case['path'][-1]
            if case['delete']:
                del owner[key]
            else:
                owner[key] = case['value']
            with self.subTest(case=case['name']), self.assertRaises(SyncContractError):
                calendar.validate_timed_registration(value)

    def test_versions_stay_closed_and_the_dispatcher_selects_v3_explicitly(self):
        timed = self.fixtures['valid'][0]['registration']
        for validate in (calendar.validate_registration, local_command_registration.validate_registration):
            with self.assertRaises(SyncContractError):
                validate(timed)
        old = json.loads(FIXTURES.parents[1].joinpath('v2/golden_registrations.json').read_bytes())['valid'][0]['registration']
        calendar.validate_registration(old)
        with self.assertRaises(SyncContractError):
            calendar.validate_timed_registration(old)
        self.assertEqual(timed['command_uuid'], old['command_uuid'])
        self.assertNotEqual(calendar.timed_intent_hash(timed), calendar.intent_hash(old))
        self.assertEqual(command_registration.contract_for(timed).SCHEMA, calendar.TIMED_SCHEMA)
        self.assertEqual(command_registration.intent_hash(timed), calendar.timed_intent_hash(timed))

    def test_device_and_receipt_must_bind_exactly_to_the_original_duration(self):
        case = self.fixtures['valid'][0]
        with self.assertRaises(SyncContractError):
            calendar.validate_timed_registration(case['registration'], expected_device_key='another_edge')
        for key, value in [('command_uuid', '00000000-0000-4000-8000-000000000001'),
                           ('status', 'accepted'), ('intent_hash', '0' * 64), ('extra', 1)]:
            with self.subTest(field=key), self.assertRaises(SyncContractError):
                calendar.validate_timed_receipt({**case['receipt'], key: value}, registration=case['registration'])
        changed = {**case['registration'], 'duration_ms': 2000}
        self.assertEqual(changed['command_uuid'], case['registration']['command_uuid'])
        with self.assertRaises(SyncContractError):
            calendar.validate_timed_receipt(case['receipt'], registration=changed)

    def test_schema_requires_whole_logical_seconds_and_excludes_state_and_nutrients(self):
        schema = json.loads(FIXTURES.with_name('contract.schema.json').read_bytes())['$defs']['registration']
        self.assertFalse(schema['additionalProperties'])
        self.assertEqual(schema['properties']['duration_ms']['multipleOf'], 1000)
        self.assertNotIn('target_state', schema['properties'])
        self.assertNotIn('amount_ml', schema['properties'])
