"""Versioned control on the existing authenticated Linux Unix endpoint."""
import asyncio
import json
import os
from pathlib import Path
import sys
import unittest
from uuid import uuid4

from hydrobox_edge.adapters.unix_local_read import UnixLocalReadServer
from hydrobox_edge.domain.local_read_protocol import decode_request, InvalidLocalRequest
from hydrobox_edge.domain.errors import TransientAdapterError
from tests.integration import test_local_physical_admission as local
from tests.integration import test_fenced_physical_admission as physical
from tests.integration.test_unix_local_read import EmptySource, desktop_client_module, until
from tests.unit.test_local_recovery import PASSWORD, credential


class ControlProtocolTests(unittest.TestCase):
    def test_v1_rejects_control_and_v2_is_explicit_strict_and_bounded(self):
        request = {'v': 2, 'id': 'request', 'op': 'set_state', 'token': 'a'*64,
                   'command_uuid': str(uuid4()), 'actuator_key': 'fan', 'state': 1}
        wire = (json.dumps(request)+'\n').encode()
        with self.assertRaises(InvalidLocalRequest):
            decode_request(wire)
        self.assertEqual(decode_request(wire, allow_control=True), request)
        for changes in ({'v': 1}, {'state': True}, {'state': '1'}, {'actuator_key': 'flora_micro_pump'},
                        {'actor': 'forged'}, {'command_uuid': 'not-a-uuid'}):
            with self.subTest(changes=changes), self.assertRaises(InvalidLocalRequest):
                decode_request((json.dumps({**request, **changes})+'\n').encode(), allow_control=True)


@unittest.skipUnless(sys.platform == 'linux', 'Unix control requires Linux SO_PEERCRED')
class LocalControlIPCTests(unittest.IsolatedAsyncioTestCase):
    coordinator_for = local.LocalPhysicalAdmissionTests.coordinator_for
    frames = local.LocalPhysicalAdmissionTests.frames
    start_writer_blocker = physical.FencedPhysicalAdmissionTests.start_writer_blocker

    async def asyncSetUp(self):
        await local.LocalPhysicalAdmissionTests.asyncSetUp(self)
        self.ipc = Path(self.directory.name)/'ipc'
        self.ipc.mkdir(mode=0o750)
        self.path = self.ipc/'control.sock'
        self.source = EmptySource(self.clock)
        self.server = UnixLocalReadServer(path=self.path, allowed_uids=frozenset({os.geteuid()}),
            access=self.access, source=self.source, coordinator=self.coordinator)
        await self.server.start()
        self.writers = []

    async def asyncTearDown(self):
        self.serial.release_commands.set()
        for writer in self.writers:
            writer.close()
        await self.server.close()
        await local.LocalPhysicalAdmissionTests.asyncTearDown(self)

    async def connect(self):
        peer = await asyncio.open_unix_connection(str(self.path))
        self.writers.append(peer[1])
        return peer

    async def request(self, peer, op, *, version=2, **fields):
        peer[1].write((json.dumps({'v': version, 'id': 'request', 'op': op, **fields})+'\n').encode())
        await peer[1].drain()
        return json.loads(await asyncio.wait_for(peer[0].readline(), 3))

    async def login(self, peer, version=2):
        result = await self.request(peer, 'login', version=version, password=PASSWORD)
        self.assertTrue(result['ok'], result)
        return result['data']['token']

    async def test_v1_stays_read_only_with_unchanged_snapshot_and_scopes(self):
        peer = await self.connect()
        result = await self.request(peer, 'login', version=1, password=PASSWORD)
        self.assertEqual(result['data']['scopes'], ['sensors.read', 'actuators.state.read'])
        token = result['data']['token']
        data = (await self.request(peer, 'snapshot', version=1, token=token))['data']
        self.assertNotIn('control', data)
        denied = await self.request(peer, 'set_state', version=1, token=token,
                                   command_uuid=str(uuid4()), actuator_key='fan', state=1)
        self.assertFalse(denied['ok'])
        self.assertEqual(self.frames(), [])

    async def test_version_switch_and_cross_channel_token_never_allow_write(self):
        first = await self.connect()
        token = await self.login(first, 1)
        denied = await self.request(first, 'set_state', token=token, command_uuid=str(uuid4()), actuator_key='fan', state=1)
        self.assertFalse(denied['ok'])
        second = await self.connect()
        denied = await self.request(second, 'set_state', token=token, command_uuid=str(uuid4()), actuator_key='fan', state=1)
        self.assertEqual(denied['error']['code'], 'denied')
        self.assertEqual(self.frames(), [])

    async def test_real_desktop_control_client_retains_pending_and_reads_without_repeating(self):
        module = desktop_client_module()
        client = module.LocalControlClient(self.path, os.geteuid())
        self.addCleanup(client.close)
        principal = await asyncio.to_thread(client.login, PASSWORD)
        self.assertIn('actuators.local.control', principal.scopes)
        identifier = str(uuid4())
        result = await asyncio.to_thread(client.set_state, identifier, 'fan', 1)
        self.assertEqual(result.status, 'received')
        snapshot = await asyncio.to_thread(client.snapshot)
        self.assertEqual(snapshot.command, result)
        self.assertTrue(all(a.reported_state is None for a in snapshot.actuators))
        priority = next(a for a in snapshot.authority if a.actuator_key == 'fan')
        self.assertEqual((priority.mode, priority.remaining_ms), ('local', 300000))
        await asyncio.to_thread(client.command_status, identifier)
        await asyncio.to_thread(client.set_state, identifier, 'fan', 1)
        with self.store.transaction():
            self.store.transition_command(identifier, 'completed', {'uptime_ms': 100, 'basis': 'output_applied'})
        self.assertEqual((await asyncio.to_thread(client.snapshot)).command.status, 'completed')
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(self.store.command_attempt_count(identifier), 1)

    async def test_v2_without_coordinator_advertises_only_read_and_rejects_control(self):
        await self.server.close()
        self.server = UnixLocalReadServer(path=self.path, allowed_uids=frozenset({os.geteuid()}), access=self.access, source=self.source)
        await self.server.start()
        peer = await self.connect()
        login = await self.request(peer, 'login', password=PASSWORD)
        self.assertEqual(login['data']['scopes'], ['sensors.read', 'actuators.state.read'])
        token = login['data']['token']
        denied = await self.request(peer, 'set_state', token=token, command_uuid=str(uuid4()), actuator_key='fan', state=1)
        self.assertEqual(denied['error']['code'], 'blocked')
        self.assertIsNone((await self.request(peer, 'snapshot', token=token))['data']['control'])
        self.assertEqual(self.frames(), [])

    async def test_uncertain_transport_response_is_pending_not_false_failure(self):
        peer = await self.connect()
        token = await self.login(peer)
        self.serial.fail_next_send = TransientAdapterError('synthetic uncertain send')
        response = await self.request(peer, 'set_state', token=token, command_uuid=str(uuid4()), actuator_key='fan', state=1)
        self.assertTrue(response['ok'], response)
        self.assertEqual(response['data']['command']['status'], 'received')
        self.assertTrue((await self.request(peer, 'snapshot', token=token))['ok'])

    async def test_blocked_command_keeps_reading_and_never_changes_reported_state(self):
        peer = await self.connect()
        token = await self.login(peer)
        await self.request(peer, 'set_state', token=token, command_uuid=str(uuid4()), actuator_key='fan', state=1)
        response = await self.request(peer, 'set_state', token=token, command_uuid=str(uuid4()), actuator_key='fan', state=0)
        self.assertEqual(response['error']['code'], 'blocked')
        self.assertTrue((await self.request(peer, 'snapshot', token=token))['ok'])
        self.assertEqual(len(self.frames()), 1)
        self.assertIsNone(self.store.reported_state('fan'))

    async def test_disconnect_before_writer_admission_revokes_session_and_never_sends(self):
        blocker = await self.start_writer_blocker()
        peer = await self.connect()
        token = await self.login(peer)
        identifier = str(uuid4())
        peer[1].write((json.dumps({'v':2, 'id':'queued', 'op':'set_state', 'token':token,
            'command_uuid':identifier, 'actuator_key':'fan', 'state':1})+'\n').encode())
        await peer[1].drain()
        await until(lambda: self.link._pending_sends == 2)
        peer[1].close()
        await until(lambda: self.access._token_key(token) not in self.access._sessions)
        # The fixture's other authenticated channel must remain usable.
        self.access.authorize_read(self.grant.token, channel=self.channel)
        self.serial.release_commands.set()
        await blocker
        await until(lambda: not self.server._clients)
        self.assertIsNone(self.store.command_record(identifier))
        self.assertEqual(len(self.frames()), 1)

    async def test_shutdown_drains_admitted_write_without_cancelling_or_sending_off(self):
        peer = await self.connect()
        token = await self.login(peer)
        identifier = str(uuid4())
        self.serial.hold_commands = True
        peer[1].write((json.dumps({'v':2, 'id':'admitted', 'op':'set_state', 'token':token,
            'command_uuid':identifier, 'actuator_key':'fan', 'state':1})+'\n').encode())
        await peer[1].drain()
        await until(self.serial.command_started.is_set)
        close = asyncio.create_task(self.server.close())
        await until(lambda: self.server._closing)
        self.assertFalse(close.done())
        self.assertEqual(self.store.command_attempt_count(identifier), 1)
        self.serial.release_commands.set()
        await asyncio.wait_for(close, 3)
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(self.frames()[0].fields['operation'], 'set_state')
        self.assertEqual(self.store.authority_head(physical.SITE, physical.DEVICE, 'fan')['mode'], 'local')

    async def test_status_lookup_requires_original_actor_and_never_acts(self):
        peer = await self.connect()
        token = await self.login(peer)
        identifier = str(uuid4())
        self.assertIsNone((await self.request(peer, 'command_status', token=token, command_uuid=identifier))['data']['command'])
        self.assertEqual(self.frames(), [])
        await self.request(peer, 'set_state', token=token, command_uuid=identifier, actuator_key='fan', state=1)
        self.access.install_credential_for_owner(credential())  # Same principal, new credential generation.
        second = await self.connect()
        new_token = await self.login(second)
        result = await self.request(second, 'command_status', token=new_token, command_uuid=identifier)
        self.assertIsNone(result['data']['command'])
        self.assertEqual(len(self.frames()), 1)
