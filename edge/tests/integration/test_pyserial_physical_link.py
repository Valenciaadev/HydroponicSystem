"""PhysicalLink/coordinator through Linux PTY, peer never invents command ACK."""

import asyncio
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.serial.frame_stream import FrameStream
from hydrobox_edge.adapters.serial.physical_link import PhysicalLink
from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec, decode_frame, encode_frame
from hydrobox_edge.adapters.simulation import FakeClock, SimulatedArduinoTransport
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.command_coordinator import CommandCoordinator
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.domain.commands import CommandOperation, PhysicalCommand
from hydrobox_edge.domain.errors import TransientAdapterError
from tests.integration.test_physical_link import eventually
from tests.integration.test_pyserial_transport import PySerialPtyFixture


COMMAND = PhysicalCommand('22222222-2222-4222-8222-222222222222',
                          CommandOperation.SET_STATE, actuator_key='fan', state=1)


@unittest.skipUnless(sys.platform == 'linux', 'native serial PTY requires Linux')
class PySerialPhysicalLinkTests(PySerialPtyFixture, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = SQLiteEventStore(Path(directory.name)/'fixture.sqlite3')
        self.store.open()
        self.addCleanup(self.store.close)
        self.clock = FakeClock()
        self.session = PhysicalSession('11111111-1111-4111-8111-111111111111',
            clock=self.clock, codec=ProtocolV1Codec(),
            session_id_factory=lambda: '66666666-6666-4666-8666-666666666666')
        self.link = PhysicalLink(transport=self.transport, session=self.session,
                                 store=self.store, poll_seconds=0.005)
        self.coordinator = CommandCoordinator(serial=self.link, store=self.store, session=self.session,
                                              site_key='fixture-site', device_key='fixture-device')
        self.peer = SimulatedArduinoTransport(fragment_size=17)
        await self.peer.connect()
        await self.peer.handshake()
        self.tasks = [asyncio.create_task(self.consume_master()), asyncio.create_task(self.emit_peer())]
        self.addAsyncCleanup(self.close_link_and_peer)
        await self.link.connect()
        await asyncio.wait_for(self.link.handshake(), 3)

    async def close_link_and_peer(self):
        await self.link.close()
        await self.peer.close()
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)

    async def consume_master(self):
        stream = FrameStream()
        while True:
            chunk = await self.read_master()
            for item in stream.feed(chunk, now_ms=self.clock.monotonic_ms()):
                if item.frame is not None:
                    frame = item.frame
                    await self.peer.send(encode_frame(frame.message_type, frame.seq, frame.fields))

    async def emit_peer(self):
        async for chunk in self.peer.events():
            if os.write(self.master, chunk) != len(chunk):
                raise RuntimeError('fixture PTY peer buffer exhausted')

    def commands(self):
        return [decode_frame(frame) for frame in self.peer.sent if decode_frame(frame).message_type == 'COMMAND']

    async def test_attempt_is_durable_and_admission_has_no_suspension_before_native_offer(self):
        self.assertTrue(self.link.ready)
        queued_change = []
        offered = []
        loop = asyncio.get_running_loop()
        original_guarded = self.link.send_guarded
        async def schedule_after_admission(wire, *, before_write):
            def guarded():
                result = before_write()
                loop.call_soon(queued_change.append, 'scheduled')
                return result
            return await original_guarded(wire, before_write=guarded)
        original_write = os.write
        def observe(fd, wire):
            if fd == self.transport._fd and decode_frame(wire).message_type == 'COMMAND':
                offered.append((self.store.command_attempt_count(COMMAND.command_uuid), tuple(queued_change)))
            return original_write(fd, wire)
        with patch.object(self.link, 'send_guarded', side_effect=schedule_after_admission), \
                patch('hydrobox_edge.adapters.serial.pyserial_transport.os.write', side_effect=observe):
            await self.coordinator.submit(COMMAND, ttl_ms=2000)
            await eventually(lambda: len(self.commands()) == 1)
        self.assertEqual(offered, [(1, ())])
        self.assertEqual(queued_change, ['scheduled'])
        self.assertEqual(self.store.command_record(COMMAND.command_uuid)['status'], 'received')
        self.assertEqual(self.commands()[0].fields['command_uuid'], COMMAND.command_uuid)
        # The PTY peer provides handshake/heartbeat only, never fake command ACK.

    async def test_false_admission_offers_no_command_and_does_not_break_link(self):
        original = self.link.send_guarded
        async def reject(wire, *, before_write):
            return await original(wire, before_write=lambda: False)
        with patch.object(self.link, 'send_guarded', side_effect=reject):
            await self.coordinator.submit(COMMAND, ttl_ms=2000)
        self.assertEqual(self.commands(), [])
        self.assertEqual(self.store.command_attempt_count(COMMAND.command_uuid), 0)
        self.assertTrue(self.link.ready)

    async def test_expiry_while_waiting_for_writer_never_offers_stale_frame(self):
        await self.link._write_lock.acquire()
        sending = asyncio.create_task(self.coordinator.submit(COMMAND, ttl_ms=500))
        async def drain_sending():
            sending.cancel()
            await asyncio.gather(sending, return_exceptions=True)
        self.addAsyncCleanup(drain_sending)
        try:
            await eventually(lambda: self.link._pending_sends == 1)
            self.clock.advance_ms(1000)
        finally:
            self.link._write_lock.release()
        with self.assertRaises(TransientAdapterError):
            await sending
        self.assertEqual(self.commands(), [])
        self.assertEqual(self.store.command_attempt_count(COMMAND.command_uuid), 0)

    async def test_partial_native_offer_keeps_attempt_uncertain_without_completing_or_resending(self):
        original = os.write
        descriptor = self.transport._fd
        offers = []
        def partial(fd, wire):
            if fd == descriptor:
                offers.append(bytes(wire))
                return original(fd, wire[:2])
            return original(fd, wire)
        with patch('hydrobox_edge.adapters.serial.pyserial_transport.os.write', side_effect=partial):
            with self.assertRaises(TransientAdapterError):
                await self.coordinator.submit(COMMAND, ttl_ms=2000)
        self.assertEqual(len(offers), 1)
        self.assertFalse(self.link.ready)
        self.assertEqual(self.store.command_attempt_count(COMMAND.command_uuid), 1)
        self.assertEqual(self.store.command_record(COMMAND.command_uuid)['status'], 'received')
        self.assertEqual(self.commands(), [])
