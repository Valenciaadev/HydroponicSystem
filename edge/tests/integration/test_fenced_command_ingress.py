"""SQLite admission evidence, shared transports and restart; no physical grant."""

from copy import deepcopy
from datetime import datetime, timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from hydrobox_edge.adapters.simulation import FakeCentralApi, FakeMessageBus
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.catch_up_coordinator import CatchUpCoordinator
from hydrobox_edge.application.mqtt_consumer import MqttMessageBusSession
from hydrobox_edge.application.mqtt_ingress import MqttIntentIngress
from hydrobox_edge.domain.control_authority import fenced_command_topic
from hydrobox_edge.domain.errors import StoreError, TransientAdapterError
from hydrobox_edge.domain.local_command_registration import intent_hash
from hydrobox_edge.domain.mqtt_v1 import MqttContractError
from hydrobox_edge.domain.sync_v1 import SyncContractError


ROOT = Path(__file__).parents[3]
FIXTURE = json.loads((ROOT / "protocol/control-authority/v1/golden_authority.json").read_text())
NOW = datetime.fromisoformat(FIXTURE["now"].replace("Z", "+00:00"))
SITE, DEVICE = "site_main", "edge_main"
TOPIC = fenced_command_topic(SITE, DEVICE)


def wire(envelope):
    return json.dumps(envelope, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


class FencedCommandIngressTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)
        self.store.open()
        self.command = deepcopy(FIXTURE["command"])
        self.initial = deepcopy(FIXTURE["valid"][0]["change"])
        self.command["authority_change_uuid"] = self.initial["change_uuid"]
        self.physical = AsyncMock()
        # These receipt/rejection tests intentionally defer physical I/O.
        # The real writer path is covered by test_fenced_physical_admission.
        self.physical.submit_fenced.side_effect = TransientAdapterError('synthetic offline link')
        self.ingress = self.new_ingress()

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def new_ingress(self):
        return MqttIntentIngress(store=self.store, site_key=SITE, device_key=DEVICE,
                                 command_ingress=self.physical)

    def initialize(self):
        with self.store.transaction():
            self.store.record_authority_change(self.initial)

    def intervene(self):
        local = deepcopy(FIXTURE["valid"][1]["change"])
        registration = json.loads((ROOT / "protocol/local-command/v1/golden_registrations.json").read_text())["valid"][0]["registration"]
        registration["command_uuid"] = local["command_uuid"]
        with self.store.transaction():
            self.store.register_command(local["command_uuid"], {
                "local_registration": registration, "local_intent_hash": intent_hash(registration),
                "local_site_key": SITE,
            }, origin="local_recovery", actuator_key="fan")
            self.store.record_authority_change(local)
        return local

    def return_automatic(self, local):
        returned = {**FIXTURE["valid"][3]["change"], "previous_change_uuid": local["change_uuid"]}
        with self.store.transaction():
            self.store.record_authority_change(returned)
        return returned

    def restart(self):
        self.store.close()
        self.store = SQLiteEventStore(self.path)
        self.store.open()
        self.ingress = self.new_ingress()

    def assert_no_physical_evidence(self):
        self.physical.submit.assert_not_awaited()
        self.assertIsNone(self.store.command_record(self.command["message_id"]))
        self.assertIsNone(self.store.reported_state("fan"))
        self.assertIsNone(self.store.active_external_hold("fan", now=FIXTURE["now"]))
        self.assertEqual(list(self.store.pending_commands(100)), [])
        self.assertFalse(any(item["topic"] in {"command_accepted", "command_result", "reported_state"}
                             for item in self.store.pending_outbox(100)))

    async def test_matching_authority_keeps_original_inbox_but_never_drops_fence_into_v1_dispatch(self):
        self.initialize()
        body = wire(self.command)
        first = await self.ingress.handle(TOPIC, body, now=NOW)
        again = await self.ingress.handle(TOPIC, body, now=NOW, transport="https")
        self.assertEqual((first.disposition, first.status, first.handed_off), ("inserted", "received", False))
        self.assertEqual((again.disposition, again.status), ("duplicate", "received"))
        self.assertEqual(self.store.mqtt_message_record(first.message_id)["payload"], body)
        self.assertEqual(len(list(self.store.journal_events(event_type="mqtt.command.deferred"))), 1)
        self.assertEqual(len([item for item in self.store.pending_outbox(100) if item["topic"] == "command_received"]), 1)
        self.assert_no_physical_evidence()

    async def test_missing_authority_is_terminal_and_cannot_be_revived_by_later_initialization(self):
        first = await self.ingress.handle(TOPIC, wire(self.command), now=NOW)
        self.assertEqual((first.disposition, first.status), ("inserted", "rejected"))
        self.initialize()
        self.restart()
        again = await self.ingress.handle(TOPIC, wire(self.command), now=NOW, transport="https")
        self.assertEqual((again.disposition, again.status), ("duplicate", "rejected"))
        self.assertEqual(await self.ingress.recover_pending(now=NOW), [])
        events = list(self.store.journal_events(event_type="mqtt.message.rejected"))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["payload"]["code"], "sync.authority_conflict")
        self.assert_no_physical_evidence()

    async def test_local_mode_denies_even_its_own_generation_and_return_does_not_revive_it(self):
        self.initialize()
        local = self.intervene()
        self.command["authority_change_uuid"] = local["change_uuid"]
        result = await self.ingress.handle(TOPIC, wire(self.command), now=NOW)
        self.assertEqual(result.status, "rejected")
        self.return_automatic(local)
        self.restart()
        self.assertEqual((await self.ingress.handle(TOPIC, wire(self.command), now=NOW)).status, "rejected")
        self.assert_no_physical_evidence()

    async def test_deferred_original_is_rechecked_after_restart_and_rejected_after_return(self):
        self.initialize()
        await self.ingress.handle(TOPIC, wire(self.command), now=NOW)
        local = self.intervene()
        returned = self.return_automatic(local)
        self.restart()
        result, = await self.ingress.recover_pending(now=NOW)
        self.assertEqual(result.status, "rejected")
        self.assertEqual(json.loads(self.store.mqtt_message_record(result.message_id)["payload"]), self.command)
        self.assertEqual(self.store.authority_head(SITE, DEVICE, "fan"), returned)
        self.assert_no_physical_evidence()

    async def test_expired_first_delivery_is_durable_not_a_poison_catch_up_item(self):
        result = await self.ingress.handle(TOPIC, wire(self.command), now=NOW + timedelta(days=1))
        self.assertEqual((result.disposition, result.status), ("inserted", "expired"))
        self.restart()
        repeated = await self.ingress.handle(TOPIC, wire(self.command), now=NOW + timedelta(days=2))
        self.assertEqual((repeated.disposition, repeated.status), ("duplicate", "expired"))
        self.assertEqual(len(list(self.store.journal_events(event_type="mqtt.message.expired"))), 1)
        self.assert_no_physical_evidence()

    async def test_deferred_delivery_expires_after_restart_without_physical_retry(self):
        self.initialize()
        await self.ingress.handle(TOPIC, wire(self.command), now=NOW)
        self.restart()
        result, = await self.ingress.recover_pending(now=NOW + timedelta(days=1))
        self.assertEqual(result.status, "expired")
        self.assert_no_physical_evidence()

    async def test_all_three_reversible_actuators_require_their_own_head(self):
        for actuator in ("water_pump", "led_lamp", "fan"):
            with self.subTest(actuator=actuator):
                command = deepcopy(self.command)
                command["message_id"] = command["correlation_id"] = command["payload"]["command_uuid"] = str(uuid4())
                command["payload"]["actuator_key"] = actuator
                initial = {**self.initial, "actuator_key": actuator, "change_uuid": str(uuid4())}
                with self.store.transaction():
                    self.store.record_authority_change(initial)
                self.assertEqual((await self.ingress.handle(TOPIC, wire(command), now=NOW)).status, "rejected")
                command["message_id"] = command["correlation_id"] = command["payload"]["command_uuid"] = str(uuid4())
                command["authority_change_uuid"] = initial["change_uuid"]
                self.assertEqual((await self.ingress.handle(TOPIC, wire(command), now=NOW)).status, "received")
        self.assert_no_physical_evidence()

    async def test_other_identity_and_wrong_topic_never_mutate_inbox(self):
        other = deepcopy(self.command)
        other["site_key"] = "other_site"
        with self.assertRaises(MqttContractError):
            await self.ingress.handle(fenced_command_topic("other_site", DEVICE), wire(other), now=NOW)
        with self.assertRaises(SyncContractError):
            await self.ingress.handle(TOPIC + "/extra", wire(self.command), now=NOW)
        self.assertIsNone(self.store.mqtt_message_record(self.command["message_id"]))

    async def test_same_uuid_altered_bytes_metadata_or_generation_cannot_replace_denial(self):
        original = wire(self.command)
        await self.ingress.handle(TOPIC, original, now=NOW)
        changed = {**self.command, "authority_change_uuid": str(uuid4())}
        for body in (wire(changed), b" " + original):
            with self.subTest(body=body), self.assertRaises(MqttContractError) as caught:
                await self.ingress.handle(TOPIC, body, now=NOW)
            self.assertEqual(caught.exception.code, "mqtt.payload_conflict")
        record = self.store.mqtt_message_record(self.command["message_id"])
        self.assertEqual((record["payload"], record["status"]), (original, "rejected"))
        self.assertEqual(len(list(self.store.journal_events(event_type="mqtt.message.rejected"))), 1)

    async def test_strict_json_and_closed_schema_reject_before_persistence(self):
        body = wire(self.command)
        invalid = [b'{"schema":"duplicate",' + body[1:], b"\xff", b"[]", b"x" * 65537]
        for target in (True, "1", 1.0):
            changed = deepcopy(self.command)
            changed["payload"]["target_state"] = target
            invalid.append(wire(changed))
        invalid.append(wire({**self.command, "extra": 1}))
        for body in invalid:
            with self.subTest(body=body[:60]), self.assertRaises((MqttContractError, SyncContractError)):
                await self.ingress.handle(TOPIC, body, now=NOW + timedelta(days=1))
        self.assertIsNone(self.store.mqtt_message_record(self.command["message_id"]))
        self.assertEqual(list(self.store.pending_outbox(10)), [])

    async def test_storage_failure_rolls_back_receipt_and_denial_together(self):
        for method in ("authority_head", "transition_mqtt_message", "append_journal", "enqueue_outbox"):
            with self.subTest(method=method), patch.object(self.store, method, side_effect=StoreError("synthetic failure")):
                with self.assertRaises(StoreError):
                    await self.ingress.handle(TOPIC, wire(self.command), now=NOW)
            self.assertIsNone(self.store.mqtt_message_record(self.command["message_id"]))
            self.assertEqual(list(self.store.pending_outbox(10)), [])
        self.assert_no_physical_evidence()

    async def test_mqtt_then_https_deduplicates_denial_and_advances_cursor(self):
        await self.assert_transport_order("mqtt")

    async def test_https_then_mqtt_deduplicates_denial_and_advances_cursor(self):
        await self.assert_transport_order("https")

    async def assert_transport_order(self, first_transport):
        api = FakeCentralApi()
        await api.connect()
        api.inject_command(self.command, "cursor-" + first_transport)
        catch_up = CatchUpCoordinator(store=self.store, central_api=api, ingress=self.ingress,
                                      site_key=SITE, device_key=DEVICE)
        try:
            if first_transport == "mqtt":
                await self.ingress.handle(TOPIC, wire(self.command), now=NOW)
            result = await catch_up.pull_once(now=NOW)
            expected = (0, 1) if first_transport == "mqtt" else (1, 0)
            self.assertEqual((result.inserted, result.duplicates), expected)
            duplicate = await self.ingress.handle(TOPIC, wire(self.command), now=NOW)
            self.assertEqual((duplicate.disposition, duplicate.status), ("duplicate", "rejected"))
            self.assertEqual(self.store.metadata("sync.commands.cursor.v1"), "cursor-" + first_transport)
        finally:
            await api.close()
        self.assert_no_physical_evidence()

    async def test_consumer_acknowledges_only_after_durable_denial_and_handles_invalid_v2(self):
        bus = FakeMessageBus()
        session = MqttMessageBusSession(bus=bus, ingress=self.ingress, store=self.store)
        await session.connect()
        await bus.inject(TOPIC, wire(self.command))
        await bus.inject(TOPIC, wire({**self.command, "unexpected": True}))
        original_ack = bus.acknowledge
        handle = self.ingress.handle

        async def timed_handle(topic, body):
            return await handle(topic, body, now=NOW)

        async def inspect_ack(message):
            self.assertEqual(self.store.mqtt_message_record(self.command["message_id"])["status"], "rejected")
            self.assertEqual(len([item for item in self.store.pending_outbox(100) if item["topic"] == "command_rejected"]), 1)
            await original_ack(message)
            if len(bus.acknowledged) == 2:
                await bus.disconnect()

        with patch.object(bus, "acknowledge", side_effect=inspect_ack), patch.object(self.ingress, "handle", side_effect=timed_handle):
            await session.wait_until_disconnected()
        self.assertEqual(bus.acknowledged, [1, 2])
        self.assert_no_physical_evidence()
