import copy
import json
import re
from pathlib import Path
import unittest

from hydrobox_edge.domain.local_command_registration import (
    REVERSIBLE_ACTUATORS, intent_hash, validate_receipt, validate_registration,
)
from hydrobox_edge.domain.sync_v1 import SyncContractError


ROOT = Path(__file__).parents[3] / "protocol/local-command/v1"
FIXTURES = json.loads((ROOT / "golden_registrations.json").read_text(encoding="utf-8"))


class LocalCommandRegistrationTests(unittest.TestCase):
    def test_both_origins_and_golden_hashes_without_coercion(self):
        for case in FIXTURES["valid"]:
            with self.subTest(case=case["name"]):
                value = case["registration"]
                before = copy.deepcopy(value)
                validate_registration(value, expected_device_key="edge_main")
                self.assertEqual(intent_hash(value), case["intent_hash"])
                self.assertEqual(value, before)
                self.assertEqual(intent_hash(dict(reversed(list(value.items())))), case["intent_hash"])
                reordered = copy.deepcopy(value)
                for key in ("actor", "physical_session"):
                    reordered[key] = dict(reversed(list(reordered[key].items())))
                self.assertEqual(intent_hash(reordered), case["intent_hash"])

    def test_every_invalid_golden_mutation(self):
        for case in FIXTURES["invalid"]:
            with self.subTest(case=case["name"]):
                value = copy.deepcopy(FIXTURES["valid"][case["source"]]["registration"])
                parts = case["path"].split(".")
                parent = value
                for key in parts[:-1]:
                    parent = parent[key]
                if case.get("delete"):
                    del parent[parts[-1]]
                else:
                    parent[parts[-1]] = case["value"]
                with self.assertRaises(SyncContractError) as caught:
                    validate_registration(value, expected_device_key="edge_main")
                self.assertEqual(caught.exception.code, "sync.local_command_invalid")

    def test_device_binding_and_nonobjects_fail_closed(self):
        for value in (None, [], "registration", True, 1):
            with self.assertRaises(SyncContractError):
                validate_registration(value)
        with self.assertRaises(SyncContractError) as caught:
            validate_registration(FIXTURES["valid"][0]["registration"], expected_device_key="other_edge")
        self.assertEqual(caught.exception.code, "sync.identity_mismatch")

    def test_receipt_is_bound_to_original_intent_not_physical_ack(self):
        registration = FIXTURES["valid"][0]["registration"]
        receipt = {
            "command_uuid": registration["command_uuid"],
            "status": "registered", "intent_hash": intent_hash(registration),
            "registered_at": "2026-10-24T12:00:05.000Z",
        }
        for status in ("registered", "duplicate"):
            validate_receipt({**receipt, "status": status}, registration=registration)
        for key, value in (
            ("status", "accepted"), ("status", "acknowledged"), ("status", "rejected"),
            ("command_uuid", "bbbbbbbb-bbbb-5bbb-8bbb-bbbbbbbbbbbb"),
            ("intent_hash", "0" * 64), ("registered_at", "2026-02-30T12:00:00.000Z"),
            ("error", None),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(SyncContractError):
                validate_receipt({**receipt, key: value}, registration=registration)
        changed = {**registration, "target_state": 0}
        with self.assertRaises(SyncContractError):
            validate_receipt(receipt, registration=changed)

    def test_schema_is_strict_and_references_resolve(self):
        schema = json.loads((ROOT / "contract.schema.json").read_text(encoding="utf-8"))
        definitions = schema["$defs"]
        self.assertEqual(
            set(definitions["registration"]["properties"]),
            set(FIXTURES["valid"][0]["registration"]),
        )
        self.assertEqual(
            set(definitions["registration"]["properties"]["actuator_key"]["enum"]),
            REVERSIBLE_ACTUATORS,
        )
        for name in ("registration", "physicalSession", "recoveryActor", "ruleActor", "receipt"):
            item = definitions[name]
            self.assertIs(item["additionalProperties"], False)
            self.assertEqual(set(item["required"]), set(item["properties"]))
        self.assertEqual(definitions["receipt"]["properties"]["status"]["enum"], ["registered", "duplicate"])
        sample = FIXTURES["valid"][0]["registration"]
        for definition, value in (
            (definitions["uuid"], sample["command_uuid"]),
            (definitions["utc"], sample["admitted_at"]),
            (definitions["hash"], FIXTURES["valid"][0]["intent_hash"]),
            (definitions["registration"]["properties"]["device_key"], sample["device_key"]),
            (definitions["physicalSession"]["properties"]["boot_id"], sample["physical_session"]["boot_id"]),
            (definitions["ruleActor"]["properties"]["evidence_key"], "telemetry:0:0"),
        ):
            self.assertIsNotNone(re.search(definition["pattern"], value))
            self.assertIsNone(re.search(definition["pattern"], value + "\n"))
        pending = [schema]
        while pending:
            item = pending.pop()
            if isinstance(item, dict):
                if "$ref" in item:
                    self.assertTrue(item["$ref"].startswith("#/$defs/"))
                    self.assertIn(item["$ref"].split("/")[-1], definitions)
                pending.extend(item.values())
            elif isinstance(item, list):
                pending.extend(item)
