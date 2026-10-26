import base64
from datetime import datetime
from email.message import Message
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request

from hydrobox_edge.adapters.https import HttpsCentralApi
from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.catch_up_coordinator import CatchUpCoordinator
from hydrobox_edge.application.mqtt_ingress import MqttIntentIngress
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.config import EdgeConfig
from hydrobox_edge.domain.errors import TransientAdapterError
from hydrobox_edge.domain.local_command_registration import validate_receipt, intent_hash
from hydrobox_edge.domain import control_authority as authority
from hydrobox_edge.domain.sync_v1 import SyncContractError, canonical_json


ENABLED = os.environ.get("HYDROBOX_SYNC_CROSS_REPO_INTEGRATION") == "1"
DESKTOP_ROOT = Path(__file__).resolve().parents[3]
WEB_ROOT = Path(
    os.environ.get("HYDROBOX_SYNC_TEST_WEB_ROOT", DESKTOP_ROOT.parent / "Web")
)
PHP = os.environ.get("HYDROBOX_SYNC_TEST_PHP", "php")
BRIDGE_SCRIPT = WEB_ROOT / "scripts" / "sync-v1-test-bridge.php"
SITE_KEY = "university-lab"
DEVICE_KEY = "edge_main"
NOW_ISO = "2026-09-09T09:00:00.000Z"
TEST_TOKEN = "hydrobox-sync-v1-test-token"


class _BridgeResponse:
    def __init__(self, *, status: int, headers: Message, body: bytes):
        self._status = status
        self.headers = headers
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def getcode(self):
        return self._status

    def read(self, amount):
        return self._body[:amount]


class _LaravelBridge:
    def __init__(self):
        if not BRIDGE_SCRIPT.is_file():
            raise unittest.SkipTest(f"Web Sync v1 bridge is unavailable: {BRIDGE_SCRIPT}")
        if not (WEB_ROOT / "vendor" / "autoload.php").is_file():
            raise unittest.SkipTest("Web vendor dependencies are unavailable")
        self._process = subprocess.Popen(
            [PHP, str(BRIDGE_SCRIPT)],
            cwd=WEB_ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self._lock = threading.Lock()
        self.snapshot()

    def request(self, request):
        parsed = urlsplit(request.full_url)
        return self._exchange(
            {
                "operation": "request",
                "method": request.method,
                "path": parsed.path + (f"?{parsed.query}" if parsed.query else ""),
                "headers": dict(request.header_items()),
                "body_base64": base64.b64encode(request.data or b"").decode("ascii"),
            }
        )

    def snapshot(self):
        return self._exchange({"operation": "snapshot"})["snapshot"]

    def close(self):
        if self._process.poll() is not None:
            return
        try:
            self._exchange({"operation": "shutdown"})
            self._process.wait(timeout=3)
        except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
            self._process.terminate()
            self._process.wait(timeout=3)

    def _exchange(self, message):
        with self._lock:
            if self._process.stdin is None or self._process.stdout is None:
                raise AssertionError("Laravel bridge pipes are unavailable")
            self._process.stdin.write(
                json.dumps(message, separators=(",", ":"), allow_nan=False) + "\n"
            )
            self._process.stdin.flush()
            line = self._process.stdout.readline()
            if not line:
                detail = ""
                if self._process.poll() is not None and self._process.stderr is not None:
                    detail = self._process.stderr.read().strip()
                raise AssertionError(f"Laravel bridge stopped unexpectedly: {detail}")
            result = json.loads(line)
            if result.get("ok") is not True:
                raise AssertionError(
                    f"Laravel bridge failed: {result.get('error_type')}: {result.get('error')}"
                )
            return result


class _BridgeOpener:
    def __init__(self, bridge: _LaravelBridge):
        self.bridge = bridge
        self.drop_response_after_send = False

    def open(self, request, *, timeout):
        del timeout
        result = self.bridge.request(request)
        if self.drop_response_after_send:
            self.drop_response_after_send = False
            raise URLError("injected response loss after backend commit")
        status = int(result["status"])
        body = base64.b64decode(result["body_base64"], validate=True)
        headers = Message()
        for name, value in result["headers"].items():
            headers.add_header(name, value)
        if not 200 <= status < 300:
            raise HTTPError(request.full_url, status, "bridge response", headers, None)
        return _BridgeResponse(status=status, headers=headers, body=body)


@unittest.skipUnless(ENABLED, "explicit Edge-Web Sync v1 harness only")
class SyncWebCrossRepoHarnessTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="hydrobox-sync-v1-")
        root = Path(self.directory.name)
        self.database_path = root / "edge.sqlite3"
        self.ca_file = root / "test-ca.pem"
        self.credential_file = root / "credential"
        self.ca_file.write_text("test-only transport bridge", encoding="ascii")
        self.credential_file.write_text(TEST_TOKEN + "\n", encoding="ascii")
        self.bridge = _LaravelBridge()
        self.opener = _BridgeOpener(self.bridge)
        self.config = EdgeConfig.from_environment(
            {
                "HYDROBOX_EDGE_SITE_ID": SITE_KEY,
                "HYDROBOX_EDGE_DEVICE_ID": DEVICE_KEY,
                "HYDROBOX_EDGE_ENVIRONMENT": "test",
                "HYDROBOX_EDGE_STATE_DIR": str(root / "state"),
                "HYDROBOX_EDGE_CENTRAL_API_ADAPTER": "https",
                "HYDROBOX_EDGE_API_BASE_URL": "https://hydrobox.test",
                "HYDROBOX_EDGE_API_CA_FILE": str(self.ca_file),
                "HYDROBOX_EDGE_API_CREDENTIAL_FILE": str(self.credential_file),
                "HYDROBOX_EDGE_API_REQUEST_TIMEOUT_SECONDS": "5",
            }
        )
        self.api = HttpsCentralApi(self.config, opener=self.opener)
        await self.api.connect()
        self.clock = FakeClock(
            datetime.fromisoformat(NOW_ISO.replace("Z", "+00:00"))
        )
        self.store = self._open_store(self.database_path)

    async def asyncTearDown(self):
        await self.api.close()
        self.store.close()
        self.bridge.close()
        self.directory.cleanup()

    async def test_local_registration_lost_response_returns_receipt_without_dispatch(self):
        fixtures = json.loads((
            DESKTOP_ROOT / "protocol/local-command/v1/golden_registrations.json"
        ).read_text(encoding="utf-8"))
        intent = fixtures["valid"][0]["registration"]
        intent["admitted_at"] = NOW_ISO
        request = Request(
            f"https://hydrobox.test/api/v1/sites/{SITE_KEY}/sync/local-commands",
            data=canonical_json(intent).encode("ascii"), method="POST",
            headers={
                "Authorization": f"Bearer {TEST_TOKEN}",
                "Content-Type": "application/json",
                "Idempotency-Key": intent["command_uuid"],
            },
        )
        self.opener.drop_response_after_send = True
        with self.assertRaises(URLError):
            self.opener.open(request, timeout=5)
        with self.opener.open(request, timeout=5) as response:
            self.assertEqual(response.getcode(), 200)
            receipt = json.loads(response.read(4096))["data"]
        validate_receipt(receipt, registration=intent)
        self.assertEqual(receipt["status"], "duplicate")
        snapshot = self.bridge.snapshot()
        self.assertEqual(snapshot["local_registrations"], 1)
        self.assertEqual(snapshot["command_count"], 3)
        self.assertEqual(snapshot["mqtt_outbox_count"], 0)
        self.assertEqual(snapshot["fan_desired_state"], 0)
        self.assertIsNone(self.store.command_record(intent["command_uuid"]))

    async def test_sync_registers_original_fact_before_result_after_response_loss_and_restart(self):
        fixtures = json.loads((DESKTOP_ROOT / "protocol/local-command/v1/golden_registrations.json").read_text(encoding="utf-8"))
        intent = fixtures["valid"][1]["registration"]
        intent["actuator_key"] = "fan"
        intent["admitted_at"] = NOW_ISO
        uuid = intent["command_uuid"]
        original = {"local_registration": intent, "local_intent_hash": intent_hash(intent), "local_site_key": SITE_KEY}
        with self.store.transaction():
            self.store.register_command(uuid, original, origin="smart_rule", actuator_key="fan")
        result_id = self.store.enqueue_outbox("command_result", {
            "command_uuid": uuid, "status": "expired", "code": "COMMAND_EXPIRED_LOCAL", "uptime_ms": 100,
        }, f"command:{uuid}:expired")
        self.opener.drop_response_after_send = True
        result = await self._sync(self.store).flush_once()
        self.assertEqual(result.attempted, 0)
        self.assertEqual(self.bridge.snapshot()["local_registrations"], 1)
        self.assertEqual(self.bridge.snapshot()["sync_events"], 0)
        self.assertEqual(self.store.outbox_record(result_id)["attempts"], 0)
        self.store.close()
        self.store = self._open_store(self.database_path)
        self.clock.advance_ms(1_000)
        result = await self._sync(self.store).flush_once()
        self.assertEqual((result.accepted, result.rejected), (1, 0))
        saved = self.store.local_command_registration(uuid)
        self.assertEqual(saved["receipt"]["status"], "duplicate")
        validate_receipt(saved["receipt"], registration=intent)
        self.assertEqual(self.bridge.snapshot()["local_registrations"], 1)
        self.assertEqual(self.bridge.snapshot()["sync_events"], 1)
        self.assertEqual(self.bridge.snapshot()["mqtt_outbox_count"], 0)
        self.assertEqual(self.bridge.snapshot()["fan_desired_state"], 0)
        self.assertEqual(self.store.command_record(uuid)["payload"], original)
        self.assertEqual(self.store.command_attempt_count(uuid), 0)

    async def test_reconciles_catch_up_retry_restart_duplicates_and_mixed_receipts(self):
        catch_up = self._catch_up(self.store)
        first_page = await catch_up.pull_once(now=self.clock.now_utc())
        self.assertEqual(
            (first_page.received, first_page.inserted, first_page.duplicates),
            (2, 2, 0),
        )
        self.assertTrue(first_page.cursor_advanced)
        durable_cursor = self.store.metadata("sync.commands.cursor.v1")
        self.assertIsInstance(durable_cursor, str)
        first_idempotency = self.store.outbox_record(1)["idempotency_key"]

        self.store.close()
        self.store = self._open_store(self.database_path)
        repeated_page = await self._catch_up(self.store).pull_once(
            now=self.clock.now_utc()
        )
        self.assertEqual(repeated_page, type(repeated_page)(0, 0, 0, False))
        self.assertEqual(self.store.metadata("sync.commands.cursor.v1"), durable_cursor)

        self.opener.drop_response_after_send = True
        with self.assertRaises(TransientAdapterError):
            await self._sync(self.store).flush_once()
        self.assertEqual(self.bridge.snapshot()["sync_events"], 2)
        pending = list(self.store.pending_outbox(10))
        self.assertEqual([item["attempts"] for item in pending], [1, 1])

        self.store.close()
        self.clock.advance_ms(1_000)
        self.store = self._open_store(self.database_path)
        duplicate = await self._sync(self.store).flush_once()
        self.assertEqual(
            (duplicate.accepted, duplicate.duplicate, duplicate.rejected),
            (0, 2, 0),
        )
        self.assertEqual(list(self.store.pending_outbox(10)), [])

        replacement = self._open_store(Path(self.directory.name) / "replacement.sqlite3")
        try:
            for index in range(2):
                item_id = replacement.enqueue_outbox(
                    "health", self._health("ready"), f"placeholder:{index}"
                )
                replacement.mark_outbox_sent(item_id)
            conflict_id = replacement.enqueue_outbox(
                "health", self._health("degraded"), first_idempotency
            )
            accepted_id = replacement.enqueue_outbox(
                "health", self._health("ready"), "health:new-after-conflict"
            )

            mixed = await self._sync(replacement).flush_once()

            self.assertEqual(
                (mixed.accepted, mixed.duplicate, mixed.rejected),
                (1, 0, 1),
            )
            conflict = replacement.outbox_record(conflict_id)
            accepted = replacement.outbox_record(accepted_id)
            self.assertEqual(conflict["receipt_status"], "rejected")
            self.assertEqual(
                conflict["receipt"]["error"]["code"], "sync.event_payload_conflict"
            )
            self.assertEqual(accepted["receipt_status"], "accepted")
        finally:
            replacement.close()

        snapshot = self.bridge.snapshot()
        self.assertEqual(snapshot["sync_batches"], 2)
        self.assertEqual(snapshot["sync_events"], 3)
        self.assertEqual(snapshot["sync_receipts"], 3)
        self.assertEqual(snapshot["command_status"], "sent")
        self.assertEqual(snapshot["dosing_status"], "pending")

    async def test_unknown_command_result_rejection_survives_lost_response_and_restart(self):
        command_uuid = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        # Match the Laravel bridge clock; do not invent a local receipt transport.
        with patch(
            "hydrobox_edge.adapters.sqlite.event_store._utc_now", return_value=NOW_ISO
        ):
            item_id = self.store.enqueue_outbox(
                "command_result",
                {
                    "command_uuid": command_uuid,
                    "status": "expired",
                    "code": "COMMAND_EXPIRED_LOCAL",
                    "uptime_ms": 100,
                },
                f"command:{command_uuid}:expired",
            )
        self.opener.drop_response_after_send = True
        with self.assertRaises(TransientAdapterError):
            await self._sync(self.store).flush_once()
        self.assertEqual(self.bridge.snapshot()["sync_events"], 0)
        self.assertEqual(self.bridge.snapshot()["sync_receipts"], 1)
        self.assertEqual(self.store.outbox_record(item_id)["status"], "pending")

        self.store.close()
        self.clock.advance_ms(1_000)
        self.store = self._open_store(self.database_path)
        result = await self._sync(self.store).flush_once()

        self.assertEqual(
            (result.accepted, result.duplicate, result.rejected), (0, 0, 1)
        )
        record = self.store.outbox_record(item_id)
        self.assertEqual(record["receipt_status"], "rejected")
        self.assertEqual(record["receipt"]["error"]["code"], "sync.event_payload_conflict")
        self.assertEqual(list(self.store.pending_outbox(10)), [])
        self.assertEqual((await self._sync(self.store).flush_once()).attempted, 0)
        self.assertIsNone(self.store.command_record(command_uuid))
        snapshot = self.bridge.snapshot()
        self.assertEqual(
            (snapshot["sync_batches"], snapshot["sync_events"], snapshot["sync_receipts"]),
            (1, 0, 1),
        )
        self.assertEqual(snapshot["command_status"], "pending")
        self.assertEqual(snapshot["dosing_status"], "pending")

    async def test_authority_receipt_loss_restart_and_return_never_replay_local_control(self):
        changes = json.loads((DESKTOP_ROOT / "protocol/control-authority/v1/golden_authority.json").read_text())["valid"]
        initial = {**changes[0]["change"], "site_key": SITE_KEY, "occurred_at": NOW_ISO}
        local = {**changes[1]["change"], "site_key": SITE_KEY, "occurred_at": NOW_ISO}
        returned = {**changes[3]["change"], "site_key": SITE_KEY, "occurred_at": NOW_ISO,
                    "previous_change_uuid": local["change_uuid"]}
        intent = json.loads((DESKTOP_ROOT / "protocol/local-command/v1/golden_registrations.json").read_text())["valid"][0]["registration"]
        intent.update(command_uuid=local["command_uuid"], admitted_at=NOW_ISO)
        with self.store.transaction():
            self.store.record_authority_change(initial)
            self.store.register_command(intent["command_uuid"], {
                "local_registration": intent, "local_intent_hash": intent_hash(intent), "local_site_key": SITE_KEY,
            }, origin="local_recovery", actuator_key="fan")
            self.store.record_authority_change(local)
            self.store.record_authority_change(returned)
        with patch("hydrobox_edge.adapters.sqlite.event_store._utc_now", return_value=NOW_ISO):
            result_id = self.store.enqueue_outbox("command_result", {
                "command_uuid": intent["command_uuid"], "status": "expired", "code": "COMMAND_EXPIRED_LOCAL", "uptime_ms": 100,
            }, "authority-result:expired")
        publish = self.api.register_control_authority

        async def lose_response(change):
            self.opener.drop_response_after_send = True
            return await publish(change)

        with patch.object(self.api, "register_control_authority", side_effect=lose_response):
            await self._sync(self.store).flush_once()
        snapshot = self.bridge.snapshot()
        self.assertEqual(snapshot["authority_changes"], 1)
        self.assertEqual(snapshot["local_registrations"], 1)
        self.assertEqual(self.store.outbox_record(result_id)["attempts"], 0)
        self.store.close()
        self.store = self._open_store(self.database_path)
        self.clock.advance_ms(1000)
        await self._sync(self.store).flush_once()
        receipt = self.store.authority_publication(initial["change_uuid"])["receipt"]
        authority.validate_receipt(receipt, change=initial)
        self.assertEqual(receipt["status"], "duplicate")
        await self._sync(self.store).flush_once()
        self.assertEqual(self.store.outbox_record(result_id)["receipt_status"], "accepted")
        await self._sync(self.store).flush_once()
        snapshot = self.bridge.snapshot()
        self.assertEqual(snapshot["authority_changes"], 3)
        self.assertEqual(snapshot["fan_authority"], returned["change_uuid"])
        old = await self.api.register_control_authority(initial)
        self.assertEqual(old["status"], "duplicate")
        self.assertEqual(self.bridge.snapshot()["fan_authority"], returned["change_uuid"])
        self.assertEqual(snapshot["command_count"], 3)
        self.assertEqual(snapshot["mqtt_outbox_count"], 0)
        self.assertEqual(snapshot["fan_desired_state"], 0)
        self.assertEqual(self.store.command_attempt_count(intent["command_uuid"]), 0)
        self.assertIsNone(self.store.reported_state("fan"))

    def _open_store(self, path):
        store = SQLiteEventStore(path)
        store.open()
        return store

    async def test_v2_feed_preserves_original_authority_and_durable_ingress_never_downgrades_it(self):
        changes = json.loads((DESKTOP_ROOT / "protocol/control-authority/v1/golden_authority.json").read_text())["valid"]
        initial = {**changes[0]["change"], "site_key": SITE_KEY, "occurred_at": NOW_ISO}
        local = {**changes[1]["change"], "site_key": SITE_KEY, "occurred_at": NOW_ISO}
        returned = {**changes[3]["change"], "site_key": SITE_KEY, "occurred_at": NOW_ISO,
                    "previous_change_uuid": local["change_uuid"]}
        await self.api.register_control_authority(initial)
        command_uuid = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
        self.bridge._exchange({"operation": "create_authority_command", "command": {
            "command_uuid": command_uuid, "actuator_key": "fan", "command_key": "set_state",
            "target_state": 1, "expires_at": "2026-09-09T09:01:00.000Z",
        }})
        page, _ = await self.api.fetch_commands(None)
        original = next(item for item in page if item["message_id"] == command_uuid)
        topic = authority.fenced_command_topic(SITE_KEY, DEVICE_KEY)
        authority.authorize_fenced_command(topic, original, current=initial, now=self.clock.now_utc())
        self.assertEqual(original["authority_change_uuid"], initial["change_uuid"])
        intent = json.loads((DESKTOP_ROOT / "protocol/local-command/v1/golden_registrations.json").read_text())["valid"][0]["registration"]
        intent.update(command_uuid=local["command_uuid"], admitted_at=NOW_ISO)
        await self.api.register_local_command(intent, site_key=SITE_KEY)
        await self.api.register_control_authority(local)
        await self.api.register_control_authority(returned)
        later, _ = await self.api.fetch_commands(None)
        self.assertEqual(next(item for item in later if item["message_id"] == command_uuid), original)
        with self.assertRaises(SyncContractError):
            authority.authorize_fenced_command(topic, original, current=returned, now=self.clock.now_utc())
        with self.store.transaction():
            self.store.record_authority_change(initial)
            self.store.register_command(intent["command_uuid"], {
                "local_registration": intent, "local_intent_hash": intent_hash(intent), "local_site_key": SITE_KEY,
            }, origin="local_recovery", actuator_key="fan")
            self.store.record_authority_change(local)
            self.store.record_authority_change(returned)
        ingress = MqttIntentIngress(store=self.store, site_key=SITE_KEY, device_key=DEVICE_KEY)
        catch_up = CatchUpCoordinator(store=self.store, central_api=self.api, ingress=ingress,
                                      site_key=SITE_KEY, device_key=DEVICE_KEY)
        result = await catch_up.pull_once(now=self.clock.now_utc())
        self.assertTrue(result.cursor_advanced)
        self.assertEqual(self.store.mqtt_message_record(command_uuid)["status"], "rejected")
        # Lost response/restart retains the same receipt; no physical command
        # or fabricated uptime/ACK can be inferred from transport reception.
        body = self.store.mqtt_message_record(command_uuid)["payload"]
        self.store.close()
        self.store = self._open_store(self.database_path)
        repeated = await MqttIntentIngress(store=self.store, site_key=SITE_KEY, device_key=DEVICE_KEY).handle(
            topic, body, now=self.clock.now_utc())
        self.assertEqual((repeated.disposition, repeated.status), ("duplicate", "rejected"))
        self.assertIsNone(self.store.command_record(command_uuid))
        self.assertIsNotNone(self.store.metadata("sync.commands.cursor.v1"))
        self.assertIsNone(self.store.reported_state("fan"))
        snapshot = self.bridge.snapshot()
        self.assertEqual(snapshot["fan_authority"], returned["change_uuid"])
        self.assertEqual(snapshot["mqtt_outbox_count"], 0)

        sent = []
        ingest = self.api.ingest_events

        async def send(batch):
            sent.append(json.loads(json.dumps(batch)))
            return await ingest(batch)

        async def lose_response(batch):
            self.opener.drop_response_after_send = True
            return await send(batch)

        with patch.object(self.api, "ingest_events", side_effect=lose_response):
            with self.assertRaises(TransientAdapterError):
                await self._sync(self.store).flush_once()
        snapshot = self.bridge.snapshot()
        self.assertEqual(snapshot["command_states"][command_uuid], "failed")
        self.assertEqual(snapshot["command_errors"][command_uuid], "CONTROL_AUTHORITY_CONFLICT")
        self.assertIsNone(snapshot["command_acknowledged_at"][command_uuid])
        self.store.close()
        self.store = self._open_store(self.database_path)
        self.clock.advance_ms(2_000)
        with patch.object(self.api, "ingest_events", side_effect=send):
            retried = await self._sync(self.store).flush_once()
        self.assertGreater(retried.duplicate, 0)
        self.assertEqual(sent[0], sent[1])
        self.assertTrue(any(event["event_type"] == "command.rejected" for event in sent[0]["events"]))
        after = self.bridge.snapshot()
        self.assertEqual(after["sync_events"], snapshot["sync_events"])
        self.assertEqual(after["command_states"][command_uuid], "failed")
        self.assertEqual(after["fan_desired_state"], snapshot["fan_desired_state"])
        self.assertEqual(after["mqtt_outbox_count"], 0)
        self.assertIsNone(self.store.command_record(command_uuid))
        self.assertIsNone(self.store.reported_state("fan"))

    def _catch_up(self, store):
        return CatchUpCoordinator(
            store=store,
            central_api=self.api,
            ingress=MqttIntentIngress(
                store=store, site_key=SITE_KEY, device_key=DEVICE_KEY
            ),
            site_key=SITE_KEY,
            device_key=DEVICE_KEY,
        )

    def _sync(self, store):
        return SyncCoordinator(
            store=store,
            central_api=self.api,
            mapper=SyncV1EventMapper(
                store=store, site_key=SITE_KEY, device_key=DEVICE_KEY
            ),
            clock=self.clock,
            random_unit=lambda: 0.5,
            jitter_ratio=0,
        )

    @staticmethod
    def _health(status):
        return {
            "status": "ready" if status == "ready" else "degraded_remote",
            "observed_at": NOW_ISO,
            "components": [
                {
                    "component_key": "remote_api",
                    "state": "online" if status == "ready" else "degraded",
                    "detail_code": "ONLINE" if status == "ready" else "RETRYING",
                    "updated_at": NOW_ISO,
                }
            ],
        }


if __name__ == "__main__":
    unittest.main()
