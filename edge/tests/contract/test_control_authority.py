import copy
from datetime import datetime
import json
from pathlib import Path
import re
import unittest

from hydrobox_edge.domain.control_authority import (
    LOCAL_HOLD_MS, authorize_fenced_command, change_hash, fenced_command_topic,
    validate_change, validate_fenced_command, validate_receipt, validate_transition,
)
from hydrobox_edge.domain.mqtt_v1 import MqttContractError, command_topic, validate_message
from hydrobox_edge.domain.sync_v1 import SyncContractError


ROOT = Path(__file__).parents[3] / "protocol/control-authority/v1"
FIXTURES = json.loads((ROOT / "golden_authority.json").read_text(encoding="utf-8"))
NOW = datetime.fromisoformat(FIXTURES["now"].replace("Z", "+00:00"))
TOPIC = fenced_command_topic("site_main", "edge_main")


def mutate(value, case):
    value = copy.deepcopy(value)
    parts = case["path"].split(".")
    parent = value
    for key in parts[:-1]:
        parent = parent[key]
    if case.get("delete"):
        del parent[parts[-1]]
    else:
        parent[parts[-1]] = case["value"]
    return value


class ControlAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.changes = [copy.deepcopy(case["change"]) for case in FIXTURES["valid"]]
        self.command = copy.deepcopy(FIXTURES["command"])

    def test_golden_changes_hashes_and_inputs_are_immutable(self):
        self.assertEqual(LOCAL_HOLD_MS, 300_000)
        for case in FIXTURES["valid"]:
            with self.subTest(case=case["name"]):
                before = copy.deepcopy(case["change"])
                validate_change(before)
                self.assertEqual(change_hash(before), case["change_hash"])
                self.assertEqual(change_hash(dict(reversed(list(before.items())))), case["change_hash"])
                self.assertEqual(before, case["change"])

    def test_invalid_change_fixtures_fail_closed_without_secret_echo(self):
        for case in FIXTURES["invalid_changes"]:
            with self.subTest(case=case["name"]), self.assertRaises(SyncContractError) as caught:
                validate_change(mutate(self.changes[1], case))
            self.assertEqual(caught.exception.code, "sync.control_authority_invalid")
            self.assertNotIn("synthetic-not-a-credential", str(caught.exception))

    def test_invalid_command_fixtures_fail_closed(self):
        for case in FIXTURES["invalid_commands"]:
            with self.subTest(case=case["name"]), self.assertRaises(SyncContractError) as caught:
                validate_fenced_command(TOPIC, mutate(self.command, case), now=NOW)
            self.assertEqual(caught.exception.code, "sync.control_authority_invalid")

    def test_integer_fields_are_not_bool_float_or_string(self):
        for value in (True, 300000.0, "300000", None):
            with self.subTest(value=value), self.assertRaises(SyncContractError):
                validate_change({**self.changes[1], "hold_ms": value})
        for value in (False, 0.0, "0", None):
            changed = copy.deepcopy(self.command)
            changed["payload"]["target_state"] = value
            with self.subTest(value=value), self.assertRaises(SyncContractError):
                validate_fenced_command(TOPIC, changed, now=NOW)

    def test_only_objects_are_accepted(self):
        for value in (None, [], True, 1, "authority"):
            with self.subTest(value=value), self.assertRaises(SyncContractError):
                validate_change(value)
            with self.subTest(value=value), self.assertRaises(SyncContractError):
                validate_fenced_command(TOPIC, value, now=NOW)

    def test_golden_successors_and_conflicts_do_not_mutate_heads(self):
        before = copy.deepcopy(self.changes)
        for case in FIXTURES["transitions"]:
            current = None if case["current"] is None else self.changes[case["current"]]
            change = self.changes[case["change"]]
            if case["status"] == "conflict":
                with self.subTest(case=case), self.assertRaises(SyncContractError) as caught:
                    validate_transition(change, current=current)
                self.assertEqual(caught.exception.code, "sync.authority_conflict")
            else:
                self.assertEqual(validate_transition(change, current=current), case["status"])
        self.assertEqual(self.changes, before)

    def test_scope_and_same_uuid_changed_body_cannot_replace_a_head(self):
        for key, value in (("site_key", "other_site"), ("device_key", "other_edge"), ("actuator_key", "water_pump")):
            with self.subTest(key=key), self.assertRaises(SyncContractError):
                validate_transition({**self.changes[1], key: value}, current=self.changes[0])
        with self.assertRaises(SyncContractError):
            validate_transition({**self.changes[1], "occurred_at": "2026-10-24T12:00:02.000Z"}, current=self.changes[1])

    def test_only_a_local_head_can_expire_and_same_command_does_not_renew_it(self):
        release = {**self.changes[3], "previous_change_uuid": self.changes[0]["change_uuid"]}
        with self.assertRaises(SyncContractError):
            validate_transition(release, current=self.changes[0])
        renewal = {**self.changes[2], "command_uuid": self.changes[1]["command_uuid"]}
        with self.assertRaises(SyncContractError):
            validate_transition(renewal, current=self.changes[1])

    def test_linked_predecessor_not_utc_or_uuid_sort_decides_order(self):
        earlier_clock = {**self.changes[1], "occurred_at": "2020-01-01T00:00:00.000Z"}
        self.assertEqual(validate_transition(earlier_clock, current=self.changes[0]), "registered")
        # A later timestamp cannot repair a stale predecessor or grant execution.
        stale = {**self.changes[1], "occurred_at": "2099-01-01T00:00:00.000Z"}
        with self.assertRaises(SyncContractError):
            validate_transition(stale, current=self.changes[3])

    def test_current_automatic_head_allows_the_matching_command_only(self):
        before = copy.deepcopy(self.command)
        authorize_fenced_command(TOPIC, self.command, current=self.changes[3], now=NOW)
        self.assertEqual(self.command, before)
        for current in (None, self.changes[0], self.changes[1], self.changes[2]):
            with self.subTest(current=current), self.assertRaises(SyncContractError) as caught:
                authorize_fenced_command(TOPIC, self.command, current=current, now=NOW)
            self.assertEqual(caught.exception.code, "sync.authority_conflict")

    def test_local_head_never_allows_even_its_matching_remote_fence(self):
        changed = {**self.command, "authority_change_uuid": self.changes[1]["change_uuid"]}
        with self.assertRaises(SyncContractError):
            authorize_fenced_command(TOPIC, changed, current=self.changes[1], now=NOW)

    def test_pre_and_during_hold_requests_stay_stale_after_automatic_return(self):
        for old_head in self.changes[:3]:
            changed = {**self.command, "authority_change_uuid": old_head["change_uuid"]}
            validate_fenced_command(TOPIC, changed, now=NOW)  # Syntax/expiry alone pass.
            with self.assertRaises(SyncContractError):
                authorize_fenced_command(TOPIC, changed, current=self.changes[3], now=NOW)
        for key, value in (("site_key", "other_site"), ("device_key", "other_edge"), ("actuator_key", "water_pump")):
            current = {**self.changes[3], key: value}
            with self.subTest(key=key), self.assertRaises(SyncContractError):
                authorize_fenced_command(TOPIC, self.command, current=current, now=NOW)

    def test_v1_stays_strict_and_v2_has_no_topic_downgrade(self):
        with self.assertRaises(MqttContractError):
            validate_message(command_topic("site_main", "edge_main"), self.command, now=NOW)
        for topic in (command_topic("site_main", "edge_main"), TOPIC + "/extra", TOPIC.replace("site_main", "other_site")):
            with self.subTest(topic=topic), self.assertRaises(SyncContractError):
                validate_fenced_command(topic, self.command, now=NOW)

    def test_expiry_and_timestamp_precision_are_preserved(self):
        expired = {**self.command, "expires_at": FIXTURES["now"]}
        with self.assertRaises(SyncContractError) as caught:
            validate_fenced_command(TOPIC, expired, now=NOW)
        self.assertEqual(caught.exception.code, "mqtt.message_expired")
        for fraction in ("", ".123", ".123456"):
            changed = copy.deepcopy(self.command)
            changed["occurred_at"] = changed["payload"]["requested_at"] = "2026-10-24T12:07:00" + fraction + "Z"
            validate_fenced_command(TOPIC, changed, now=NOW)
        for invalid in ("2026-02-30T12:07:00.000Z", "0000-01-01T12:07:00.000Z", "2026-10-24T12:07:00.1Z", "2026-10-24T12:07:00.1234567Z", "2026-10-24T12:07:00.000Z\n"):
            changed = copy.deepcopy(self.command)
            changed["occurred_at"] = changed["payload"]["requested_at"] = invalid
            with self.subTest(timestamp=invalid), self.assertRaises(SyncContractError):
                validate_fenced_command(TOPIC, changed, now=NOW)

    def test_receipt_is_original_bound_metadata_not_ack_or_current_authority(self):
        change = self.changes[1]
        receipt = {"change_uuid": change["change_uuid"], "status": "registered",
                   "change_hash": change_hash(change), "registered_at": "2026-10-24T12:00:02.000Z"}
        for status in ("registered", "duplicate"):
            validate_receipt({**receipt, "status": status}, change=change)
        for key, value in (("status", "accepted"), ("status", "rejected"), ("change_hash", "0" * 64),
                           ("change_uuid", self.changes[0]["change_uuid"]), ("physical_ack", True),
                           ("registered_at", "2026-02-30T12:00:00.000Z")):
            with self.subTest(key=key), self.assertRaises(SyncContractError):
                validate_receipt({**receipt, key: value}, change=change)
        with self.assertRaises(SyncContractError):
            validate_receipt(receipt, change=self.changes[2])

    def test_schema_has_closed_objects_local_references_and_strict_patterns(self):
        schema = json.loads((ROOT / "contract.schema.json").read_text(encoding="utf-8"))
        definitions = schema["$defs"]
        for name, example in (("change", self.changes[0]), ("commandEnvelope", self.command), ("commandPayload", self.command["payload"])):
            item = definitions[name]
            self.assertIs(item["additionalProperties"], False)
            self.assertEqual(set(item["required"]), set(example))
            self.assertEqual(set(item["properties"]), set(example))
        for name, sample in (("uuid", self.changes[0]["change_uuid"]), ("key", "edge_main"), ("utc", self.changes[0]["occurred_at"]),
                             ("commandUtc", self.command["occurred_at"]), ("hash", FIXTURES["valid"][0]["change_hash"])):
            self.assertIsNotNone(re.search(definitions[name]["pattern"], sample))
            self.assertIsNone(re.search(definitions[name]["pattern"], sample + "\n"))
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
