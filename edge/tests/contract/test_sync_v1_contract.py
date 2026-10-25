import copy
import json
from pathlib import Path
import unittest

from hydrobox_edge.domain.sync_v1 import (
    SYNC_EVENT_TYPES,
    SyncContractError,
    batch_uuid_for,
    canonical_json,
    event_uuid_for,
    validate_batch,
    validate_event,
)
from hydrobox_edge.domain.telemetry import SENSOR_UNITS


FIXTURES = (
    Path(__file__).parents[3]
    / "protocol"
    / "sync"
    / "v1"
    / "fixtures"
    / "golden_batches.json"
)
CONTRACT_SCHEMA = FIXTURES.parent.parent / "contract.schema.json"


def load_fixtures():
    return json.loads(FIXTURES.read_text(encoding="utf-8"))


def resolve_path(value, path):
    current = value
    for segment in path.split("."):
        current = current[int(segment)] if isinstance(current, list) else current[segment]
    return current


def mutate(source, case):
    mutated = copy.deepcopy(source)
    segments = case["path"].split(".")
    parent = mutated
    for segment in segments[:-1]:
        parent = parent[int(segment)] if isinstance(parent, list) else parent[segment]
    key = int(segments[-1]) if isinstance(parent, list) else segments[-1]
    if case.get("delete"):
        del parent[key]
    elif "copy_from" in case:
        parent[key] = resolve_path(mutated, case["copy_from"])
    else:
        parent[key] = case["value"]
    return mutated


class SyncV1ContractTests(unittest.TestCase):
    def test_edge_accepts_every_valid_golden_batch(self):
        fixtures = load_fixtures()
        for case in fixtures["valid"]:
            with self.subTest(case=case["name"]):
                validate_batch(case["batch"], expected_device_key="edge_main")
                event_types = {event["event_type"] for event in case["batch"]["events"]}
                self.assertEqual(event_types, SYNC_EVENT_TYPES - {"command.rejected"})
                self.assertIn('"value":0.0', canonical_json(case["batch"]))
                self.assertEqual(
                    case["batch"]["batch_uuid"],
                    batch_uuid_for(
                        case["batch"]["device_key"],
                        [event["event_uuid"] for event in case["batch"]["events"]],
                    ),
                )

    def test_edge_rejects_every_invalid_golden_mutation(self):
        fixtures = load_fixtures()
        valid = {case["name"]: case["batch"] for case in fixtures["valid"]}
        for case in fixtures["invalid"]:
            with self.subTest(case=case["name"]):
                batch = mutate(valid[case["source"]], case)
                with self.assertRaises(SyncContractError) as caught:
                    validate_batch(batch, expected_device_key="edge_main")
                self.assertEqual(caught.exception.code, case["code"])

    def test_pre_dispatch_rejections_and_closed_negative_golden_cases(self):
        fixtures = load_fixtures()
        for event in fixtures["rejections"]:
            validate_event(event, device_key="edge_main")
        for case in fixtures["invalid_rejections"]:
            with self.subTest(case=case["name"]):
                with self.assertRaises(SyncContractError) as caught:
                    validate_event(mutate(fixtures["rejections"][0], case), device_key="edge_main")
                self.assertEqual(caught.exception.code, "sync.payload_invalid")
        self.assertEqual(
            {e["event_type"] for c in fixtures["valid"] for e in c["batch"]["events"]}
            | {e["event_type"] for e in fixtures["rejections"]},
            SYNC_EVENT_TYPES,
        )

    def test_event_and_batch_identities_are_stable_across_retries(self):
        event_uuid = event_uuid_for("university_lab", "edge_main", "outbox:42")
        self.assertEqual(event_uuid, event_uuid_for("university_lab", "edge_main", "outbox:42"))
        batch_uuid = batch_uuid_for("edge_main", [event_uuid])
        self.assertEqual(batch_uuid, batch_uuid_for("edge_main", [event_uuid]))
        self.assertNotEqual(event_uuid, event_uuid_for("university_lab", "edge_main", "outbox:43"))

    def test_batch_requires_a_mapping(self):
        with self.assertRaises(SyncContractError) as caught:
            validate_batch([])  # type: ignore[arg-type]
        self.assertEqual(caught.exception.code, "sync.payload_invalid")

    def test_schema_references_exist_and_use_canonical_sensor_keys(self):
        schema = json.loads(CONTRACT_SCHEMA.read_text(encoding="utf-8"))
        definitions = schema["$defs"]
        self.assertEqual(set(definitions["sensorKey"]["enum"]), set(SENSOR_UNITS))
        self.assertEqual(
            definitions["readingOk"]["properties"]["sensor_key"]["$ref"],
            "#/$defs/sensorKey",
        )

        pending = [schema]
        references = []
        while pending:
            value = pending.pop()
            if isinstance(value, dict):
                references.extend(
                    item for key, item in value.items() if key == "$ref"
                )
                pending.extend(value.values())
            elif isinstance(value, list):
                pending.extend(value)
        missing = {
            reference
            for reference in references
            if reference.startswith("#/$defs/")
            and reference.rsplit("/", 1)[-1] not in definitions
        }
        self.assertEqual(missing, set())


if __name__ == "__main__":
    unittest.main()
