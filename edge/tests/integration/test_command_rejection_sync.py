"""Pre-dispatch decisions survive storage, transport retries and old terminal rows."""

from copy import deepcopy
from datetime import datetime, timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from hydrobox_edge.adapters.simulation import FakeCentralApi, FakeClock, FakeMessageBus
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.command_rejections import original_rejection, rejection_key
from hydrobox_edge.application.mqtt_ingress import MqttIntentIngress
from hydrobox_edge.application.mqtt_consumer import MqttMessageBusSession
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain.control_authority import fenced_command_topic
from hydrobox_edge.domain.errors import StoreError, TransientAdapterError
from hydrobox_edge.domain.sync_v1 import SyncContractError


ROOT = Path(__file__).parents[3]
FIXTURE = json.loads((ROOT / "protocol/control-authority/v1/golden_authority.json").read_text())
NOW = datetime.fromisoformat(FIXTURE["now"].replace("Z", "+00:00"))
SITE, DEVICE = "site_main", "edge_main"
TOPIC = fenced_command_topic(SITE, DEVICE)


def timestamp(value):
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


class CommandRejectionSyncTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)
        self.store.open()
        self.command = deepcopy(FIXTURE["command"])
        self.clock = FakeClock(NOW)
        self.api = FakeCentralApi()

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def mapper(self, **overrides):
        return SyncV1EventMapper(store=self.store, site_key=overrides.get("site_key", SITE), device_key=DEVICE)

    def sync(self):
        return SyncCoordinator(store=self.store, central_api=self.api, mapper=self.mapper(),
                               clock=self.clock, random_unit=lambda: 0.5, jitter_ratio=0)

    def restart(self):
        self.store.close()
        self.store = SQLiteEventStore(self.path)
        self.store.open()

    def body(self, command=None):
        return json.dumps(command or self.command, separators=(",", ":")).encode()

    def old_terminal(self, *, command=None, status="rejected", decision=None, at=None):
        command = command or self.command
        identity = command["message_id"]
        payload = {"message_id": identity, "code": "mqtt.message_expired" if status == "expired" else "sync.authority_conflict",
                   "authority_change_uuid": command["authority_change_uuid"]}
        if decision is not None:
            payload.update(decision)
        with self.store.transaction():
            self.store.register_mqtt_message(identity, TOPIC, self.body(command), command["schema"], command["expires_at"])
            self.store.transition_mqtt_message(identity, status)
            with patch("hydrobox_edge.adapters.sqlite.event_store._utc_now", return_value=timestamp(at or NOW)):
                self.store.append_journal(f"mqtt.message.{status}", payload, aggregate_id=identity)
        return self.store.mqtt_message_record(identity)

    async def test_fresh_denial_is_atomic_and_duplicate_transports_preserve_the_same_event(self):
        ingress = MqttIntentIngress(store=self.store, site_key=SITE, device_key=DEVICE)
        await ingress.handle(TOPIC, self.body(), now=NOW)
        first = self.mapper().pending_batch().batch
        rejected = next(event for event in first["events"] if event["event_type"] == "command.rejected")
        self.assertEqual(rejected["payload"], {
            "command_uuid": self.command["message_id"], "actuator_key": "fan",
            "authority_change_uuid": self.command["authority_change_uuid"],
            "reason": "authority_conflict", "rejected_at": timestamp(NOW),
        })
        self.restart()
        await MqttIntentIngress(store=self.store, site_key=SITE, device_key=DEVICE).handle(
            TOPIC, self.body(), now=NOW + timedelta(days=1), transport="https")
        self.assertEqual(self.mapper().pending_batch().batch, first)
        self.assertEqual(len(list(self.store.pending_outbox(100))), 2)
        self.assertIsNone(self.store.command_record(self.command["message_id"]))

    async def test_expiration_has_no_fake_physical_metadata(self):
        await MqttIntentIngress(store=self.store, site_key=SITE, device_key=DEVICE).handle(
            TOPIC, self.body(), now=NOW + timedelta(days=1))
        events = self.mapper().pending_batch().batch["events"]
        denial = next(event for event in events if event["event_type"] == "command.rejected")
        self.assertEqual(denial["payload"]["reason"], "message_expired")
        self.assertIsNone(denial["causation_uuid"])
        self.assertNotIn("uptime_ms", denial["payload"])
        self.assertIsNone(self.store.reported_state("fan"))

    async def test_outbox_or_journal_failure_rolls_back_receipt_inbox_and_decision(self):
        for operation in ("enqueue_outbox", "append_journal"):
            with self.subTest(operation=operation):
                original = getattr(self.store, operation)

                def fail_rejection(topic, *args, **kwargs):
                    if topic in {"command_rejected", "mqtt.message.rejected"}:
                        raise StoreError("synthetic decision persistence failure")
                    return original(topic, *args, **kwargs)

                with patch.object(self.store, operation, side_effect=fail_rejection):
                    with self.assertRaises(StoreError):
                        await MqttIntentIngress(store=self.store, site_key=SITE, device_key=DEVICE).handle(
                            TOPIC, self.body(), now=NOW)
                self.assertIsNone(self.store.mqtt_message_record(self.command["message_id"]))
                self.assertEqual(list(self.store.pending_outbox(100)), [])
                self.assertEqual(list(self.store.journal_events()), [])

    async def test_historical_decision_is_recovered_automatically_after_restart_without_retiming(self):
        self.old_terminal()
        self.restart()
        self.clock.advance_ms(86_400_000)
        await self.api.connect()
        self.assertEqual((await self.sync().flush_once()).accepted, 1)
        event, = self.api.ingest_calls[0]["events"]
        self.assertEqual(event["occurred_at"], timestamp(NOW))
        self.assertEqual(event["payload"]["authority_change_uuid"], self.command["authority_change_uuid"])
        self.assertEqual(list(self.store.unpublished_mqtt_rejections(1)), [])
        self.assertEqual((await self.sync().flush_once()).attempted, 0)
        self.assertIsNone(self.store.command_record(self.command["message_id"]))

    async def test_historical_selection_filters_received_v1_and_existing_publications_before_limit(self):
        for index in range(8):
            command = deepcopy(self.command)
            identity = str(uuid4())
            command["message_id"] = command["correlation_id"] = command["payload"]["command_uuid"] = identity
            with self.store.transaction():
                self.store.register_mqtt_message(identity, TOPIC, self.body(command),
                                                 command["schema"] if index % 2 else "hydrobox.command-request.v1", command["expires_at"])
                if index % 2 == 0:
                    self.store.transition_mqtt_message(identity, "expired")
        record = self.old_terminal()
        self.assertEqual(list(self.store.unpublished_mqtt_rejections(1)), [record])
        await self.api.connect()
        await self.sync().flush_once(limit=1)
        self.assertEqual(list(self.store.unpublished_mqtt_rejections(1)), [])

    async def test_historical_expiration_preserves_original_journal_time_and_reason(self):
        decided = NOW + timedelta(days=1)
        self.old_terminal(status="expired", at=decided)
        self.restart()
        self.clock.advance_ms(2 * 86_400_000)
        await self.api.connect()
        await self.sync().flush_once()
        event, = self.api.ingest_calls[0]["events"]
        self.assertEqual(event["payload"]["reason"], "message_expired")
        self.assertEqual(event["occurred_at"], timestamp(decided))

    async def test_no_mqtt_ack_if_persisting_the_rejection_outbox_fails(self):
        bus = FakeMessageBus()
        ingress = MqttIntentIngress(store=self.store, site_key=SITE, device_key=DEVICE)
        session = MqttMessageBusSession(bus=bus, ingress=ingress, store=self.store)
        await session.connect()
        await bus.inject(TOPIC, self.body())
        enqueue = self.store.enqueue_outbox
        handle = ingress.handle

        def fail(topic, *args):
            if topic == "command_rejected":
                raise StoreError("synthetic rejection outbox failure")
            return enqueue(topic, *args)

        async def timed(topic, body):
            return await handle(topic, body, now=NOW)

        try:
            with patch.object(self.store, "enqueue_outbox", side_effect=fail), patch.object(ingress, "handle", side_effect=timed):
                with self.assertRaises(StoreError):
                    await session.wait_until_disconnected()
            self.assertEqual(bus.acknowledged, [])
            self.assertIsNone(self.store.mqtt_message_record(self.command["message_id"]))
        finally:
            await bus.disconnect()

    async def test_invalid_historical_evidence_fails_explicitly_and_is_retained(self):
        record = self.old_terminal(decision={"authority_change_uuid": str(uuid4())})
        await self.api.connect()
        with self.assertRaises(StoreError):
            await self.sync().flush_once()
        self.assertEqual(self.store.mqtt_message_record(record["message_id"]), record)
        self.assertEqual(self.api.ingest_calls, [])
        self.assertEqual(list(self.store.pending_outbox(100)), [])

    async def test_mapper_rejects_forged_scope_decision_bytes_or_physically_admitted_uuid(self):
        record = self.old_terminal()
        for kind in ("scope", "hash", "missing-decision", "physical"):
            with self.subTest(kind=kind):
                changed = record
                kwargs = {"site_key": SITE, "device_key": DEVICE}
                if kind == "scope":
                    kwargs["site_key"] = "other_site"
                elif kind == "hash":
                    changed = {**record, "payload_hash": "0" * 64}
                elif kind == "missing-decision":
                    changed = {**record, "status": "expired"}
                else:
                    with self.store.transaction():
                        self.store.register_command(record["message_id"], {"actuator_key": "fan"})
                with self.assertRaises(StoreError):
                    original_rejection(self.store, changed, **kwargs)

    async def test_forged_outbox_cannot_replace_the_original_decision(self):
        record = self.old_terminal()
        payload = dict(original_rejection(self.store, record, site_key=SITE, device_key=DEVICE))
        payload["rejected_at"] = timestamp(NOW + timedelta(seconds=1))
        with self.store.transaction():
            self.store.enqueue_outbox("command_rejected", payload, rejection_key(record["message_id"]))
        with self.assertRaises(StoreError):
            self.mapper().pending_batch()

    async def test_corrupt_authority_is_not_relabelled_as_a_valid_rejection(self):
        error = SyncContractError("sync.control_authority_invalid", "synthetic corrupt authority")
        with patch("hydrobox_edge.application.mqtt_ingress.authorize_fenced_command", side_effect=error):
            with self.assertRaises(StoreError):
                await MqttIntentIngress(store=self.store, site_key=SITE, device_key=DEVICE).handle(
                    TOPIC, self.body(), now=NOW)
        self.assertIsNone(self.store.mqtt_message_record(self.command["message_id"]))
        self.assertEqual(list(self.store.pending_outbox(100)), [])

    async def test_response_loss_retries_same_event_and_persists_permanent_receipt_without_recreation(self):
        self.old_terminal()
        await self.api.connect()
        ingest = self.api.ingest_events

        async def lose_response(batch):
            await ingest(batch)
            raise TransientAdapterError("synthetic lost response")

        with patch.object(self.api, "ingest_events", side_effect=lose_response):
            with self.assertRaises(TransientAdapterError):
                await self.sync().flush_once()
        first = self.api.ingest_calls[0]
        self.restart()
        self.clock.advance_ms(2_000)
        event = first["events"][0]
        self.api.next_ingest_receipts = [{"event_uuid": event["event_uuid"], "status": "rejected",
                                         "received_at": timestamp(NOW), "error": {"code": "sync.event_payload_conflict"}}]
        result = await self.sync().flush_once()
        self.assertEqual(result.rejected, 1)
        self.assertEqual(self.api.ingest_calls[1], first)
        self.assertEqual((await self.sync().flush_once()).attempted, 0)
        self.assertEqual(list(self.store.unpublished_mqtt_rejections(1)), [])
        self.assertIsNone(self.store.command_record(self.command["message_id"]))
