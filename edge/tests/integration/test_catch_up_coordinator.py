import json
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.simulation import FakeCentralApi
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.catch_up_coordinator import CatchUpCoordinator
from hydrobox_edge.application.mqtt_ingress import MqttIntentIngress
from hydrobox_edge.domain.errors import ProtocolViolation


FIXTURES = (
    Path(__file__).resolve().parents[3]
    / "protocol"
    / "mqtt"
    / "v1"
    / "fixtures"
    / "golden_messages.json"
)


class MissingCursorApi(FakeCentralApi):
    async def fetch_commands(self, cursor):
        return [self.command], ""


class StalledCursorApi(FakeCentralApi):
    async def fetch_commands(self, cursor):
        return [self.command], cursor


class CatchUpCoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.api = FakeCentralApi()
        await self.api.connect()
        self.ingress = MqttIntentIngress(
            store=self.store,
            site_key="university-lab",
            device_key="edge-main",
        )
        self.catch_up = CatchUpCoordinator(
            store=self.store,
            central_api=self.api,
            ingress=self.ingress,
            site_key="university-lab",
            device_key="edge-main",
        )
        fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
        self.command = fixtures["valid"][0]["payload"]
        self.dosing = fixtures["valid"][2]["payload"]

    async def asyncTearDown(self) -> None:
        await self.api.close()
        self.store.close()
        self.directory.cleanup()

    async def test_persists_the_whole_feed_before_advancing_cursor(self) -> None:
        self.api.inject_command(self.command, "cursor-1")
        self.api.inject_command(self.dosing, "cursor-2")

        result = await self.catch_up.pull_once()

        self.assertEqual((result.received, result.inserted, result.duplicates), (2, 2, 0))
        self.assertTrue(result.cursor_advanced)
        self.assertEqual(self.store.metadata("sync.commands.cursor.v1"), "cursor-2")
        self.assertEqual(
            [item["message_id"] for item in self.store.pending_mqtt_messages(10)],
            [self.command["message_id"]],
        )
        self.assertEqual(
            self.store.mqtt_message_record(self.dosing["message_id"])["status"],
            "pending_calibration",
        )
        receipts = {
            item["topic"]: item["payload"] for item in self.store.pending_outbox(10)
        }
        self.assertEqual(receipts["command_received"]["transport"], "https")
        self.assertEqual(receipts["dosing_received"]["transport"], "https")

        repeated = await self.catch_up.pull_once()
        self.assertEqual(repeated, type(repeated)(0, 0, 0, False))
        self.assertEqual(self.store.metadata("sync.commands.cursor.v1"), "cursor-2")

    async def test_partial_page_failure_keeps_cursor_and_retry_deduplicates(self) -> None:
        invalid = dict(self.dosing)
        invalid["device_key"] = "edge-other"
        self.api.inject_command(self.command, "cursor-1")
        self.api.inject_command(invalid, "cursor-2")

        with self.assertRaisesRegex(ProtocolViolation, "identity"):
            await self.catch_up.pull_once()
        self.assertIsNone(self.store.metadata("sync.commands.cursor.v1"))
        self.assertIsNotNone(self.store.mqtt_message_record(self.command["message_id"]))

        await self.api.close()
        retry_api = FakeCentralApi()
        await retry_api.connect()
        retry_api.inject_command(self.command, "cursor-1")
        retry_api.inject_command(self.dosing, "cursor-2")
        retry = CatchUpCoordinator(
            store=self.store,
            central_api=retry_api,
            ingress=self.ingress,
            site_key="university-lab",
            device_key="edge-main",
        )
        try:
            result = await retry.pull_once()
        finally:
            await retry_api.close()
        self.assertEqual((result.received, result.inserted, result.duplicates), (2, 1, 1))
        self.assertEqual(self.store.metadata("sync.commands.cursor.v1"), "cursor-2")

    async def test_rejects_invalid_cursor_progress_without_local_mutation(self) -> None:
        invalid_api = MissingCursorApi()
        invalid_api.command = self.command
        await invalid_api.connect()
        catch_up = CatchUpCoordinator(
            store=self.store,
            central_api=invalid_api,
            ingress=self.ingress,
            site_key="university-lab",
            device_key="edge-main",
        )
        try:
            with self.assertRaisesRegex(ProtocolViolation, "next cursor"):
                await catch_up.pull_once()
        finally:
            await invalid_api.close()
        self.assertIsNone(self.store.metadata("sync.commands.cursor.v1"))
        self.assertIsNone(self.store.mqtt_message_record(self.command["message_id"]))

    async def test_rejects_a_nonempty_page_that_does_not_advance(self) -> None:
        self.store.set_metadata("sync.commands.cursor.v1", "cursor-1")
        stalled_api = StalledCursorApi()
        stalled_api.command = self.command
        await stalled_api.connect()
        catch_up = CatchUpCoordinator(
            store=self.store,
            central_api=stalled_api,
            ingress=self.ingress,
            site_key="university-lab",
            device_key="edge-main",
        )
        try:
            with self.assertRaisesRegex(ProtocolViolation, "advance its cursor"):
                await catch_up.pull_once()
        finally:
            await stalled_api.close()
        self.assertEqual(self.store.metadata("sync.commands.cursor.v1"), "cursor-1")
        self.assertIsNone(self.store.mqtt_message_record(self.command["message_id"]))


if __name__ == "__main__":
    unittest.main()
