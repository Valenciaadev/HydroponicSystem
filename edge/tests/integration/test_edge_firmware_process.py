import asyncio
import os
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.serial.physical_link import PhysicalLink
from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec
from hydrobox_edge.adapters.simulation import SystemClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.command_coordinator import CommandCoordinator
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.domain.commands import CommandOperation, PhysicalCommand
from tests.support import FirmwareProcessSerialTransport


HOST_PEER = os.environ.get("HYDROBOX_FIRMWARE_HOST_PEER")


async def eventually(predicate, timeout=5.0):
    async def wait():
        while not predicate():
            await asyncio.sleep(0.005)

    await asyncio.wait_for(wait(), timeout)


@unittest.skipUnless(HOST_PEER, "HYDROBOX_FIRMWARE_HOST_PEER is not configured")
class EdgeFirmwareProcessTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.clock = SystemClock()
        self.transport = FirmwareProcessSerialTransport(Path(HOST_PEER or ""))
        self.session = PhysicalSession(
            "11111111-1111-4111-8111-111111111111",
            clock=self.clock,
            codec=ProtocolV1Codec(),
            session_id_factory=lambda: "66666666-6666-4666-8666-666666666666",
        )
        self.link = PhysicalLink(
            transport=self.transport,
            session=self.session,
            store=self.store,
            poll_seconds=0.005,
        )
        await self.link.connect()
        await asyncio.wait_for(self.link.handshake(), 5)
        self.coordinator = CommandCoordinator(
            serial=self.link, store=self.store, session=self.session
        )

    async def asyncTearDown(self):
        await self.link.close()
        self.store.close()
        self.directory.cleanup()

    async def test_set_state_preserves_uuid_and_projects_only_physical_evidence(self):
        command = PhysicalCommand(
            "22222222-2222-4222-8222-222222222222",
            CommandOperation.SET_STATE,
            actuator_key="fan",
            state=1,
        )

        first = await self.coordinator.submit(command, ttl_ms=2_000)
        await eventually(
            lambda: self.store.command_record(command.command_uuid)["status"] == "completed"
        )

        self.assertTrue(first.sent)
        self.assertEqual(self.store.command_attempt_count(command.command_uuid), 1)
        event_types = [
            item["event_type"]
            for item in self.store.journal_events()
            if item["aggregate_id"] == command.command_uuid
        ]
        self.assertLess(event_types.index("command.accepted"), event_types.index("command.completed"))
        pending = list(self.store.pending_outbox(100))
        result = [item for item in pending if item["topic"] == "command_result"]
        states = [item for item in pending if item["topic"] == "reported_state"]
        self.assertEqual(result[0]["payload"]["command_uuid"], command.command_uuid)
        self.assertEqual(result[0]["payload"]["status"], "completed")
        self.assertEqual(states[-1]["payload"]["command_uuid"], command.command_uuid)
        self.assertEqual(states[-1]["payload"]["state"], 1)
        self.assertEqual(states[-1]["payload"]["basis"], "output_applied")

        retry = await self.coordinator.submit(command, ttl_ms=2_000)
        self.assertFalse(retry.sent)
        self.assertEqual(retry.status, "completed")
        self.assertEqual(self.store.command_attempt_count(command.command_uuid), 1)

    async def test_run_for_reports_on_then_off_before_terminal_convergence(self):
        command = PhysicalCommand(
            "33333333-3333-4333-8333-333333333333",
            CommandOperation.RUN_FOR,
            actuator_key="flora_micro_pump",
            duration_ms=20,
        )

        await self.coordinator.submit(command, ttl_ms=3_000)
        await eventually(
            lambda: self.store.command_record(command.command_uuid)["status"] == "completed",
            timeout=4.0,
        )

        states = [
            item["payload"]
            for item in self.store.pending_outbox(100)
            if item["topic"] == "reported_state"
            and item["payload"].get("command_uuid") == command.command_uuid
        ]
        self.assertGreaterEqual(len(states), 2)
        self.assertEqual([states[0]["state"], states[-1]["state"]], [1, 0])
        self.assertEqual(states[0]["basis"], "output_applied")
        self.assertEqual(states[-1]["basis"], "safe_state_applied")


if __name__ == "__main__":
    unittest.main()
