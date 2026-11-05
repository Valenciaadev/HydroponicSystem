from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest

from hydrobox_edge.domain import sync_v1, sync_v2

FIXTURES = Path(__file__).parents[3] / "protocol/sync/v2/fixtures/golden_batches.json"


class SyncV2ContractTests(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads(FIXTURES.read_bytes())["valid"]

    def test_golden_batches_match_cross_language_hashes_without_mutation(self):
        for case in self.cases:
            batch = deepcopy(case["batch"])
            sync_v2.validate_batch(batch, expected_device_key="edge_main")
            self.assertEqual(hashlib.sha256(sync_v1.canonical_json(batch).encode("ascii")).hexdigest(), case["hash"])
            self.assertEqual(batch, case["batch"])

    def test_versions_and_namespaces_do_not_downgrade_or_collide(self):
        for case in self.cases:
            batch = deepcopy(case["batch"])
            ids = [event["event_uuid"] for event in batch["events"]]
            self.assertNotEqual(batch["batch_uuid"], sync_v1.batch_uuid_for("edge_main", ids))
            with self.assertRaises(sync_v1.SyncContractError):
                sync_v1.validate_batch(batch)
            batch["batch_uuid"] = sync_v1.batch_uuid_for("edge_main", ids)
            with self.assertRaises(sync_v1.SyncContractError):
                sync_v2.validate_batch(batch)
        for version in (1, 3, True, 2.0, "2", None):
            batch = deepcopy(self.cases[0]["batch"])
            batch["payload_version"] = version
            with self.subTest(version=version), self.assertRaises(sync_v1.SyncContractError):
                sync_v2.validate_batch(batch)

    def test_closed_envelope_and_each_original_resolution_binding(self):
        event = self.cases[0]["batch"]["events"][0]
        mutations = {"aggregate_type": "command", "aggregate_key": event["event_uuid"],
                     "occurred_at": "2026-11-04T14:30:02.000001Z", "correlation_uuid": None,
                     "causation_uuid": event["event_uuid"], "source_key": "edge_other",
                     "source_sequence": True, "payload_version": True, "extra": 1,
                     "payload": None, "event_type": "automation.unknown"}
        for key, value in mutations.items():
            changed = {**deepcopy(event), key: value}
            with self.subTest(field=key), self.assertRaises(sync_v1.SyncContractError):
                sync_v2.validate_event(changed, device_key="edge_main")
        for key in event:
            changed = deepcopy(event)
            del changed[key]
            with self.subTest(missing=key), self.assertRaises(sync_v1.SyncContractError):
                sync_v2.validate_event(changed, device_key="edge_main")

    def test_sequences_duplicates_limits_and_bound_device(self):
        batch = deepcopy(self.cases[3]["batch"])
        with self.assertRaises(sync_v1.SyncContractError):
            sync_v2.validate_batch(batch, expected_device_key="edge_other")
        for events in ([], [batch["events"][0]] * 101, list(reversed(batch["events"])),
                       [batch["events"][0], batch["events"][0]]):
            changed = {**batch, "events": events}
            with self.subTest(events=len(events)), self.assertRaises(sync_v1.SyncContractError):
                sync_v2.validate_batch(changed)
        batch["events"][1]["source_sequence"] = 1
        with self.assertRaises(sync_v1.SyncContractError):
            sync_v2.validate_batch(batch)

    def test_existing_events_keep_original_validator_and_identity(self):
        event = deepcopy(self.cases[3]["batch"]["events"][0])
        sync_v1.validate_event(event, device_key="edge_main")
        sync_v2.validate_event(event, device_key="edge_main")
        event["payload"]["status"] = "invented"
        for validate in (sync_v1.validate_event, sync_v2.validate_event):
            with self.assertRaises(sync_v1.SyncContractError):
                validate(event, device_key="edge_main")

    def test_timed_envelopes_bind_original_resolution_and_never_borrow_legacy_version(self):
        for case in self.cases[4:]:
            event = case['batch']['events'][0]
            mutations = {'payload_version': 1, 'correlation_uuid': event['event_uuid'],
                         'causation_uuid': event['event_uuid'], 'aggregate_type': 'command',
                         'event_type': 'device.health_reported'}
            for field, value in mutations.items():
                with self.subTest(case=case['name'], field=field), self.assertRaises(sync_v1.SyncContractError):
                    sync_v2.validate_event({**deepcopy(event), field: value}, device_key='edge_main')
