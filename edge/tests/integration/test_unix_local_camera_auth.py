"""Real Unix IPC with DISTINCT kernel UIDs in a disposable Linux fixture.

Root is needed solely to drop the fixture client's UID, never on the host/Jetson.
No video, device, network, user account or persistent permissions are touched.
"""
import asyncio
import json
import os
from pathlib import Path
import sys
import unittest

from hydrobox_edge.adapters.unix_local_camera_auth import UnixLocalCameraAuthServer
from hydrobox_edge.adapters.unix_local_read import UnixLocalReadServer
from hydrobox_edge.application.local_camera_authority import LocalCameraAuthority
from tests.integration.test_local_camera_authority import CameraAuthorityFixture, SCOPE
from tests.integration.test_unix_local_read import EmptySource, until
from tests.unit.test_local_recovery import PASSWORD


CAMERA_UID = 10001
SERVICE_CLIENT = '''import os,socket,sys
os.setgroups([])
os.setgid(0)
os.setuid(int(sys.argv[2]))
s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
s.connect(sys.argv[1])
f=s.makefile('rwb',buffering=0)
print('READY',flush=True)
while True:
 line=os.read(sys.stdin.fileno(),4096)
 if not line: break
 f.write(line)
 response=f.readline(4097)
 if not response: break
 sys.stdout.buffer.write(response);sys.stdout.buffer.flush()
'''

ASYNC_AUTH_CLIENT = '''import os,sys,asyncio,json
from pathlib import Path
os.setgroups([]);os.setgid(0);os.setuid(int(sys.argv[2]))
from hydrobox_edge.camera.local_auth_client import UnixLocalCameraAuthClient,LocalCameraAuthError
async def main():
 client=UnixLocalCameraAuthClient(path=Path(sys.argv[1]),server_uid=int(sys.argv[3]),
     site_key='university-lab',device_key='edge_main')
 ticket=sys.stdin.readline().strip()
 try:
  lease=await client.consume(ticket,viewer_uid=0)
  result={'consumed':client.authorized(lease)}
  updated=await client.renew(lease)
  result.update(renewed=client.authorized(updated),old=client.authorized(lease))
  await client.release(updated)
  result['released']=not client.authorized(updated)
 except LocalCameraAuthError as error:result={'error':error.code}
 finally:await client.close()
 print(json.dumps(result),flush=True)
asyncio.run(main())
'''


class CameraAuthEndpointSettingsTests(unittest.TestCase):
    def test_service_and_viewer_roles_are_explicit_nonempty_and_disjoint(self):
        base = dict(path=Path('/tmp/not-opened.sock'), camera_uid=10001,
                    viewer_uids=frozenset({1000}), authority=None)
        for changes in ({'camera_uid': True}, {'camera_uid': 1000}, {'camera_uid': -1},
                        {'viewer_uids': frozenset()}, {'viewer_uids': {1000}},
                        {'viewer_uids': frozenset({True})}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                UnixLocalCameraAuthServer(**{**base, **changes})
        server = UnixLocalCameraAuthServer(**base)
        self.assertEqual(server._allowed_uids, frozenset({10001}))
        self.assertEqual(server._max_clients, 1)
        self.assertIsNone(server._server)


@unittest.skipUnless(sys.platform == 'linux' and hasattr(os, 'geteuid') and os.geteuid() == 0,
                     'distinct kernel UIDs require disposable Linux root fixture')
class UnixLocalCameraAuthTests(CameraAuthorityFixture, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.access.close_channel(self.channel)
        self.root = Path(self.directory.name)
        self.ipc = self.root / 'ipc'
        self.ipc.mkdir(mode=0o750)
        # Traversal only for supplementary-free service uid + explicit fixture gid0.
        self.root.chmod(0o750)
        self.authority = LocalCameraAuthority(access=self.access, clock=self.clock, **SCOPE)
        self.addCleanup(self.authority.close)
        self.source = EmptySource(self.clock)
        self.human = UnixLocalReadServer(path=self.ipc/'read.sock', allowed_uids=frozenset({0}),
            access=self.access, source=self.source, camera_authority=self.authority)
        self.service = UnixLocalCameraAuthServer(path=self.ipc/'auth.sock', camera_uid=CAMERA_UID,
            viewer_uids=frozenset({0}), authority=self.authority)
        for server in (self.human, self.service):
            await server.start()
            self.addAsyncCleanup(server.close)
        self.writers, self.processes = [], []
        self.addAsyncCleanup(self.close_clients)

    async def close_clients(self):
        for writer in self.writers:
            writer.close()
        await asyncio.gather(*(w.wait_closed() for w in self.writers), return_exceptions=True)
        for process in self.processes:
            if process.returncode is None:
                process.stdin.close()
                try:
                    await asyncio.wait_for(process.wait(), 2)
                except asyncio.TimeoutError:
                    process.kill()
                    await process.wait()

    async def connect(self):
        reader, writer = await asyncio.open_unix_connection(self.human._path)
        self.writers.append(writer)
        return reader, writer

    async def human_request(self, peer, op, *, v=3, **fields):
        reader, writer = peer
        writer.write((json.dumps({'v': v, 'id': 'human-1', 'op': op, **fields})+'\n').encode())
        await writer.drain()
        return json.loads(await asyncio.wait_for(reader.readline(), 2))

    async def ticket(self):
        peer = await self.connect()
        login = await self.human_request(peer, 'login', password=PASSWORD)
        self.assertEqual(login['data']['scopes'], ['sensors.read', 'actuators.state.read', 'camera.local.read'])
        token = login['data']['token']
        result = await self.human_request(peer, 'camera_ticket', token=token)
        self.assertTrue(result['ok'], result)
        return peer, token, result['data']['ticket']

    async def camera(self):
        process = await asyncio.create_subprocess_exec(sys.executable, '-c', SERVICE_CLIENT,
            str(self.service._path), str(CAMERA_UID), stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        self.processes.append(process)
        self.assertEqual(await asyncio.wait_for(process.stdout.readline(), 2), b'READY\n')
        return process

    async def auth(self, process, op, **fields):
        process.stdin.write((json.dumps({'v': 1, 'id': 'camera-1', 'op': op, **fields})+'\n').encode())
        await process.stdin.drain()
        return json.loads(await asyncio.wait_for(process.stdout.readline(), 2))

    async def consume(self, process, ticket, **changes):
        return await self.auth(process, 'consume', **{'ticket': ticket, 'viewer_uid': 0, **SCOPE, **changes})

    async def test_real_distinct_peer_uids_issue_consume_renew_release_without_another_password(self):
        peer, token, ticket = await self.ticket()
        process = await self.camera()
        result = await self.consume(process, ticket)
        self.assertTrue(result['ok'], result)
        lease = result['data']['lease']
        self.assertEqual(result['data']['valid_for_ms'], 1000)
        self.clock.advance_ms(500)
        self.assertTrue((await self.auth(process, 'renew', lease=lease))['ok'])
        self.assertFalse((await self.consume(process, ticket))['ok'])
        self.assertTrue((await self.auth(process, 'release', lease=lease))['ok'])
        self.assertEqual(self.authority._slots, {})
        self.assertTrue((await self.human_request(peer, 'snapshot', token=token))['ok'])
        self.assertEqual(self.hasher.calls, 2)  # fixture initial login + actual human login

    async def test_async_client_checks_server_identity_before_ticket_and_uses_real_auth_socket(self):
        _, _, ticket = await self.ticket()
        # The runner's checkout may be below a private home. Copy only the REAL
        # stdlib-only client/codec into this disposable, group-traversable fixture;
        # never chmod a checkout/home or replace the client with a test stub.
        fixture_source = self.root / 'client-source'
        original = Path(__file__).resolve().parents[2] / 'src' / 'hydrobox_edge'
        for relative in ('camera/local_auth_client.py', 'domain/local_camera_protocol.py'):
            destination = fixture_source / 'hydrobox_edge' / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((original / relative).read_bytes())
            (destination.parent / '__init__.py').touch()
        (fixture_source / 'hydrobox_edge' / '__init__.py').touch()
        for server_uid in (CAMERA_UID, 0):
            process = await asyncio.create_subprocess_exec(sys.executable, '-c', ASYNC_AUTH_CLIENT,
                str(self.service._path), str(CAMERA_UID), str(server_uid), stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                env={**os.environ, 'PYTHONPATH': str(fixture_source)})
            self.processes.append(process)
            output, error = await asyncio.wait_for(process.communicate((ticket+'\n').encode()), 3)
            self.assertEqual(process.returncode, 0, error.decode()[-500:])
            result = json.loads(output)
            self.assertEqual(result, {'error': 'untrusted'} if server_uid else
                {'consumed': True, 'renewed': True, 'old': False, 'released': True})
            await until(lambda: not self.service._clients)

    async def test_kernel_human_peer_cannot_enter_private_service_role(self):
        reader, writer = await asyncio.open_unix_connection(self.service._path)
        self.writers.append(writer)
        self.assertEqual(await asyncio.wait_for(reader.read(), 2), b'')
        self.assertEqual(self.service._clients, {})

    async def test_camera_uid_cannot_login_to_human_endpoint(self):
        process = await asyncio.create_subprocess_exec(sys.executable, '-c', SERVICE_CLIENT,
            str(self.human._path), str(CAMERA_UID), stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        self.processes.append(process)
        self.assertEqual(await asyncio.wait_for(process.stdout.readline(), 2), b'READY\n')
        process.stdin.write(b'{"v":3,"id":"x","op":"login","password":"not-sent-to-hasher"}\n')
        await process.stdin.drain()
        self.assertEqual(await asyncio.wait_for(process.stdout.readline(), 2), b'')
        self.assertEqual(self.hasher.calls, 1)

    async def test_logout_revokes_only_its_camera_without_stopping_other_human_or_core(self):
        peer, token, ticket = await self.ticket()
        other, other_token, other_ticket = await self.ticket()
        process = await self.camera()
        lease = (await self.consume(process, ticket))['data']['lease']
        other_lease = (await self.consume(process, other_ticket))['data']['lease']
        self.assertTrue((await self.human_request(peer, 'logout', token=token))['ok'])
        self.assertFalse((await self.auth(process, 'renew', lease=lease))['ok'])
        self.assertTrue((await self.auth(process, 'renew', lease=other_lease))['ok'])
        self.assertTrue((await self.human_request(other, 'snapshot', token=other_token))['ok'])

    async def test_service_disconnect_revokes_lease_but_not_human_session_or_fresh_ticket(self):
        peer, token, ticket = await self.ticket()
        process = await self.camera()
        await self.consume(process, ticket)
        process.stdin.close()
        await asyncio.wait_for(process.wait(), 2)
        await until(lambda: not self.authority._slots and not self.service._clients)
        ticket = (await self.human_request(peer, 'camera_ticket', token=token))['data']['ticket']
        self.assertTrue((await self.consume(await self.camera(), ticket))['ok'])

    async def test_expiry_never_renews_but_original_login_can_request_a_fresh_ticket(self):
        peer, token, ticket = await self.ticket()
        process = await self.camera()
        lease = (await self.consume(process, ticket))['data']['lease']
        self.clock.advance_ms(1000)
        self.assertFalse((await self.auth(process, 'renew', lease=lease))['ok'])
        ticket = (await self.human_request(peer, 'camera_ticket', token=token))['data']['ticket']
        self.assertTrue((await self.consume(process, ticket))['ok'])

    async def test_wrong_viewer_uid_and_scope_cannot_consume_original_ticket(self):
        _, _, ticket = await self.ticket()
        process = await self.camera()
        for changes in ({'viewer_uid': CAMERA_UID}, {'site_key': 'other-site'}, {'device_key': 'other-device'}):
            self.assertFalse((await self.consume(process, ticket, **changes))['ok'])
        self.assertTrue((await self.consume(process, ticket))['ok'])

    async def test_v1_v2_scopes_unchanged_and_version_cannot_switch_on_a_connection(self):
        for version in (1, 2):
            peer = await self.connect()
            result = await self.human_request(peer, 'login', v=version, password=PASSWORD)
            self.assertEqual(result['data']['scopes'], ['sensors.read', 'actuators.state.read'])
            result = await self.human_request(peer, 'camera_ticket', v=3, token=result['data']['token'])
            self.assertFalse(result['ok'])
            self.assertEqual(result['error']['code'], 'invalid_request')

    async def test_auth_capacity_is_separate_from_all_four_human_connections(self):
        peers = [await self.ticket() for _ in range(4)]
        self.assertEqual(len(self.human._clients), 4)
        process = await self.camera()
        for _, _, ticket in peers:
            self.assertTrue((await self.consume(process, ticket))['ok'])
        self.assertEqual(len(self.authority._slots), 4)
        self.assertEqual(len(self.service._clients), 1)

    async def test_malformed_and_slow_auth_close_only_the_service_connection(self):
        peer, token, _ = await self.ticket()
        process = await self.camera()
        process.stdin.write(b'{"v":1,"v":1,"id":"x","op":"login"}\n')
        await process.stdin.drain()
        self.assertEqual(await asyncio.wait_for(process.stdout.readline(), 2), b'')
        await until(lambda: not self.service._clients)
        process = await self.camera()
        process.stdin.write(b'{')
        await process.stdin.drain()
        self.assertEqual(await asyncio.wait_for(process.stdout.readline(), 2), b'')
        self.assertTrue((await self.human_request(peer, 'snapshot', token=token))['ok'])

    async def test_server_close_drains_own_clients_and_removes_only_its_socket(self):
        peer, token, ticket = await self.ticket()
        process = await self.camera()
        await self.consume(process, ticket)
        await self.service.close()
        self.assertEqual(self.service._clients, {})
        self.assertFalse(self.service._path.exists())
        self.assertTrue(self.human._path.exists())
        self.assertTrue((await self.human_request(peer, 'snapshot', token=token))['ok'])
