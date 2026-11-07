"""Shared original policy facts; not a new command or a fallback decoder."""
import json
from pathlib import Path
import unittest

from hydrobox_edge.domain import automation_policy_omission as policy
from hydrobox_edge.domain import automation_omission, automation_omission_v2
from hydrobox_edge.domain.sync_v1 import SyncContractError, canonical_json

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT/'protocol/automation-policy/v1'


class PolicyOmissionContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixtures = json.loads((FIXTURES/'golden_omissions.json').read_bytes())

    def test_positive_original_policy_hashes_are_shared(self):
        for case in self.fixtures['valid']:
            with self.subTest(case['name']):
                policy.validate_policy_omission(case['omission'])
                self.assertEqual(canonical_json(case['omission']), case['canonical_json'])
                self.assertEqual(policy.omission_hash(case['omission']), case['sha256'])

    def test_malformed_and_incoherent_policy_evidence_is_rejected(self):
        for case in self.fixtures['invalid']:
            with self.subTest(case['name']):
                with self.assertRaises(SyncContractError) as caught:
                    policy.validate_policy_omission(case['omission'])
                self.assertEqual(caught.exception.code, 'sync.automation_omission_invalid')

    def test_previous_omission_shapes_remain_closed(self):
        for case in self.fixtures['valid']:
            for validator in (automation_omission.validate_omission, automation_omission_v2.validate_omission):
                with self.subTest(case['name'], validator=validator.__module__), self.assertRaises(SyncContractError):
                    validator(case['omission'])

    def test_policy_schema_closes_every_variant_and_requires_exact_original_fields(self):
        schema = json.loads((FIXTURES/'contract.schema.json').read_bytes())['$defs']
        self.assertEqual(len(schema['policyOmission']['oneOf']), 4)
        for shape in schema['policyOmission']['oneOf']:
            self.assertIs(shape['additionalProperties'], False)
            self.assertEqual(set(shape['properties']), set(shape['required']))
            self.assertEqual(set(shape['required']), policy.FIELDS)
            proof = shape['properties']['proof']
            self.assertIs(proof['additionalProperties'], False)
            self.assertEqual(set(proof['properties']), set(proof['required']))
        for shape in schema['policyAction']['oneOf']:
            self.assertIs(shape['additionalProperties'], False)
            self.assertEqual(set(shape['properties']), set(shape['required']))
