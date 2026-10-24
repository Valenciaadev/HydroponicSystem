import asyncio
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.serial.physical_link import PhysicalLink
from hydrobox_edge.adapters.serial.protocol_v1 import (
    ProtocolV1Codec,
    decode_frame,
    encode_frame,
)
from hydrobox_edge.adapters.simulation import FakeClock, FakeSerialTransport
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.command_coordinator import CommandCoordinator
from hydrobox_edge.application.physical_session import PhysicalSession, SessionPhase
from hydrobox_edge.backoff import ExponentialBackoff
from hydrobox_edge.domain.commands import CommandOperation, PhysicalCommand
from hydrobox_edge.domain.errors import TransientAdapterError
from hydrobox_edge.health import ComponentState, HealthMonitor
from hydrobox_edge.lifecycle import AdapterSupervisor


COMMAND = PhysicalCommand("22222222-2222-4222-8222-222222222222", CommandOperation.ALL_OFF)
SENSOR_UNITS = {"air_humidity": "percent", "air_temperature": "degC", "orp": "mV",
                "ph": "pH", "water_level": "cm", "water_temperature": "degC"}
ACTUATORS = ("fan", "flora_bloom_pump", "flora_grow_pump", "flora_micro_pump", "led_lamp", "water_pump")


class ScriptedSerial(FakeSerialTransport):
    """Peer for integration tests only: handshake responses, never automatic ACK."""

    def __init__(self, *, fragment_size=64, respond=True):
        super().__init__()
        self.fragment_size = fragment_size
        self.respond = respond
        self.boot_id = "0123456789abcdef"
        self.edge_session = None
        self.seq = 0
        self.reader_count = 0
        self.max_readers = 0
        self.hold_commands = False
        self.command_started = asyncio.Event()
        self.release_commands = asyncio.Event()
        self.active_command_writes = 0
        self.max_active_command_writes = 0

    async def emit(self, kind, fields):
        self.seq += 1
        wire = encode_frame(kind, self.seq, fields)
        for start in range(0, len(wire), self.fragment_size):
            await self.inject(wire[start:start + self.fragment_size])

    async def send(self, wire):
        frame = decode_frame(wire)
        if frame.message_type == "COMMAND" and self.hold_commands:
            self.active_command_writes += 1
            self.max_active_command_writes = max(
                self.max_active_command_writes, self.active_command_writes
            )
            self.command_started.set()
            try:
                await self.release_commands.wait()
            finally:
                self.active_command_writes -= 1
        await super().send(wire)
        if not self.respond:
            return
        if frame.message_type == "HELLO":
            self.edge_session = frame.fields["edge_session"]
            await self.emit("READY", {
                "boot_id": self.boot_id, "capability_count": "12", "dedupe_capacity": "64",
                "dedupe_window_ms": "3600000", "device_id": "simulated_controller", "firmware": "1.0.0",
                "max_frame": "512", "version": "1", "watchdog_ms": "5000",
            })
            for key, unit in SENSOR_UNITS.items():
                await self.emit("CAPABILITY", {"key": key, "kind": "sensor", "unit": unit, "min_period_ms": "1000"})
            for key in ACTUATORS:
                await self.emit("CAPABILITY", {"key": key, "kind": "actuator", "feedback": "output",
                    "operations": "run_for,set_state", "safe_state": "0", "max_on_ms": "60000"})
            await self.emit("CAPS_END", {"count": "12"})
        elif frame.message_type == "SESSION":
            await self.heartbeat(100)

    async def heartbeat(self, uptime):
        await self.emit("HEARTBEAT", {"boot_id": self.boot_id, "edge_session": self.edge_session,
            "role": "arduino", "safety": "armed", "uptime_ms": str(uptime)})

    async def events(self):
        self.reader_count += 1
        self.max_readers = max(self.max_readers, self.reader_count)
        try:
            async for item in super().events():
                yield item
        finally:
            self.reader_count -= 1


async def eventually(predicate, timeout=5):
    async def wait():
        while not predicate():
            await asyncio.sleep(0.001)
    await asyncio.wait_for(wait(), timeout)


class PhysicalLinkTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.clock = FakeClock()
        self.serial = ScriptedSerial()
        self.session = PhysicalSession(
            "11111111-1111-4111-8111-111111111111",
            clock=self.clock,
            codec=ProtocolV1Codec(),
            session_id_factory=lambda: "66666666-6666-4666-8666-666666666666",
        )
        self.link = PhysicalLink(transport=self.serial, session=self.session, store=self.store, poll_seconds=0.005)

    async def asyncTearDown(self):
        await self.link.close()
        self.store.close()
        self.directory.cleanup()
        self.assertEqual(self.serial.reader_count, 0)

    async def open_link(self):
        await self.link.connect()
        await asyncio.wait_for(self.link.handshake(), 5)

    async def test_fragmented_handshake_and_ack_use_one_reader(self):
        await self.open_link()
        self.assertTrue(self.link.ready)
        self.assertEqual(self.session.phase, SessionPhase.ACTIVE)
        coordinator = CommandCoordinator(serial=self.link, store=self.store, session=self.session)
        await coordinator.submit(COMMAND, ttl_ms=2000)
        self.assertEqual(self.store.command_record(COMMAND.command_uuid)["status"], "received")
        await self.serial.emit("ACK", {"boot_id": self.serial.boot_id, "edge_session": self.session.edge_session,
            "command_uuid": COMMAND.command_uuid, "stage": "completed", "basis": "safe_state_applied", "uptime_ms": "120"})
        await eventually(lambda: self.store.command_record(COMMAND.command_uuid)["status"] == "completed")
        self.assertEqual(len(list(self.store.pending_outbox(10))), 1)
        self.assertEqual(self.serial.max_readers, 1)

    async def test_reported_freshness_uses_existing_reader_and_disappears_on_disconnect(self):
        await self.open_link()
        await self.serial.emit("STATE", {
            "actuator_key": "water_pump", "state": "1", "basis": "output_applied",
            "boot_id": self.serial.boot_id, "edge_session": self.session.edge_session,
            "uptime_ms": "100",
        })
        await eventually(lambda: bool(self.link.reported_state_freshness()))
        self.clock.advance_ms(100)
        self.assertEqual(self.link.reported_state_freshness()["water_pump"]["age_ms"], 100)
        self.assertEqual(self.serial.max_readers, 1)
        self.assertEqual([wire for wire in self.serial.sent if decode_frame(wire).message_type == "COMMAND"], [])
        await self.link.close()
        self.assertEqual(self.link.reported_state_freshness(), {})

    async def test_supervised_reconnect_changes_session_without_replaying_command(self):
        health = HealthMonitor(self.clock.now_utc)
        stop = asyncio.Event()
        supervisor = AdapterSupervisor(component="serial", adapter=self.link, clock=self.clock, health=health,
            backoff=ExponentialBackoff(100, 400, 0, lambda: 0.5), after_connect=self.link.handshake)
        running = asyncio.create_task(supervisor.run(stop))
        try:
            await eventually(lambda: self.link.ready)
            old_session = self.session.edge_session
            coordinator = CommandCoordinator(serial=self.link, store=self.store, session=self.session)
            await coordinator.submit(COMMAND, ttl_ms=2000)
            await self.serial.disconnect()
            await eventually(lambda: self.link.ready and self.session.edge_session != old_session)
            commands = [wire for wire in self.serial.sent if decode_frame(wire).message_type == "COMMAND"]
            self.assertEqual(len(commands), 1)
            self.assertEqual(self.store.command_record(COMMAND.command_uuid)["status"], "received")
            self.assertEqual(self.serial.max_readers, 1)
        finally:
            stop.set()
            await asyncio.wait_for(running, 2)
        self.assertFalse(self.link.ready)
        self.assertEqual(health.snapshot().components["serial"].state, ComponentState.STOPPED)

    async def test_concurrent_commands_have_one_serial_writer(self):
        await self.open_link()
        self.serial.hold_commands = True
        coordinator = CommandCoordinator(serial=self.link, store=self.store, session=self.session)
        second = PhysicalCommand(
            "33333333-3333-4333-8333-333333333333", CommandOperation.ALL_OFF
        )
        first_task = asyncio.create_task(coordinator.submit(COMMAND, ttl_ms=2000))
        await asyncio.wait_for(self.serial.command_started.wait(), 1)
        second_task = asyncio.create_task(coordinator.submit(second, ttl_ms=2000))
        await asyncio.sleep(0.01)
        self.assertEqual(self.serial.active_command_writes, 1)
        self.assertFalse(second_task.done())
        self.serial.release_commands.set()
        await asyncio.wait_for(asyncio.gather(first_task, second_task), 2)
        self.assertEqual(self.serial.max_active_command_writes, 1)

    async def test_send_queue_rejects_overflow_and_recovers_after_drain(self):
        await self.link.close()
        self.link = PhysicalLink(
            transport=self.serial,
            session=self.session,
            store=self.store,
            poll_seconds=0.005,
            pending_send_limit=2,
        )
        await self.open_link()
        self.serial.hold_commands = True
        coordinator = CommandCoordinator(serial=self.link, store=self.store, session=self.session)
        second = PhysicalCommand(
            "33333333-3333-4333-8333-333333333333", CommandOperation.ALL_OFF
        )
        overflow = PhysicalCommand(
            "44444444-4444-4444-8444-444444444444", CommandOperation.ALL_OFF
        )
        after_drain = PhysicalCommand(
            "55555555-5555-4555-8555-555555555555", CommandOperation.ALL_OFF
        )

        first_task = asyncio.create_task(coordinator.submit(COMMAND, ttl_ms=2000))
        await asyncio.wait_for(self.serial.command_started.wait(), 1)
        second_task = asyncio.create_task(coordinator.submit(second, ttl_ms=2000))
        await asyncio.sleep(0.01)
        self.assertFalse(second_task.done())
        with self.assertRaisesRegex(TransientAdapterError, "queue is full"):
            await coordinator.submit(overflow, ttl_ms=2000)

        self.serial.release_commands.set()
        await asyncio.wait_for(asyncio.gather(first_task, second_task), 2)
        self.serial.hold_commands = False
        await asyncio.wait_for(coordinator.submit(after_drain, ttl_ms=2000), 1)
        self.assertTrue(self.link.ready)

    async def test_heartbeat_poll_sends_and_stale_link_fails(self):
        await self.open_link()
        self.clock.advance_ms(1000)
        await eventually(lambda: any(decode_frame(wire).message_type == "HEARTBEAT" for wire in self.serial.sent))
        self.clock.advance_ms(5000)
        with self.assertRaises(TransientAdapterError):
            await asyncio.wait_for(self.link.wait_until_disconnected(), 1)
        self.assertFalse(self.link.ready)

    async def test_noise_is_local_rate_limited_and_following_heartbeat_survives(self):
        await self.open_link()
        await self.serial.inject(b"noise\n" * 100)
        await self.serial.heartbeat(200)
        await eventually(lambda: self.session.last_uptime_ms == 200)
        errors = [event for event in self.store.journal_events() if event["event_type"] == "physical.frame_error"]
        self.assertEqual(len(errors), 1)
        self.assertTrue(self.link.ready)

    async def test_telemetry_batch_timeout_runs_without_more_serial_input(self):
        await self.open_link()
        await self.serial.emit("TELEMETRY", {
            "boot_id": self.serial.boot_id, "edge_session": self.session.edge_session,
            "batch_seq": "7", "batch_size": "6", "index": "0",
            "sensor_key": "ph", "unit": "pH", "status": "ok",
            "uptime_ms": "150", "value": "6.5",
        })
        await eventually(
            lambda: any(item["topic"] == "telemetry" for item in self.store.pending_outbox(10))
        )
        self.clock.advance_ms(2000)
        await eventually(
            lambda: any(item["topic"] == "telemetry_batch" for item in self.store.pending_outbox(10))
        )
        summary = [
            item["payload"] for item in self.store.pending_outbox(10)
            if item["topic"] == "telemetry_batch"
        ][0]
        self.assertEqual(summary["status"], "partial")
        self.assertEqual(summary["reason"], "timeout")
        self.assertEqual(self.link.telemetry_freshness()["ph"]["freshness"], "fresh")

    async def test_shutdown_during_handshake_drains_reader(self):
        self.serial.respond = False
        await self.link.connect()
        handshaking = asyncio.create_task(self.link.handshake())
        await eventually(lambda: self.serial.reader_count == 1)
        handshaking.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await handshaking
        await self.link.close()
        self.assertFalse(self.link.ready)
        self.assertEqual(self.serial.reader_count, 0)

    async def test_repeated_failed_handshakes_release_owner_and_can_recover(self):
        self.serial.respond = False
        for _ in range(3):
            await self.link.connect()
            with self.assertRaises(asyncio.TimeoutError):
                await asyncio.wait_for(self.link.handshake(), 0.1)
            await asyncio.wait_for(self.link.close(), 1)
        self.serial.respond = True
        await self.open_link()
        self.assertTrue(self.link.ready)
