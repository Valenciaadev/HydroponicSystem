from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
import re
import unittest

from hydrobox_edge.domain import automation_registration as contract
from hydrobox_edge.domain import local_command_registration as v1
from hydrobox_edge.domain.automations import occurrence_id, parse_calendar_utc
from hydrobox_edge.domain.sync_v1 import SyncContractError


FIXTURES = Path(__file__).resolve().parents[3] / "protocol/local-command/v2/golden_registrations.json"


class AutomationRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = json.loads(FIXTURES.read_bytes())
        self.value = deepcopy(self.fixtures["valid"][0]["registration"])

    def test_golden_identity_hashes_and_input_are_stable_across_reordering(self):
        for case in self.fixtures["valid"]:
            value = deepcopy(case["registration"])
            before = deepcopy(value)
            contract.validate_registration(value, expected_device_key="edge_main")
            self.assertEqual(contract.intent_hash(value), case["intent_hash"])
            self.assertEqual(value, before)
            value["actor"] = dict(reversed(list(value["actor"].items())))
            value["physical_session"] = dict(reversed(list(value["physical_session"].items())))
            self.assertEqual(contract.intent_hash(dict(reversed(list(value.items())))), case["intent_hash"])
            self.assertNotEqual(value["command_uuid"], value["actor"]["execution_uuid"])

    def test_golden_negative_mutations_fail_without_coercion(self):
        for case in self.fixtures["invalid"]:
            with self.subTest(case=case["name"]):
                value = deepcopy(self.fixtures["valid"][case["source"]]["registration"])
                *parts, last = case["path"].split(".")
                parent = value
                for part in parts:
                    parent = parent[part]
                if case.get("delete"):
                    del parent[last]
                else:
                    parent[last] = case["value"]
                with self.assertRaises(SyncContractError) as error:
                    contract.validate_registration(value)
                self.assertEqual(error.exception.code, "sync.local_command_invalid")

    def test_versions_are_isolated_and_wrong_device_is_denied(self):
        with self.assertRaises(SyncContractError):
            v1.validate_registration(self.value)
        old = json.loads(FIXTURES.parents[1].joinpath("v1/golden_registrations.json").read_bytes())["valid"][0]["registration"]
        with self.assertRaises(SyncContractError):
            contract.validate_registration(old)
        with self.assertRaises(SyncContractError) as error:
            contract.validate_registration(self.value, expected_device_key="another_edge")
        self.assertEqual(error.exception.code, "sync.identity_mismatch")
        for value in (None, [], True, "fact", 1):
            with self.subTest(value=value), self.assertRaises(SyncContractError):
                contract.validate_registration(value)

    def test_future_occurrence_is_denied_even_with_consistent_uuids(self):
        actor = self.value["actor"]
        actor["scheduled_for"] = (parse_calendar_utc(self.value["admitted_at"]) + timedelta(microseconds=1)).isoformat(timespec="microseconds").replace("+00:00", "Z")
        actor["execution_uuid"] = occurrence_id(actor["rule_uuid"], actor["scheduled_for"])
        self.value["command_uuid"] = contract.command_id(actor["execution_uuid"])
        with self.assertRaises(SyncContractError):
            contract.validate_registration(self.value)

    def test_schema_patterns_preserve_precision_and_reject_trailing_newlines(self):
        schema = json.loads(FIXTURES.with_name("contract.schema.json").read_bytes())
        defs = schema["$defs"]
        for definition, value in ((defs["uuid"], self.value["command_uuid"]),
                                  (defs["utc"], self.value["admitted_at"]),
                                  (defs["hash"], self.value["actor"]["definition_hash"]),
                                  (defs["receiptUtc"], "2026-11-03T14:31:00.000Z")):
            self.assertIsNotNone(re.search(definition["pattern"], value))
            self.assertIsNone(re.search(definition["pattern"], value + "\n"))
        self.assertIsNone(re.search(defs["utc"]["pattern"], "2026-11-03T14:31:00.000Z"))

    def test_receipt_binds_original_bytes_and_never_means_physical_acceptance(self):
        receipt = {"command_uuid": self.value["command_uuid"], "intent_hash": contract.intent_hash(self.value),
                   "status": "registered", "registered_at": "2026-11-03T14:31:00.000Z"}
        for status in ("registered", "duplicate"):
            contract.validate_receipt({**receipt, "status": status}, registration=self.value)
        for key, value in (("status", "accepted"), ("status", "acknowledged"),
                           ("intent_hash", "0" * 64), ("command_uuid", self.value["actor"]["execution_uuid"]),
                           ("registered_at", "2026-02-30T14:31:00.000Z"), ("extra", None)):
            with self.subTest(key=key, value=value), self.assertRaises(SyncContractError):
                contract.validate_receipt({**receipt, key: value}, registration=self.value)
        for path in ("authority_change_uuid", "target_state"):
            changed = deepcopy(self.value)
            changed[path] = "44444444-4444-4444-8444-444444444444" if path == "authority_change_uuid" else 0
            with self.subTest(path=path), self.assertRaises(SyncContractError):
                contract.validate_receipt(receipt, registration=changed)


if __name__ == "__main__":
    unittest.main()
