"""API/recovery viewers share a real Unix endpoint, never a physical device."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
import unittest

from hydrobox_edge.camera.api_local_authority import APILocalAuthority
from hydrobox_edge.camera.local_auth_client import LocalCameraAuthError
from hydrobox_edge.camera.local_media_protocol import (encode_api_hello, decode_api_challenge,
    encode_api_watch, encode_watch, header_length, decode_header)
from hydrobox_edge.camera.unix_local_media import UnixLocalMediaServer
from tests.integration.test_unix_local_media import (
    FakeAuthority, SCOPE, TICKET, check_renewal_handoff, frame, until,
)


class Verifier:
    def __init__(self):
        self.grants = {}
        self.calls = 0
        self.block = None
        self.started = asyncio.Event()
        self.closed = self.deny = False

    async def verify(self, grant, challenge):
        self.calls += 1
        self.started.set()
        if self.block is not None:
            await self.block.wait()
        if self.deny or self.grants.get(grant) != challenge:
            raise LocalCameraAuthError('denied')
        return 1000

    async def close(self):
        self.closed = True


@unittest.skipUnless(sys.platform == 'linux', 'real Unix peers require Linux')
class APILocalMediaTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='hb-api-media-')
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name)/'media.sock'
        self.now = 0.
        self.recovery = FakeAuthority(lambda: self.now)
        self.verifier = Verifier()
        self.api = APILocalAuthority(self.verifier, monotonic=lambda: self.now)
        self.server = UnixLocalMediaServer(path=self.path, allowed_uids=frozenset({os.geteuid()}),
            auth_client=self.recovery, api_authority=self.api, monotonic=lambda: self.now, **SCOPE)
        await self.server.start()
        self.peers = []
        self.addAsyncCleanup(self.server.close)
        self.addAsyncCleanup(self.close_peers)

    async def close_peers(self):
        if self.verifier.block is not None:
            self.verifier.block.set()
        for _, writer in self.peers:
            writer.close()
        await asyncio.gather(*(w.wait_closed() for _, w in self.peers), return_exceptions=True)

    async def connect(self, wire):
        peer = await asyncio.open_unix_connection(self.path)
        self.peers.append(peer)
        peer[1].write(wire)
        await peer[1].drain()
        return peer

    async def api_hello(self):
        peer = await self.connect(encode_api_hello())
        wire = await asyncio.wait_for(peer[0].readuntil(b'\n'), 1)
        challenge = decode_api_challenge(wire, **SCOPE, now_ms=int(self.now*1000))['challenge']
        return peer, challenge

    async def api_viewer(self):
        peer, nonce = await self.api_hello()
        grant = 'api-lcam-grant-1.'+f'{len(self.verifier.grants)+1:064x}'
        self.verifier.grants[grant] = nonce
        peer[1].write(encode_api_watch(nonce, grant))
        await peer[1].drain()
        return peer, nonce, grant

    async def receive(self, peer):
        prefix = await asyncio.wait_for(peer[0].readexactly(4), 1)
        raw = await asyncio.wait_for(peer[0].readexactly(header_length(prefix)), 1)
        header = decode_header(raw, **SCOPE, now_ms=int(self.now*1000))
        return header, await asyncio.wait_for(peer[0].readexactly(header['bytes']), 1)

    async def test_api_and_recovery_receive_same_offer_with_original_deadlines(self):
        first, _, _ = await self.api_viewer()
        second = await self.connect(encode_watch(TICKET))
        await until(lambda: self.server.active_sessions == 2)
        self.now = .1
        self.server.offer(frame())
        for peer in (first, second):
            header, payload = await self.receive(peer)
            self.assertEqual(payload, b'xyz')
            self.assertEqual(header['deadline_ms'], 1000)
        self.assertEqual(self.recovery.consumed, 1)
        self.assertEqual(self.verifier.calls, 1)

    async def test_renewal_handoff_does_not_briefly_remove_normal_capture_demand(self):
        peer, _, _ = await self.api_viewer()
        await until(lambda: self.server.active_sessions == 1)
        await check_renewal_handoff(self, peer, self.api)

    async def test_api_permission_loss_closes_only_api_viewer_and_recovery_renews(self):
        first, _, _ = await self.api_viewer()
        second = await self.connect(encode_watch(TICKET))
        await until(lambda: self.server.active_sessions == 2)
        self.verifier.deny = True
        self.now = .6
        self.server.offer(frame())
        await until(lambda: self.server.active_sessions == 1)
        self.assertEqual(await asyncio.wait_for(first[0].read(), 1), b'')
        header, payload = await self.receive(second)
        self.assertEqual(payload, b'xyz')
        self.assertEqual(header['deadline_ms'], 1600)
        self.assertFalse(self.recovery.closed)

    async def test_old_proof_cannot_be_replayed_in_another_connection(self):
        first, nonce, grant = await self.api_viewer()
        await until(lambda: self.server.active_sessions == 1)
        second, other_nonce = await self.api_hello()
        self.assertNotEqual(nonce, other_nonce)
        second[1].write(encode_api_watch(other_nonce, grant))
        await second[1].drain()
        self.assertEqual(await asyncio.wait_for(second[0].read(), 1), b'')
        self.assertEqual(self.server.active_sessions, 1)
        self.server.offer(frame())
        self.assertEqual((await self.receive(first))[1], b'xyz')

    async def test_wrong_channel_nonce_rejected_before_http_verification(self):
        peer, nonce = await self.api_hello()
        peer[1].write(encode_api_watch('f'*64, 'api-lcam-grant-1.'+'a'*64))
        await peer[1].drain()
        self.assertEqual(await asyncio.wait_for(peer[0].read(), 1), b'')
        self.assertEqual(self.verifier.calls, 0)

    async def test_slow_api_admission_does_not_serialize_recovery_authorization(self):
        self.verifier.block = asyncio.Event()
        await self.api_viewer()
        await self.verifier.started.wait()
        second = await self.connect(encode_watch(TICKET))
        await until(lambda: self.recovery.consumed == 1)
        self.now = .6
        self.server.offer(frame())
        self.assertEqual((await self.receive(second))[1], b'xyz')
        self.assertGreater(self.recovery.renewed, 0)
        self.assertFalse(self.verifier.block.is_set())

    async def test_eof_during_verification_cannot_leave_an_api_lease(self):
        self.verifier.block = asyncio.Event()
        peer, _, _ = await self.api_viewer()
        await self.verifier.started.wait()
        peer[1].close()
        await peer[1].wait_closed()
        await asyncio.sleep(.01)
        self.verifier.block.set()
        await until(lambda: not self.server._clients)
        self.assertEqual(self.server.active_sessions, 0)
        self.assertFalse(self.api._leases)

    async def test_api_is_opt_in_and_no_fallback_uses_recovery_authority(self):
        self.server._api = None
        peer = await self.connect(encode_api_hello())
        self.assertEqual(await asyncio.wait_for(peer[0].read(), 1), b'')
        self.assertEqual(self.recovery.consumed, 0)
        # Restore ownership so the normal close drains the optional verifier.
        self.server._api = self.api
