from copy import deepcopy
import json
from pathlib import Path
import re
import unittest

from hydrobox_edge.domain import automation_omission as old
from hydrobox_edge.domain import automation_omission_v2 as contract
from hydrobox_edge.domain import sync_v1


ROOT = Path(__file__).parents[3] / 'protocol/automation-omission/v2'


class TimedAutomationOmissionContractTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = json.loads((ROOT / 'golden_omissions.json').read_bytes())

    def test_golden_hashes_match_canonical_order_without_mutating_original_facts(self):
        for case in self.fixtures['valid']:
            value = deepcopy(case['omission'])
            before = deepcopy(value)
            contract.validate_omission(value)
            self.assertEqual(contract.omission_hash(value), case['omission_hash'])
            self.assertEqual(contract.omission_hash(dict(reversed(list(value.items())))), case['omission_hash'])
            self.assertEqual(contract.omission_key(value['execution_uuid']), case['idempotency_key'])
            self.assertEqual(value, before)

    def test_all_negative_mutations_fail_with_contract_error_and_without_coercion(self):
        for case in self.fixtures['invalid']:
            value = deepcopy(self.fixtures['valid'][case['source']]['omission'])
            cursor = value
            for part in case['path'][:-1]:
                cursor = cursor[part]
            if case.get('delete'):
                del cursor[case['path'][-1]]
            else:
                cursor[case['path'][-1]] = case['value']
            with self.subTest(case=case['name']), self.assertRaises(sync_v1.SyncContractError) as raised:
                contract.validate_omission(value)
            self.assertEqual(raised.exception.code, 'sync.automation_omission_invalid')

    def test_non_objects_and_self_witness_are_not_accepted(self):
        for value in (None, [], {}, True, 1, 'fact'):
            with self.assertRaises(sync_v1.SyncContractError):
                contract.validate_omission(value)
        value = deepcopy(self.fixtures['valid'][2]['omission'])
        value['witness'].update(rule_uuid=value['rule_uuid'], execution_uuid=value['execution_uuid'])
        with self.assertRaises(sync_v1.SyncContractError):
            contract.validate_omission(value)

    def test_content_edit_changes_hash_without_changing_the_occurrence_identity(self):
        value = self.fixtures['valid'][0]['omission']
        changed = {**value, 'rule_version': 2, 'definition_hash': 'c' * 64}
        self.assertNotEqual(contract.omission_hash(value), contract.omission_hash(changed))
        self.assertEqual(contract.omission_key(value['execution_uuid']), contract.omission_key(changed['execution_uuid']))

    def test_v1_omission_and_sync_stay_closed_for_every_new_shape(self):
        envelope = json.loads((ROOT.parents[1] / 'sync/v1/fixtures/golden_batches.json').read_bytes())['valid'][0]['batch']['events'][0]
        for case in self.fixtures['valid']:
            value = case['omission']
            with self.assertRaises(sync_v1.SyncContractError):
                old.validate_omission(value)
            event = {**envelope, 'event_type': contract.EVENT_TYPE, 'payload_version': 2,
                     'aggregate_type': 'automation_execution', 'aggregate_key': value['execution_uuid'],
                     'occurred_at': value['decided_at'], 'correlation_uuid': value.get('winner_command_uuid'),
                     'causation_uuid': None, 'payload': value}
            with self.assertRaises(sync_v1.SyncContractError):
                sync_v1.validate_event(event, device_key=event['source_key'])

    def test_schema_has_closed_disjoint_branches_and_newline_safe_patterns(self):
        schema = json.loads((ROOT / 'contract.schema.json').read_bytes())['$defs']
        winner, conflict, mixed_timed, mixed_state = schema['omission']['oneOf'][:4]
        self.assertEqual(len(winner['required']), 13)
        self.assertEqual(len(conflict['required']), 11)
        self.assertEqual(len(schema['witness']['required']), 6)
        self.assertEqual(winner['properties']['reason']['enum'], ['simultaneous_off', 'redundant_duration'])
        self.assertEqual(conflict['properties']['reason']['const'], 'duration_conflict')
        for shape in (winner, conflict, mixed_timed, mixed_state, schema['witness'], schema['stateWitness']):
            self.assertFalse(shape['additionalProperties'])
            self.assertEqual(set(shape['required']), set(shape['properties']))
        for case in self.fixtures['valid']:
            value = case['omission']
            shape = (mixed_timed if 'duration_seconds' in value else mixed_state) if value['reason'] == 'activation_conflict' else (
                conflict if value['reason'] == 'duration_conflict' else winner)
            witness_shape = schema['stateWitness'] if 'target_state' in value.get('witness', {}) else schema['witness']
            for source, props in ((value, shape['properties']), (value.get('witness', {}), witness_shape['properties'])):
                for field, prop in props.items():
                    if field in source and 'pattern' in prop:
                        self.assertIsNotNone(re.search(prop['pattern'], source[field]))
                        self.assertIsNone(re.search(prop['pattern'], source[field] + '\n'))
