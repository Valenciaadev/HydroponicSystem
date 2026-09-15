import json
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain.errors import ProtocolViolation
from hydrobox_edge.domain.sync_v1 import validate_batch


FIXTURES = (
    Path(__file__).resolve().parents[3]
    / "protocol"
    / "sync"
    / "v1"
    / "fixtures"
    / "golden_batches.json"
)


class SyncV1EventMapperTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.mapper = SyncV1EventMapper(
            store=self.store, site_key="university-lab", device_key="edge_main"
        )
        self.golden = json.loads(FIXTURES.read_text(encoding="utf-8"))["valid"][0][
            "batch"
        ]

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def test_maps_all_nine_event_types_and_groups_telemetry_details(self):
        covered = self._enqueue_all_types()

        mapped = self.mapper.pending_batch()

        self.assertIsNotNone(mapped)
        validate_batch(mapped.batch, expected_device_key="edge_main")
        self.assertEqual(
            [event["event_type"] for event in mapped.batch["events"]],
            [event["event_type"] for event in self.golden["events"]],
        )
        telemetry = mapped.batch["events"][0]
        self.assertEqual(telemetry["payload"]["batch_status"], "partial")
        self.assertEqual(telemetry["payload"]["readings"][0]["value"], 0.0)
        self.assertNotIn("value", telemetry["payload"]["readings"][1])
        self.assertEqual(mapped.item_ids_by_event[telemetry["event_uuid"]], covered)
        self.assertEqual(len(mapped.item_ids), 11)

        first_json = json.dumps(mapped.batch, sort_keys=True)
        self.store.close()
        self.store.open()
        repeated = self.mapper.pending_batch()
        self.assertEqual(json.dumps(repeated.batch, sort_keys=True), first_json)
        self.assertEqual(repeated.item_ids_by_event, mapped.item_ids_by_event)

    def test_respects_due_time_and_rejects_unknown_internal_topics(self):
        first = self.store.enqueue_outbox(
            "command_received",
            self.golden["events"][1]["payload"],
            "command:received",
        )
        self.store.defer_outbox(
            [first],
            next_attempt_at="2026-09-15T10:00:00.000Z",
            error_code="https.http_503",
        )
        self.store.enqueue_outbox(
            "command_received",
            self.golden["events"][1]["payload"],
            "command:received:newer",
        )
        self.assertIsNone(
            self.mapper.pending_batch(due_at="2026-09-15T09:59:59.000Z")
        )
        due = self.mapper.pending_batch(due_at="2026-09-15T10:00:00.000Z")
        self.assertEqual(
            [event["source_sequence"] for event in due.batch["events"]], [first, first + 1]
        )

        for item_id in due.item_ids:
            self.store.mark_outbox_sent(item_id)
        self.store.enqueue_outbox("legacy_unknown", {"value": 1}, "unknown:1")
        with self.assertRaisesRegex(ProtocolViolation, "unsupported Edge outbox topic"):
            self.mapper.pending_batch()

    def test_rejects_incomplete_internal_payload_with_a_protocol_error(self):
        self.store.enqueue_outbox(
            "command_result",
            {"command_uuid": "33333333-3333-4333-8333-333333333333", "status": "failed"},
            "command:failed:incomplete",
        )

        with self.assertRaisesRegex(
            ProtocolViolation, "payload for command_result is incomplete"
        ):
            self.mapper.pending_batch()

    def _enqueue_all_types(self):
        telemetry = self.golden["events"][0]
        sample_ids = []
        for index, reading in enumerate(telemetry["payload"]["readings"]):
            sample = {
                **reading,
                "boot_id": telemetry["payload"]["boot_id"],
                "edge_session": telemetry["payload"]["edge_session"],
                "batch_seq": telemetry["payload"]["batch_seq"],
                "batch_size": 6,
                "index": index,
            }
            self.store.register_telemetry_sample(sample, telemetry["occurred_at"])
            sample_ids.append(
                self.store.enqueue_outbox(
                    "telemetry", sample, f"telemetry:test:{index}"
                )
            )
        summary = self.store.close_telemetry_batch(
            telemetry["payload"]["boot_id"],
            telemetry["payload"]["batch_seq"],
            "partial",
            telemetry["occurred_at"],
        )
        summary_id = self.store.enqueue_outbox(
            "telemetry_batch", summary, "telemetry-batch:test"
        )
        topic_by_type = {
            "command.received": "command_received",
            "command.accepted": "command_accepted",
            "command.completed": "command_result",
            "command.failed": "command_result",
            "actuator.state_reported": "reported_state",
            "dosing_request.received": "dosing_received",
            "nutrient.applied": "nutrient_applied",
            "device.health_reported": "health",
        }
        for event in self.golden["events"][1:]:
            payload = dict(event["payload"])
            if event["event_type"] == "command.completed":
                payload["status"] = "completed"
            elif event["event_type"] == "command.failed":
                payload = {
                    "command_uuid": payload["command_uuid"],
                    "status": payload["outcome"],
                    "code": payload["code"],
                    "uptime_ms": payload["uptime_ms"],
                }
            self.store.enqueue_outbox(
                topic_by_type[event["event_type"]],
                payload,
                "mapped:" + event["event_uuid"],
            )
        return tuple(sample_ids + [summary_id])


if __name__ == "__main__":
    unittest.main()
