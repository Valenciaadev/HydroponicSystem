from copy import deepcopy
import json
from pathlib import Path
import re
import unittest

from hydrobox_edge.domain import automation_omission as contract
from hydrobox_edge.domain import automation_registration as registration
from hydrobox_edge.domain import local_command_registration as old_registration
from hydrobox_edge.domain import sync_v1

FIXTURES = Path(__file__).parents[3] / "protocol/automation-omission/v1/golden_omissions.json"


class AutomationOmissionContractTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = json.loads(FIXTURES.read_bytes())

    def test_golden_hashes_and_winner_facts_are_stable_and_input_is_unchanged(self):
        for case in self.fixtures["valid"]:
            value = deepcopy(case["omission"])
            before = deepcopy(value)
            contract.validate_omission(value)
            self.assertEqual(contract.omission_hash(value), case["omission_hash"])
            self.assertEqual(contract.omission_hash(dict(reversed(list(value.items())))), case["omission_hash"])
            self.assertEqual(contract.omission_key(value["execution_uuid"]), case["idempotency_key"])
            registration.validate_registration(case["winner_registration"])
            self.assertEqual(value, before)

    def test_all_negative_mutations_fail_without_coercion(self):
        for case in self.fixtures["invalid"]:
            value = deepcopy(self.fixtures["valid"][case["source"]]["omission"])
            if case.get("delete"):
                del value[case["field"]]
            else:
                value[case["field"]] = case["value"]
            with self.subTest(case=case["name"]), self.assertRaises(sync_v1.SyncContractError) as error:
                contract.validate_omission(value)
            self.assertEqual(error.exception.code, "sync.automation_omission_invalid")

    def test_non_objects_and_self_winner_with_consistent_command_id_are_invalid(self):
        for value in (None, [], {}, True, 1, "fact"):
            with self.subTest(value=value), self.assertRaises(sync_v1.SyncContractError):
                contract.validate_omission(value)
        value = deepcopy(self.fixtures["valid"][0]["omission"])
        value["winner_execution_uuid"] = value["execution_uuid"]
        value["winner_command_uuid"] = registration.command_id(value["execution_uuid"])
        with self.assertRaises(sync_v1.SyncContractError):
            contract.validate_omission(value)

    def test_edit_changes_hash_but_never_occurrence_or_idempotency_identity(self):
        value = deepcopy(self.fixtures["valid"][0]["omission"])
        changed = {**value, "rule_version": 2, "definition_hash": "c" * 64}
        contract.validate_omission(changed)
        self.assertNotEqual(contract.omission_hash(value), contract.omission_hash(changed))
        self.assertEqual(contract.omission_key(value["execution_uuid"]), contract.omission_key(changed["execution_uuid"]))

    def test_preparing_contract_does_not_relax_v1_or_register_a_fake_command(self):
        value = self.fixtures["valid"][0]["omission"]
        for validate in (old_registration.validate_registration, registration.validate_registration):
            with self.assertRaises(sync_v1.SyncContractError):
                validate(value)
        event = json.loads(FIXTURES.parents[2].joinpath("sync/v1/fixtures/golden_batches.json").read_bytes())["valid"][0]["batch"]["events"][0]
        event.update(event_type=contract.EVENT_TYPE, aggregate_type="automation_execution", aggregate_key=value["execution_uuid"],
                     payload=value, occurred_at=value["decided_at"], correlation_uuid=value["winner_command_uuid"], causation_uuid=None)
        with self.assertRaises(sync_v1.SyncContractError):
            sync_v1.validate_event(event, device_key="edge_main")

    def test_schema_is_closed_and_patterns_reject_trailing_newline(self):
        shape = json.loads(FIXTURES.with_name("contract.schema.json").read_bytes())["$defs"]["omission"]
        self.assertFalse(shape["additionalProperties"])
        self.assertEqual(set(shape["required"]), contract.FIELDS)
        for field, definition in shape["properties"].items():
            if "pattern" in definition:
                value = self.fixtures["valid"][0]["omission"][field]
                self.assertIsNotNone(re.search(definition["pattern"], value))
                self.assertIsNone(re.search(definition["pattern"], value + "\n"))
