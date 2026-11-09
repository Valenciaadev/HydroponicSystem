"""Core recovery → camera UID → real Unix H264 stream, synthetic source only."""
import asyncio
import base64
import json
import os
from pathlib import Path
import shutil
import sys
import time
import unittest

from hydrobox_edge.adapters.unix_local_camera_auth import UnixLocalCameraAuthServer
from hydrobox_edge.adapters.unix_local_read import UnixLocalReadServer
from hydrobox_edge.application.local_camera_authority import LocalCameraAuthority
from hydrobox_edge.camera.local_media_protocol import decode_header, encode_watch, header_length, validate_payload
from tests.integration.test_local_camera_authority import CameraAuthorityFixture, SCOPE
from tests.integration.test_unix_local_camera_auth import CAMERA_UID
from tests.integration.test_unix_local_read import EmptySource
from tests.unit.test_local_recovery import PASSWORD


class LocalMediaRoleFixture(CameraAuthorityFixture):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.access.close_channel(self.channel)
        self.root = Path(self.directory.name)
        self.root.chmod(0o750)
        self.ipc = self.root/'core'
        self.ipc.mkdir(mode=0o750)
        media_directory = self.root/'camera'
        media_directory.mkdir(mode=0o750)
        os.chown(media_directory, CAMERA_UID, 0)  # fixture directory ONLY
        self.media_path = media_directory/'media.sock'
        self.boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.authority = LocalCameraAuthority(access=self.access, clock=self.clock, **SCOPE)
        self.addCleanup(self.authority.close)
        self.human = UnixLocalReadServer(path=self.ipc/'read.sock', allowed_uids=frozenset({0}),
            access=self.access, source=EmptySource(self.clock), camera_authority=self.authority)
        self.service = self.auth_server()
        for server in (self.human, self.service):
            await server.start()
            self.addAsyncCleanup(server.close)
        self.peers = []
        self.process = None
        self.addAsyncCleanup(self.close_clients)
        edge = Path(__file__).resolve().parents[2]
        # Do not grant the camera UID access to the runner's private checkout.
        public = self.root/'source'
        public.mkdir()
        shutil.copytree(edge/'src'/'hydrobox_edge', public/'hydrobox_edge',
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        fixture = edge.parent/'tests'/'fixtures'/'camera_local_h264.json'
        self.frames = json.loads(fixture.read_text())['frames']
        public_frame = public/'frames.json'
        public_frame.write_bytes(fixture.read_bytes())
        self.process = await asyncio.create_subprocess_exec(sys.executable, '-B',
            str(edge/'tests'/'fixtures'/'local_media_process.py'), str(CAMERA_UID),
            str(self.service._path), str(self.media_path), str(public_frame),
            env={**os.environ, 'PYTHONPATH': str(public)}, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        self.assertEqual(await asyncio.wait_for(self.process.stdout.readline(), 3), b'READY\n')

    def auth_server(self):
        return UnixLocalCameraAuthServer(path=self.ipc/'auth.sock', camera_uid=CAMERA_UID,
            viewer_uids=frozenset({0}), authority=self.authority)

    async def close_clients(self):
        for _, writer in self.peers:
            writer.close()
        await asyncio.gather(*(w.wait_closed() for _, w in self.peers), return_exceptions=True)
        if self.process is not None and self.process.returncode is None:
            self.process.stdin.close()
            try:
                await asyncio.wait_for(self.process.wait(), 3)
            except asyncio.TimeoutError:
                self.process.kill()
                await self.process.wait()

    async def connect(self, path):
        peer = await asyncio.open_unix_connection(path)
        self.peers.append(peer)
        return peer

    async def human_request(self, peer, operation, **fields):
        peer[1].write((json.dumps({'v': 3, 'id': 'fixture', 'op': operation, **fields})+'\n').encode())
        await peer[1].drain()
        return json.loads(await asyncio.wait_for(peer[0].readline(), 2))

    async def ticket(self):
        peer = await self.connect(self.human._path)
        token = (await self.human_request(peer, 'login', password=PASSWORD))['data']['token']
        ticket = (await self.human_request(peer, 'camera_ticket', token=token))['data']['ticket']
        return peer, token, ticket

    async def watch(self, ticket):
        peer = await self.connect(self.media_path)
        peer[1].write(encode_watch(ticket))
        await peer[1].drain()
        return peer

    async def command(self, op, **fields):
        self.process.stdin.write((json.dumps({'op': op, **fields})+'\n').encode())
        await self.process.stdin.drain()
        return json.loads(await asyncio.wait_for(self.process.stdout.readline(), 2))

    async def ready(self, count):
        async def wait():
            while (await self.command('status'))['active'] != count:
                await asyncio.sleep(.01)
        await asyncio.wait_for(wait(), 2)

    async def receive(self, peer):
        reader, _ = peer
        size = header_length(await asyncio.wait_for(reader.readexactly(4), 1))
        header = decode_header(await asyncio.wait_for(reader.readexactly(size), 1),
            boot_id=self.boot, **SCOPE, now_ms=time.monotonic_ns()//1_000_000)
        payload = await asyncio.wait_for(reader.readexactly(header['bytes']), 1)
        validate_payload(header, payload, now_ms=time.monotonic_ns()//1_000_000)
        return header, payload

@unittest.skipUnless(sys.platform == 'linux' and hasattr(os, 'geteuid') and os.geteuid() == 0,
                     'two process/UID fixture requires disposable Linux root')
class LocalMediaRoleTests(LocalMediaRoleFixture, unittest.IsolatedAsyncioTestCase):
    async def test_real_original_recovery_ticket_reaches_distinct_camera_uid_and_transports_h264(self):
        _, _, ticket = await self.ticket()
        peer = await self.watch(ticket)
        await self.ready(1)
        await self.command('emit', index=0, sequence=0)
        header, payload = await self.receive(peer)
        self.assertEqual(payload, base64.b64decode(self.frames[0]['payload']))
        self.assertEqual(header['sequence'], 0)
        self.assertEqual(self.hasher.calls, 2)  # no password/hash work in camera
        self.assertEqual(self.process.returncode, None)

    async def test_ticket_replay_closes_only_new_stream_and_does_not_interrupt_original(self):
        _, _, ticket = await self.ticket()
        original = await self.watch(ticket)
        await self.ready(1)
        replay = await self.watch(ticket)
        self.assertEqual(await asyncio.wait_for(replay[0].read(), 1), b'')
        await self.command('emit', index=1, sequence=1)
        self.assertEqual((await self.receive(original))[0]['sequence'], 1)

    async def test_logout_removes_own_video_while_other_session_keeps_streaming(self):
        human, token, ticket = await self.ticket()
        _, _, other_ticket = await self.ticket()
        own, other = await self.watch(ticket), await self.watch(other_ticket)
        await self.ready(2)
        await self.human_request(human, 'logout', token=token)
        self.assertEqual(await asyncio.wait_for(own[0].read(), 1.5), b'')
        await self.ready(1)
        await self.command('emit', index=2, sequence=2)
        self.assertEqual((await self.receive(other))[0]['sequence'], 2)

    async def test_auth_service_outage_and_restart_needs_fresh_ticket_but_no_new_login(self):
        human, token, ticket = await self.ticket()
        old = await self.watch(ticket)
        await self.ready(1)
        await self.service.close()
        self.assertEqual(await asyncio.wait_for(old[0].read(), 1.5), b'')
        self.service = self.auth_server()
        await self.service.start()
        self.addAsyncCleanup(self.service.close)
        result = await self.human_request(human, 'camera_ticket', token=token)
        fresh = await self.watch(result['data']['ticket'])
        await self.ready(1)
        await self.command('emit', index=3, sequence=3)
        self.assertEqual((await self.receive(fresh))[0]['sequence'], 3)
        self.assertEqual(self.hasher.calls, 2)
