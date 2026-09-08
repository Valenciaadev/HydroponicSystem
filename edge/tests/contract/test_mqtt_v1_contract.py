import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import unittest

from hydrobox_edge.domain.mqtt_v1 import (
    MAX_MESSAGE_BYTES,
    MqttContractError,
    decode_message,
)


FIXTURES = (
    Path(__file__).parents[3]
    / "protocol"
    / "mqtt"
    / "v1"
    / "fixtures"
    / "golden_messages.json"
)
NOW = datetime(2026, 9, 8, 12, 3, tzinfo=timezone.utc)


def load_fixtures():
    return json.loads(FIXTURES.read_text(encoding="utf-8"))


def mutated_case(valid, mutation):
    case = copy.deepcopy(valid)
    for path, value in mutation.items():
        if path == "topic":
            case["topic"] = value
        elif path.startswith("payload."):
            case["payload"]["payload"][path.removeprefix("payload.")] = value
        else:
            case["payload"][path] = value
    return case


class MqttV1ContractTests(unittest.TestCase):
    def test_edge_decodes_every_valid_golden_message(self):
        for case in load_fixtures()["valid"]:
            with self.subTest(case=case["name"]):
                wire = json.dumps(case["payload"], separators=(",", ":")).encode("utf-8")
                decoded = decode_message(case["topic"], wire, now=NOW)
                self.assertEqual(decoded, case["payload"])
                self.assertLessEqual(len(wire), MAX_MESSAGE_BYTES)

    def test_edge_rejects_every_invalid_golden_mutation(self):
        fixtures = load_fixtures()
        valid = {case["name"]: case for case in fixtures["valid"]}
        for invalid in fixtures["invalid"]:
            with self.subTest(case=invalid["name"]):
                case = mutated_case(valid[invalid["source"]], invalid["mutation"])
                wire = json.dumps(case["payload"], separators=(",", ":")).encode("utf-8")
                with self.assertRaises(MqttContractError) as caught:
                    decode_message(case["topic"], wire, now=NOW)
                self.assertEqual(caught.exception.code, invalid["code"])

    def test_edge_rejects_duplicate_keys_non_utf8_and_oversize(self):
        topic = "hydrobox/v1/sites/university-lab/devices/edge-main/commands"
        invalid_wires = (
            b'{"schema":"a","schema":"b"}',
            b"\xff",
            b"{" + b" " * MAX_MESSAGE_BYTES + b"}",
        )
        for wire in invalid_wires:
            with self.subTest(size=len(wire)):
                with self.assertRaises(MqttContractError) as caught:
                    decode_message(topic, wire, now=NOW)
                self.assertEqual(caught.exception.code, "mqtt.payload_invalid")


if __name__ == "__main__":
    unittest.main()
