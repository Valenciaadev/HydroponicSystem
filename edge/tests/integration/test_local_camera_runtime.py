"""Optional Core camera authority in the SAME runtime/store; synthetic peers only."""
import asyncio
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from hydrobox_edge.bootstrap import bootstrap_resources
from hydrobox_edge.composition import compose_simulated_runtime
from hydrobox_edge.config import LocalCameraAuthConfig, LocalAdminConfig
from hydrobox_edge.domain.local_camera_protocol import encode_auth_request
from hydrobox_edge.health import ComponentState
from hydrobox_edge.runtime import RuntimeFailure
from tests.integration.test_local_read_runtime import config_with_local, provision_synthetic
from tests.integration.test_local_recovery_access import SyntheticHasher
from tests.integration.test_runtime import eventually
from tests.integration.test_unix_local_camera_auth import CAMERA_UID, SERVICE_CLIENT
from tests.integration.test_unix_local_read import desktop_client_module
from tests.unit.test_local_recovery import PASSWORD, credential


def config_with_camera(directory):
    config = config_with_local(directory)
    return replace(config, local_camera_auth=LocalCameraAuthConfig(Path(directory).resolve()/'auth'/'auth.sock', CAMERA_UID))


class LocalCameraCompositionTests(unittest.IsolatedAsyncioTestCase):
    async def test_constructing_assembly_never_creates_authority_endpoint_or_credentials(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch('hydrobox_edge.local_read_runtime.LocalCameraAuthority') as authority, \
                patch('hydrobox_edge.local_read_runtime.UnixLocalCameraAuthServer') as endpoint:
            resources = bootstrap_resources(config_with_camera(directory))
            try:
                assembly = compose_simulated_runtime(resources)
                self.assertIs(assembly.local_read._store, resources.store)
                self.assertEqual(set(assembly.runtime._components), {'serial', 'smart-rules', 'command-recovery', 'local-read'})
                authority.assert_not_called()
                endpoint.assert_not_called()
                self.assertIsNone(resources.store.recovery_state())
            finally:
                resources.close()

    async def test_unprovisioned_owner_opens_no_camera_authority_or_listener(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch('hydrobox_edge.local_read_runtime.LocalCameraAuthority') as authority, \
                patch('hydrobox_edge.local_read_runtime.UnixLocalCameraAuthServer') as endpoint:
            resources = bootstrap_resources(config_with_camera(directory))
            worker = compose_simulated_runtime(resources).local_read
            stop = asyncio.Event()
            running = asyncio.create_task(worker.run(stop))
            try:
                await eventually(lambda: 'local_camera_auth' in resources.health.snapshot().components)
                self.assertEqual(resources.health.snapshot().components['local_camera_auth'].detail_code, 'LOCAL_CAMERA_UNPROVISIONED')
                authority.assert_not_called()
                endpoint.assert_not_called()
                self.assertIsNone(resources.store.recovery_state())
            finally:
                stop.set()
                await running
                resources.close()

    async def test_camera_auth_start_failure_is_static_and_does_not_stop_reads_or_owner(self):
        read = AsyncMock()
        auth = AsyncMock()
        auth.start.side_effect = OSError('synthetic-private-path')
        with tempfile.TemporaryDirectory() as directory, \
                patch('hydrobox_edge.local_read_runtime.UnixLocalReadServer', return_value=read), \
                patch('hydrobox_edge.local_read_runtime.UnixLocalCameraAuthServer', return_value=auth):
            resources = bootstrap_resources(config_with_camera(directory))
            fixture = provision_synthetic(resources)
            await fixture.aclose()
            worker = compose_simulated_runtime(resources).local_read
            stop = asyncio.Event()
            running = asyncio.create_task(worker.run(stop))
            try:
                with self.assertLogs('hydrobox_edge.local_read', level='WARNING') as logs:
                    await eventually(lambda: 'local_camera_auth' in resources.health.snapshot().components)
                self.assertNotIn('private-path', str(logs.output))
                self.assertEqual(resources.health.snapshot().components['local_read'].state, ComponentState.ONLINE)
                self.assertEqual(resources.health.snapshot().components['local_camera_auth'].state, ComponentState.FAILED)
                self.assertIs(worker._camera_authority._access, worker._access)
                self.assertFalse(running.done())
                self.assertFalse(stop.is_set())
                resources.store.integrity_check()
            finally:
                stop.set()
                await running
                resources.close()

    async def test_camera_close_failure_still_drains_original_read_access_and_authority(self):
        read, auth = AsyncMock(), AsyncMock()
        auth.close.side_effect = OSError('synthetic-private-close')
        with tempfile.TemporaryDirectory() as directory, \
                patch('hydrobox_edge.local_read_runtime.UnixLocalReadServer', return_value=read), \
                patch('hydrobox_edge.local_read_runtime.UnixLocalCameraAuthServer', return_value=auth):
            resources = bootstrap_resources(config_with_camera(directory))
            fixture = provision_synthetic(resources)
            await fixture.aclose()
            worker = compose_simulated_runtime(resources).local_read
            stop = asyncio.Event()
            running = asyncio.create_task(worker.run(stop))
            try:
                await eventually(lambda: 'local_camera_auth' in resources.health.snapshot().components)
                stop.set()
                with self.assertRaises(RuntimeFailure):
                    await running
                read.close.assert_awaited_once()
                self.assertTrue(worker._access._closed)
                self.assertTrue(worker._camera_authority._closed)
                self.assertEqual(resources.health.snapshot().components['local_camera_auth'].detail_code, 'LOCAL_CAMERA_CLEANUP_FAILED')
                resources.store.integrity_check()
            finally:
                stop.set()
                await asyncio.gather(running, return_exceptions=True)
                resources.close()

    async def test_admin_provision_callback_starts_camera_using_the_same_original_access(self):
        read, auth, admin = AsyncMock(), AsyncMock(), AsyncMock()
        with tempfile.TemporaryDirectory() as directory, \
                patch('hydrobox_edge.local_read_runtime.UnixLocalReadServer', return_value=read), \
                patch('hydrobox_edge.local_read_runtime.UnixLocalCameraAuthServer', return_value=auth) as auth_factory, \
                patch('hydrobox_edge.local_read_runtime.UnixLocalAdminServer', return_value=admin) as admin_factory:
            config = replace(config_with_camera(directory),
                             local_admin=LocalAdminConfig(Path(directory).resolve()/'admin'/'admin.sock'))
            resources = bootstrap_resources(config)
            worker = compose_simulated_runtime(resources).local_read
            stop = asyncio.Event()
            running = asyncio.create_task(worker.run(stop))
            try:
                await eventually(lambda: 'local_admin' in resources.health.snapshot().components)
                auth_factory.assert_not_called()
                access = worker._access
                access.install_credential_for_owner(credential())  # synthetic fixture only
                await admin_factory.call_args.kwargs['on_provisioned']()
                self.assertIs(worker._access, access)
                self.assertIs(worker._camera_authority._access, access)
                self.assertIs(auth_factory.call_args.kwargs['authority'], worker._camera_authority)
                self.assertEqual(resources.health.snapshot().components['local_camera_auth'].state, ComponentState.ONLINE)
                read.start.assert_awaited_once()
                auth.start.assert_awaited_once()
            finally:
                stop.set()
                await running
                resources.close()

    async def test_cancellation_during_camera_start_drains_all_owners_before_returning(self):
        read, auth = AsyncMock(), AsyncMock()
        started = asyncio.Event()
        async def hold_start():
            started.set()
            await asyncio.Event().wait()
        auth.start.side_effect = hold_start
        with tempfile.TemporaryDirectory() as directory, \
                patch('hydrobox_edge.local_read_runtime.UnixLocalReadServer', return_value=read), \
                patch('hydrobox_edge.local_read_runtime.UnixLocalCameraAuthServer', return_value=auth):
            resources = bootstrap_resources(config_with_camera(directory))
            fixture = provision_synthetic(resources)
            await fixture.aclose()
            worker = compose_simulated_runtime(resources).local_read
            running = asyncio.create_task(worker.run(asyncio.Event()))
            try:
                await asyncio.wait_for(started.wait(), 1)
                running.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await running
                auth.close.assert_awaited_once()
                read.close.assert_awaited_once()
                self.assertTrue(worker._camera_authority._closed)
                self.assertTrue(worker._access._closed)
                resources.store.integrity_check()
            finally:
                running.cancel()
                await asyncio.gather(running, return_exceptions=True)
                resources.close()

    async def test_stop_while_reader_starts_cannot_bind_a_late_camera_endpoint(self):
        read = AsyncMock()
        stop = asyncio.Event()
        async def stop_during_start():
            stop.set()
        read.start.side_effect = stop_during_start
        with tempfile.TemporaryDirectory() as directory, \
                patch('hydrobox_edge.local_read_runtime.UnixLocalReadServer', return_value=read), \
                patch('hydrobox_edge.local_read_runtime.UnixLocalCameraAuthServer') as auth_factory:
            resources = bootstrap_resources(config_with_camera(directory))
            fixture = provision_synthetic(resources)
            await fixture.aclose()
            worker = compose_simulated_runtime(resources).local_read
            try:
                await worker.run(stop)
                auth_factory.assert_not_called()
                self.assertTrue(worker._camera_authority._closed)
                self.assertTrue(worker._access._closed)
            finally:
                resources.close()


class LocalCameraRuntimeFixture:
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='hb-camera-core-')
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        root.chmod(0o750)
        self.config = config_with_camera(self.directory.name)
        self.config.local_read.socket_path.parent.mkdir(mode=0o750)
        self.config.local_camera_auth.socket_path.parent.mkdir(mode=0o750)
        self.resources = bootstrap_resources(self.config)
        fixture = provision_synthetic(self.resources)
        await fixture.aclose()
        self.hasher = SyntheticHasher()
        patcher = patch('hydrobox_edge.local_read_runtime.ScryptRecoveryHasher', return_value=self.hasher)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.clients, self.processes = [], []
        self.stop, self.running = asyncio.Event(), None

    async def asyncTearDown(self):
        self.hasher.release.set()
        for client in self.clients:
            client.close()
        self.stop.set()
        if self.running is not None:
            await asyncio.gather(self.running, return_exceptions=True)
        for process in self.processes:
            if process.returncode is None:
                process.stdin.close()
                await asyncio.wait_for(process.wait(), 2)
        self.resources.close()

    async def start(self):
        self.assembly = compose_simulated_runtime(self.resources)
        self.running = asyncio.create_task(self.assembly.runtime.run(self.stop))
        await eventually(lambda: 'local_camera_auth' in self.resources.health.snapshot().components)
        await eventually(lambda: self.assembly.physical_link.ready)

    async def client(self):
        client = desktop_client_module().LocalCameraControlClient(self.config.local_read.socket_path, 0)
        self.clients.append(client)
        await asyncio.to_thread(client.login, PASSWORD)
        return client

    async def service(self):
        process = await asyncio.create_subprocess_exec(sys.executable, '-B', '-c', SERVICE_CLIENT,
            str(self.config.local_camera_auth.socket_path), str(CAMERA_UID),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        self.processes.append(process)
        self.assertEqual(await asyncio.wait_for(process.stdout.readline(), 2), b'READY\n')
        return process

    async def request(self, service, op, **fields):
        service.stdin.write(encode_auth_request({'v': 1, 'id': 'fixture', 'op': op, **fields}))
        await service.stdin.drain()
        return json.loads(await asyncio.wait_for(service.stdout.readline(), 2))

@unittest.skipUnless(sys.platform == 'linux' and hasattr(os, 'geteuid') and os.geteuid() == 0,
                     'disposable Linux Core and camera service UIDs required')
class LocalCameraRuntimeLinuxTests(LocalCameraRuntimeFixture, unittest.IsolatedAsyncioTestCase):
    async def test_composed_core_uses_original_session_and_keeps_other_reader_and_serial_after_logout(self):
        await self.start()
        first, second = await self.client(), await self.client()
        ticket = await asyncio.to_thread(first.camera_ticket)
        service = await self.service()
        result = await self.request(service, 'consume', ticket=ticket.token, viewer_uid=0,
                                    site_key=self.config.site_id, device_key=self.config.device_id)
        self.assertTrue(result['ok'])
        self.assertLessEqual(result['data']['valid_for_ms'], 1000)
        first.close()
        await eventually(lambda: len(self.assembly.local_read._access._sessions) == 1)
        denied = await self.request(service, 'renew', lease=result['data']['lease'])
        self.assertFalse(denied['ok'])
        self.assertEqual(denied['error']['code'], 'denied')
        self.assertIsNotNone(await asyncio.to_thread(second.snapshot))
        self.assertTrue(self.assembly.physical_link.ready)
        self.assertFalse(self.stop.is_set())
        self.assertEqual(list(self.resources.store.pending_commands(10)), [])

    async def test_composed_core_shutdown_drains_auth_and_removes_only_owned_endpoints(self):
        await self.start()
        client = await self.client()
        ticket = await asyncio.to_thread(client.camera_ticket)
        service = await self.service()
        result = await self.request(service, 'consume', ticket=ticket.token, viewer_uid=0,
                                    site_key=self.config.site_id, device_key=self.config.device_id)
        self.assertTrue(result['ok'])
        self.stop.set()
        await self.running
        self.assertFalse(self.config.local_read.socket_path.exists())
        self.assertFalse(self.config.local_camera_auth.socket_path.exists())
        self.assertTrue(self.assembly.local_read._access._closed)
        self.assertTrue(self.assembly.local_read._camera_authority._closed)
        self.assertEqual(len(self.assembly.local_read._camera_server._clients), 0)
        # The fixture client waits on stdin between RPCs; socket EOF alone does
        # not wake that harness. Retire its input, then verify the process drains.
        service.stdin.close()
        self.assertEqual(await asyncio.wait_for(service.wait(), 2), 0)

    async def test_insecure_auth_directory_is_not_repaired_and_crop_readings_remain_available(self):
        self.config.local_camera_auth.socket_path.parent.chmod(0o777)
        with self.assertLogs('hydrobox_edge.local_read', level='WARNING'):
            await self.start()
        self.assertEqual(self.resources.health.snapshot().components['local_camera_auth'].state, ComponentState.FAILED)
        client = await self.client()
        self.assertIsNotNone(await asyncio.to_thread(client.snapshot))
        self.assertTrue(self.assembly.physical_link.ready)
        self.assertEqual(self.config.local_camera_auth.socket_path.parent.stat().st_mode & 0o777, 0o777)
        self.assertFalse(self.stop.is_set())
