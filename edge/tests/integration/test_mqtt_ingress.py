import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.simulation import FakeMessageBus
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.command_coordinator import CommandDispatch
from hydrobox_edge.application.desktop_command_ingress import DesktopCommandIngress
from hydrobox_edge.application.mqtt_ingress import MqttIntentIngress
from hydrobox_edge.application.mqtt_consumer import MqttMessageBusSession
from hydrobox_edge.domain.errors import CommandHandoffBlocked, TransientAdapterError
from hydrobox_edge.domain.mqtt_v1 import MqttContractError


FIXTURES = (
    Path(__file__).parents[3]
    / "protocol"
    / "mqtt"
    / "v1"
    / "fixtures"
    / "golden_messages.json"
)
NOW = datetime(2026, 9, 8, 12, 3, tzinfo=timezone.utc)


class RecordingCoordinator:
    def __init__(self, store, *, failures=0, blocked=False):
        self.store = store
        self.failures = failures
        self.blocked = blocked
        self.calls = []

    async def submit(self, command, *, ttl_ms):
        record = self.store.mqtt_message_record(command.command_uuid)
        if record is None or record["status"] != "received":
            raise AssertionError("MQTT intent was not durable before physical handoff")
        self.calls.append((command, ttl_ms))
        if self.failures:
            self.failures -= 1
            raise TransientAdapterError("physical session unavailable")
        if self.blocked:
            raise CommandHandoffBlocked("automatic replay blocked")
        return CommandDispatch(command.command_uuid, "received", True)


def load_cases():
    return json.loads(FIXTURES.read_text(encoding="utf-8"))["valid"]


def wire(case):
    return json.dumps(case["payload"], separators=(",", ":")).encode("utf-8")


class MqttIntentIngressTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)
        self.store.open()

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def ingress(self, coordinator=None):
        command_ingress = (
            None if coordinator is None else DesktopCommandIngress(coordinator, ttl_ms=2_000)
        )
        return MqttIntentIngress(
            store=self.store,
            site_key="university-lab",
            device_key="edge-main",
            command_ingress=command_ingress,
        )

    async def test_persists_command_before_handoff_and_deduplicates_afterward(self):
        case = load_cases()[0]
        coordinator = RecordingCoordinator(self.store)
        ingress = self.ingress(coordinator)

        first = await ingress.handle(case["topic"], wire(case), now=NOW)
        duplicate = await ingress.handle(case["topic"], wire(case), now=NOW)

        self.assertEqual(first.status, "handed_off")
        self.assertTrue(first.handed_off)
        self.assertEqual(duplicate.disposition, "duplicate")
        self.assertFalse(duplicate.handed_off)
        self.assertEqual(len(coordinator.calls), 1)
        command, ttl_ms = coordinator.calls[0]
        self.assertEqual(command.command_uuid, case["payload"]["message_id"])
        self.assertEqual(command.actuator_key, "water_pump")
        self.assertEqual(ttl_ms, 2_000)
        received = list(self.store.pending_outbox(10))
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["topic"], "command_received")
        self.assertEqual(received[0]["payload"]["transport"], "mqtt")

    async def test_same_uuid_with_different_wire_is_a_conflict(self):
        case = load_cases()[0]
        ingress = self.ingress(RecordingCoordinator(self.store))
        await ingress.handle(case["topic"], wire(case), now=NOW)
        changed = json.loads(json.dumps(case))
        changed["payload"]["payload"]["target_state"] = 0

        with self.assertRaises(MqttContractError) as raised:
            await ingress.handle(changed["topic"], wire(changed), now=NOW)

        self.assertEqual(raised.exception.code, "mqtt.payload_conflict")

    async def test_received_command_recovers_after_restart_without_losing_bytes(self):
        case = load_cases()[1]
        payload = wire(case)
        first_coordinator = RecordingCoordinator(self.store, failures=1)
        first = await self.ingress(first_coordinator).handle(case["topic"], payload, now=NOW)
        self.assertEqual(first.status, "received")
        self.assertEqual(self.store.mqtt_message_record(first.message_id)["payload"], payload)

        self.store.close()
        self.store.open()
        recovered_coordinator = RecordingCoordinator(self.store)
        results = await self.ingress(recovered_coordinator).recover_pending(now=NOW)

        self.assertEqual(results[0].status, "handed_off")
        self.assertEqual(len(recovered_coordinator.calls), 1)
        self.assertEqual(self.store.mqtt_message_record(first.message_id)["status"], "handed_off")

    async def test_ambiguous_physical_session_keeps_durable_intent_deferred(self):
        case = load_cases()[0]
        coordinator = RecordingCoordinator(self.store, blocked=True)

        result = await self.ingress(coordinator).handle(case["topic"], wire(case), now=NOW)

        self.assertEqual(result.status, "received")
        self.assertFalse(result.handed_off)
        self.assertEqual(
            self.store.mqtt_message_record(result.message_id)["status"], "received"
        )
        events = list(self.store.journal_events())
        self.assertEqual(events[-1]["payload"]["reason"], "durable_command_conflict")

    async def test_dosing_is_durable_and_waits_for_physical_calibration(self):
        case = load_cases()[2]
        ingress = self.ingress()

        result = await ingress.handle(case["topic"], wire(case), now=NOW)

        self.assertEqual(result.status, "pending_calibration")
        self.assertFalse(result.handed_off)
        record = self.store.mqtt_message_record(result.message_id)
        self.assertEqual(record["status"], "pending_calibration")
        self.assertEqual(list(self.store.pending_mqtt_messages(10)), [])
        received = list(self.store.pending_outbox(10))
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["topic"], "dosing_received")
        self.assertEqual(received[0]["payload"]["transport"], "mqtt")

    async def test_rejects_another_edge_identity_without_persisting(self):
        case = load_cases()[0]
        ingress = MqttIntentIngress(
            store=self.store,
            site_key="university-lab",
            device_key="edge-other",
        )

        with self.assertRaises(MqttContractError) as raised:
            await ingress.handle(case["topic"], wire(case), now=NOW)

        self.assertEqual(raised.exception.code, "mqtt.topic_mismatch")
        self.assertIsNone(self.store.mqtt_message_record(case["payload"]["message_id"]))

    async def test_recovery_marks_expired_message_without_handoff(self):
        case = json.loads(json.dumps(load_cases()[0]))
        case["payload"]["expires_at"] = "2026-09-08T12:02:00.000000Z"
        payload = wire(case)
        self.store.register_mqtt_message(
            case["payload"]["message_id"],
            case["topic"],
            payload,
            case["payload"]["schema"],
            case["payload"]["expires_at"],
        )
        coordinator = RecordingCoordinator(self.store)

        results = await self.ingress(coordinator).recover_pending(now=NOW)

        self.assertEqual(results[0].status, "expired")
        self.assertEqual(coordinator.calls, [])
        self.assertEqual(
            self.store.mqtt_message_record(case["payload"]["message_id"])["status"],
            "expired",
        )

    async def test_consumer_rejects_retained_delivery_durably_before_ack(self):
        case = load_cases()[0]
        bus = FakeMessageBus()
        session = MqttMessageBusSession(
            bus=bus,
            ingress=self.ingress(RecordingCoordinator(self.store)),
            store=self.store,
        )
        await session.connect()
        running = asyncio.create_task(session.wait_until_disconnected())
        await bus.inject(case["topic"], wire(case), retained=True)
        for _ in range(100):
            if bus.acknowledged:
                break
            await asyncio.sleep(0.005)

        self.assertEqual(bus.acknowledged, [1])
        self.assertIsNone(
            self.store.mqtt_message_record(case["payload"]["message_id"])
        )
        self.assertEqual(
            list(self.store.journal_events())[-1]["payload"]["code"],
            "mqtt.payload_invalid",
        )
        await bus.disconnect()
        await running


if __name__ == "__main__":
    unittest.main()
