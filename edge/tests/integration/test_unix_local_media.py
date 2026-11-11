"""Synthetic frames/authority on real Unix sockets; no camera or hardware."""
import asyncio
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

from hydrobox_edge.camera.domain import CameraDemand, EncodedFrame
from hydrobox_edge.camera.runtime import CameraRuntime
from hydrobox_edge.camera.simulation import FakeCaptureDevice, FakeControlPlane, FakeMediaPublisher
from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.camera.local_auth_client import LocalCameraAuthError, LocalCameraLease
from hydrobox_edge.camera.local_media_protocol import MAX_PAYLOAD, decode_header, encode_watch, header_length
from hydrobox_edge.camera.unix_local_media import UnixLocalMediaServer, _Viewer
from hydrobox_edge.adapters.unix_local_read import LocalIPCError
from tests.integration.test_unix_local_read import until


BOOT = '11111111-1111-4111-8111-111111111111'
SCOPE = {'boot_id': BOOT, 'site_key': 'university-lab', 'device_key': 'edge_main'}
TICKET = 'lcam-ticket-1.'+'a'*64


class FakeAuthority:
    def __init__(self, now):
        self.now, self.channel = now, object()
        self.leases = {}
        self.consumed = self.renewed = self.released = 0
        self.closed = False
        self.renew_block = None
        self.renew_started = asyncio.Event()
        self.close_started = asyncio.Event()
        self.close_block = None

    def authorized(self, lease):
        return (not self.closed and type(lease) is LocalCameraLease
                and self.leases.get(lease.token) is lease and self.now() < lease.deadline)

    async def consume(self, ticket, *, viewer_uid):
        if ticket != TICKET:
            raise LocalCameraAuthError('denied')
        self.consumed += 1
        lease = LocalCameraLease(f'lcam-lease-1.{self.consumed:064x}', self.channel, self.now()+1)
        self.leases[lease.token] = lease
        return lease

    async def renew(self, lease):
        self.renew_started.set()
        if self.renew_block is not None:
            await self.renew_block.wait()
        if not self.authorized(lease):
            raise LocalCameraAuthError('denied')
        self.renewed += 1
        updated = LocalCameraLease(lease.token, self.channel, self.now()+1)
        self.leases[lease.token] = updated
        return updated

    async def release(self, lease):
        self.leases.pop(lease.token, None)
        self.released += 1

    async def close(self):
        self.closed = True
        self.leases.clear()
        self.close_started.set()
        if self.close_block is not None:
            await self.close_block.wait()


def frame(sequence=1, payload=b'xyz'):
    return EncodedFrame(sequence, datetime(2026, 11, 8, tzinfo=timezone.utc), payload)


async def check_renewal_handoff(test, peer, authority):
    """Run capture at the real wait_for completion boundary, before its caller resumes."""
    capture = FakeCaptureDevice([frame(n) for n in range(30)])
    runtime = CameraRuntime(control_plane=FakeControlPlane(), capture=capture,
        publisher=FakeMediaPublisher(), clock=FakeClock(frame().captured_at),
        local_preview=test.server)
    test.addAsyncCleanup(runtime.close)
    observed = []
    original = test.server._call_auth
    async def observe(provider, operation, *args, **kwargs):
        result = await original(provider, operation, *args, **kwargs)
        if provider is authority and test.server._viewers:
            # A capture task may run HERE after the auth child task completed.
            # No auth failures, expiry, new connection, or physical device.
            observed.append(test.server.active_sessions)
            await runtime.step(poll_remote=False)
        return result
    test.server._call_auth = observe
    await runtime.step(poll_remote=False)
    test.assertEqual(capture.open_calls, 1)
    await test.receive(peer)
    for number in range(1, 7):
        # Exact binary fractions avoid millisecond floor artifacts in the fake clock.
        test.now = .75 * number
        test.server.offer(frame(100+number))  # Wake the existing stream owner.
        await until(lambda: len(observed) >= number)
        test.assertEqual(observed[-1], 1, 'A successful lease renewal cannot create zero viewers.')
        await test.receive(peer)
    test.assertEqual(observed, [1] * 6)
    test.assertEqual(capture.open_calls, 1)
    test.assertEqual(capture.close_calls, 0)


class LocalMediaSettingsTests(unittest.TestCase):
    def test_construction_never_binds_connects_or_captures_and_scope_is_explicit(self):
        auth = FakeAuthority(lambda: 0)
        server = UnixLocalMediaServer(path=Path('/tmp/no-bind.sock'), allowed_uids=frozenset({1000}),
                                      auth_client=auth, **SCOPE)
        self.assertIsNone(server._server)
        self.assertEqual(server.active_sessions, 0)
        self.assertEqual(auth.consumed, 0)
        for changes in ({'boot_id': None}, {'boot_id': 'unknown'}, {'site_key': '../site'}, {'device_key': True}):
            with self.assertRaises(ValueError):
                UnixLocalMediaServer(path=Path('/tmp/no-bind.sock'), allowed_uids=frozenset({1000}),
                                    auth_client=auth, **{**SCOPE, **changes})


@unittest.skipUnless(sys.platform == 'linux', 'Unix sockets and kernel peer credentials require Linux')
class UnixLocalMediaTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='hb-media-')
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.path = self.root/'media.sock'
        self.now = 0.
        self.auth = FakeAuthority(lambda: self.now)
        self.server = UnixLocalMediaServer(path=self.path, allowed_uids=frozenset({os.geteuid()}),
            auth_client=self.auth, monotonic=lambda: self.now, **SCOPE)
        await self.server.start()
        self.addAsyncCleanup(self.server.close)
        self.peers = []
        self.addAsyncCleanup(self.close_peers)

    async def close_peers(self):
        for _, writer in self.peers:
            writer.close()
        await asyncio.gather(*(w.wait_closed() for _, w in self.peers), return_exceptions=True)

    async def connect(self, raw=None):
        peer = await asyncio.open_unix_connection(self.path)
        self.peers.append(peer)
        peer[1].write(raw if raw is not None else encode_watch(TICKET))
        await peer[1].drain()
        return peer

    async def ready(self, count=1):
        await until(lambda: self.server.active_sessions == count)

    async def receive(self, peer):
        reader, _ = peer
        prefix = await asyncio.wait_for(reader.readexactly(4), 1)
        raw = await asyncio.wait_for(reader.readexactly(header_length(prefix)), 1)
        header = decode_header(raw, **SCOPE, now_ms=int(self.now*1000))
        return header, await asyncio.wait_for(reader.readexactly(header['bytes']), 1)

    async def test_watch_gets_one_frame_with_original_absolute_expiry(self):
        peer = await self.connect()
        await self.ready()
        self.now = .2
        self.server.offer(frame())
        header, payload = await self.receive(peer)
        self.assertEqual(payload, b'xyz')
        self.assertEqual(header['deadline_ms'], 1000)  # not arrival200+1000
        self.assertEqual(header['sequence'], 1)
        self.assertNotIn('ticket', header)
        self.assertNotIn('lease', header)

    async def test_renewal_handoff_does_not_briefly_remove_recovery_capture_demand(self):
        peer = await self.connect()
        await self.ready()
        await check_renewal_handoff(self, peer, self.auth)

    async def test_burst_overwrites_one_pending_frame_without_waiting_or_queue_growth(self):
        peer = await self.connect()
        await self.ready()
        for sequence in range(1000):
            self.server.offer(frame(sequence, str(sequence).encode()))
        viewer = next(iter(self.server._viewers.values()))
        self.assertEqual(viewer.dropped, 999)
        header, payload = await self.receive(peer)
        self.assertEqual((header['sequence'], payload), (999, b'999'))
        self.assertIsNone(viewer.frame)

    async def test_slow_reader_does_not_block_another_viewer_or_keep_an_untracked_flush(self):
        _, fast = await self.connect(), await self.connect()
        await self.ready(2)
        self.server.offer(frame(1, b'x'*MAX_PAYLOAD))
        self.assertEqual(len((await self.receive(fast))[1]), MAX_PAYLOAD)
        self.server.offer(frame(2, b'next'))
        self.assertEqual((await self.receive(fast))[0]['sequence'], 2)
        await self.ready(1)
        await until(lambda: len(self.server._clients) == 1)
        self.assertEqual(len(self.server._clients), 1)

    async def test_one_viewer_leaving_keeps_other_authorized_and_streaming(self):
        first, second = await self.connect(), await self.connect()
        await self.ready(2)
        first[1].close()
        await self.ready(1)
        self.server.offer(frame(2))
        self.assertEqual((await self.receive(second))[0]['sequence'], 2)
        self.assertFalse(self.auth.closed)

    async def test_revocation_drops_only_that_pending_frame_and_closes_its_stream(self):
        first, second = await self.connect(), await self.connect()
        await self.ready(2)
        self.auth.leases.pop(next(iter(self.auth.leases)))
        self.server.offer(frame(3))
        self.assertEqual(await asyncio.wait_for(first[0].read(), 1), b'')
        self.assertEqual((await self.receive(second))[0]['sequence'], 3)

    async def test_exact_expiry_cannot_deliver_queued_frame_or_rejuvenate_session(self):
        peer = await self.connect()
        await self.ready()
        self.now = 1.
        self.server.offer(frame())
        self.assertEqual(self.server.active_sessions, 0)
        self.assertEqual(await asyncio.wait_for(peer[0].read(), 1), b'')
        self.assertEqual(self.auth.renewed, 0)

    async def test_renewal_is_due_half_a_second_after_original_request(self):
        peer = await self.connect()
        await self.ready()
        self.now = .5
        self.server.offer(frame(4))
        header, _ = await self.receive(peer)
        self.assertEqual(header['deadline_ms'], 1500)
        self.assertEqual(self.auth.renewed, 1)

    async def test_slow_auth_does_not_block_offers_and_timeout_closes_view(self):
        peer = await self.connect()
        await self.ready()
        self.auth.renew_block = asyncio.Event()
        self.now = .5
        self.server.offer(frame())
        await self.auth.renew_started.wait()
        for sequence in range(2, 200):
            self.server.offer(frame(sequence))
        viewer = next(iter(self.server._viewers.values()))
        self.assertEqual(viewer.frame.sequence, 199)
        self.assertEqual(await asyncio.wait_for(peer[0].read(), 1), b'')

    async def test_malformed_handshake_never_calls_auth_or_returns_media(self):
        peer = await self.connect(b'{"v":1,"op":"watch","ticket":"human-token"}\n')
        self.assertEqual(await asyncio.wait_for(peer[0].read(), 1), b'')
        self.assertEqual(self.auth.consumed, 0)

    async def test_extra_data_after_handshake_closes_only_that_view(self):
        peer = await self.connect()
        await self.ready()
        peer[1].write(b'{"op":"set_state"}\n')
        await peer[1].drain()
        self.assertEqual(await asyncio.wait_for(peer[0].read(), 1), b'')
        self.assertFalse(self.auth.closed)

    async def test_close_drains_own_clients_clears_frames_and_removes_only_media_socket(self):
        peer = await self.connect()
        await self.ready()
        sentinel = self.root/'unrelated'
        sentinel.write_text('keep')
        self.server.offer(frame())
        await self.server.close()
        self.assertEqual(self.server._clients, {})
        self.assertEqual(self.server._viewers, {})
        self.assertTrue(self.auth.closed)
        self.assertFalse(self.path.exists())
        self.assertEqual(sentinel.read_text(), 'keep')
        with self.assertRaises(LocalIPCError):
            await self.server.start()

    async def test_cancelled_close_still_drains_streams_and_its_auth_client(self):
        await self.connect()
        await self.ready()
        self.auth.close_block = asyncio.Event()
        closer = asyncio.create_task(self.server.close())
        await self.auth.close_started.wait()
        closer.cancel()
        await asyncio.sleep(0)
        self.assertFalse(closer.done())
        self.auth.close_block.set()
        with self.assertRaises(asyncio.CancelledError):
            await closer
        self.assertEqual(self.server._clients, {})
        self.assertFalse(self.path.exists())
        await self.server.close()  # already completed cleanup, no second owner/task

    async def test_local_viewer_leaving_does_not_close_capture_or_remote_publisher(self):
        peer = await self.connect()
        await self.ready()
        clock = FakeClock()
        remote = CameraDemand(1, 'https://relay.invalid/whip', 'synthetic-test-grant',
                              clock.now_utc()+timedelta(minutes=1))
        capture = FakeCaptureDevice([frame(1), frame(2)])
        publisher = FakeMediaPublisher()
        runtime = CameraRuntime(control_plane=FakeControlPlane([remote]), capture=capture,
            publisher=publisher, clock=clock, local_preview=self.server)
        self.addAsyncCleanup(runtime.close)
        await runtime.step()
        self.assertEqual((await self.receive(peer))[0]['sequence'], 1)
        await until(lambda: len(publisher.published) == 1)
        peer[1].close()
        await self.ready(0)
        await runtime.step()
        await until(lambda: len(publisher.published) == 2)
        self.assertEqual(capture.open_calls, 1)
        self.assertEqual(capture.close_calls, 0)
        self.assertTrue(publisher.is_open)

    async def test_slow_remote_api_cannot_block_real_local_stream(self):
        peer = await self.connect()
        await self.ready()
        class SlowAPI:
            async def current_demand(self):
                await asyncio.Event().wait()
        capture = FakeCaptureDevice([frame(5)])
        runtime = CameraRuntime(control_plane=SlowAPI(), capture=capture, publisher=FakeMediaPublisher(),
            clock=FakeClock(), local_preview=self.server)
        self.addAsyncCleanup(runtime.close)
        await asyncio.wait_for(runtime.step(), 1)
        self.assertEqual((await self.receive(peer))[0]['sequence'], 5)
        self.assertEqual(capture.open_calls, 1)


class MediaDeliveryBoundsTests(unittest.IsolatedAsyncioTestCase):
    async def test_blocked_writer_drain_is_bounded_and_does_not_prevent_latest_replacement(self):
        auth = FakeAuthority(lambda: 0)
        lease = await auth.consume(TICKET, viewer_uid=1000)
        server = UnixLocalMediaServer(path=Path('/tmp/no-bind.sock'), allowed_uids=frozenset({1000}),
            auth_client=auth, monotonic=lambda: 0, **SCOPE)
        server._closing = False
        viewer = _Viewer(lease)
        server._viewers['fixture'] = viewer
        class Writer:
            def write(self, _): pass
            async def drain(self): await asyncio.Event().wait()
        task = asyncio.create_task(server._deliver(Writer(), viewer, frame()))
        await asyncio.sleep(0)
        for sequence in range(2, 100):
            server.offer(frame(sequence))
        self.assertEqual(viewer.frame.sequence, 99)
        with self.assertRaises(asyncio.TimeoutError):
            await asyncio.wait_for(task, 1)
        await server.close()
