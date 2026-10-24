import asyncio
from dataclasses import replace
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.local_admin_client import LocalAdminClient, LocalAdminError
from hydrobox_edge.bootstrap import bootstrap_resources
from hydrobox_edge.composition import compose_simulated_runtime
from hydrobox_edge.config import LocalAdminConfig
from hydrobox_edge.domain.errors import ConfigurationError, StoreError
from hydrobox_edge.runtime import RuntimeFailure
from tests.integration.test_local_read_runtime import config_with_local
from tests.integration.test_local_recovery_provisioning import SyntheticProvisionHasher
from tests.integration.test_runtime import eventually
from tests.integration.test_unix_local_read import desktop_client_module
from tests.unit.test_local_recovery import PASSWORD


@unittest.skipUnless(sys.platform == "linux", "filesystem admin IPC requires Linux")
class LocalAdminRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="hb-admin-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.config = replace(config_with_local(self.directory.name),
            local_admin=LocalAdminConfig(self.root / "admin" / "a.sock"))
        self.config.local_read.socket_path.parent.mkdir(mode=0o750)
        self.config.local_admin.socket_path.parent.mkdir(mode=0o700)
        # CI non-root simulates ONLY the authorized OS boundary for positive
        # protocol/lifecycle cases. Container root verifies it without patches.
        self.peer_patch = None
        if os.geteuid() != 0:
            self.config = replace(self.config, local_read=replace(self.config.local_read,
                allowed_uids=frozenset({0, os.geteuid()})))
            self.peer_patch = patch("hydrobox_edge.adapters.unix_local_read._peer_uid", return_value=0)
            self.peer_patch.start()
            self.addCleanup(self.peer_patch.stop)
            proxy = patch("hydrobox_edge.adapters.local_admin_client.os", wraps=os)
            client_os = proxy.start()
            client_os.geteuid.return_value = 0
            self.addCleanup(proxy.stop)
        self.resources = bootstrap_resources(self.config)
        self.hasher = SyntheticProvisionHasher()
        self.addCleanup(self.hasher.release.set)
        factory = patch("hydrobox_edge.local_read_runtime.ScryptRecoveryHasher", return_value=self.hasher)
        factory.start()
        self.addCleanup(factory.stop)
        self.assembly = compose_simulated_runtime(self.resources)
        self.stop = asyncio.Event()
        self.running = None
        self.clients, self.pending = [], []

    async def asyncTearDown(self):
        self.hasher.release.set()
        for client in self.clients:
            client.close()
        self.stop.set()
        if self.running is not None:
            await asyncio.gather(self.running, return_exceptions=True)
        await asyncio.gather(*self.pending, return_exceptions=True)
        self.resources.close()

    async def start(self):
        self.running = asyncio.create_task(self.assembly.runtime.run(self.stop))
        await eventually(lambda: "local_admin" in self.resources.health.snapshot().components)

    async def client(self):
        client = await asyncio.to_thread(LocalAdminClient, self.config.local_admin.socket_path, os.geteuid())
        self.clients.append(client)
        return client

    async def install(self):
        client = await self.client()
        self.assertIsNone(await asyncio.to_thread(client.status))
        receipt = await asyncio.to_thread(client.provision, PASSWORD, expected_generation=None)
        client.close()
        return receipt

    async def test_initial_provision_activates_only_configured_reads_and_rotation_preserves_serial(self):
        await self.start()
        worker = self.assembly.local_read
        self.assertIsNone(worker._server)
        self.assertIsNone(self.resources.store.recovery_state())
        first = await self.install()
        await eventually(lambda: worker._server is not None and worker._server._server is not None)
        reader = desktop_client_module().LocalReadClient(self.config.local_read.socket_path, os.geteuid())
        self.clients.append(reader)
        await asyncio.to_thread(reader.login, PASSWORD)
        self.assertEqual(len((await asyncio.to_thread(reader.snapshot)).sensors), 6)
        admin = await self.client()
        self.assertEqual(await asyncio.to_thread(admin.status), first.generation)
        second = await asyncio.to_thread(admin.provision, PASSWORD + " rotated", expected_generation=first.generation)
        self.assertEqual(first.principal_uuid, second.principal_uuid)
        self.assertIs(worker._access, worker._admin_server._access)
        self.assertIs(worker._access, worker._server._access)
        self.assertEqual(len(set(self.hasher.thread_ids)), 1)
        with self.assertRaises(desktop_client_module().LocalReadError):
            await asyncio.to_thread(reader.snapshot)
        await eventually(lambda: self.assembly.physical_link.ready)
        self.assertFalse(self.stop.is_set())
        self.assertEqual(list(self.resources.store.pending_commands(10)), [])
        self.stop.set()
        await self.running
        self.assertFalse(self.config.local_admin.socket_path.exists())
        self.assertFalse(self.config.local_read.socket_path.exists())

    async def test_admin_only_never_opens_read_listener_even_after_provision(self):
        self.config = replace(self.config, local_read=None)
        self.resources.close()
        self.resources = bootstrap_resources(self.config)
        self.assembly = compose_simulated_runtime(self.resources)
        await self.start()
        await self.install()
        self.assertIsNone(self.assembly.local_read._server)
        self.assertFalse((self.root / "ipc" / "read.sock").exists())

    async def test_read_bind_failure_does_not_report_password_commit_as_failed(self):
        self.config.local_read.socket_path.parent.chmod(0o770)
        await self.start()
        receipt = await self.install()
        self.assertEqual(self.resources.store.recovery_state()[0].generation, receipt.generation)
        self.assertEqual(self.resources.health.snapshot().components["local_read"].detail_code, "LOCAL_READ_UNAVAILABLE")
        await eventually(lambda: self.assembly.physical_link.ready)
        self.assertFalse(self.stop.is_set())

    async def test_unsafe_admin_parent_or_existing_file_is_not_repaired(self):
        self.config.local_admin.socket_path.parent.chmod(0o750)
        path = self.config.local_admin.socket_path
        path.write_text("fixture to preserve", encoding="ascii")
        await self.start()
        self.assertEqual(path.read_text(), "fixture to preserve")
        self.assertEqual(path.parent.stat().st_mode & 0o777, 0o750)
        self.assertEqual(self.resources.health.snapshot().components["local_admin"].detail_code, "LOCAL_ADMIN_UNAVAILABLE")
        await eventually(lambda: self.assembly.physical_link.ready)

    async def test_kernel_rejects_nonroot_or_explicit_wrong_peer_before_password(self):
        await self.start()
        # Explicit denial independent of filesystem permissions. Real kernel
        # non-root denial is covered separately, without replacing peer identity.
        with patch("hydrobox_edge.adapters.unix_local_read._peer_uid", return_value=1000):
            reader, writer = await asyncio.open_unix_connection(self.config.local_admin.socket_path)
            self.assertEqual(await asyncio.wait_for(reader.read(1), 2), b"")
            writer.close()
            await writer.wait_closed()
        self.assertEqual(self.hasher.created, 0)
        self.assertEqual(self.assembly.local_read._admin_server._allowed_uids, frozenset({0}))

    async def test_client_rejects_wrong_owner_and_permissions_before_any_secret(self):
        await self.start()
        with self.assertRaises(LocalAdminError):
            await asyncio.to_thread(LocalAdminClient, self.config.local_admin.socket_path, os.geteuid() + 1)
        self.config.local_admin.socket_path.chmod(0o660)
        with self.assertRaises(LocalAdminError):
            await self.client()
        self.assertEqual(self.hasher.created, 0)

    async def test_actual_nonroot_kernel_peer_is_denied_even_with_filesystem_access(self):
        await self.start()
        if os.geteuid() == 0:
            # Weaken ONLY disposable empty endpoint permissions, deliberately,
            # to prove kernel rejection independently of filesystem rejection.
            self.root.chmod(0o755)
            self.config.local_admin.socket_path.parent.chmod(0o755)
            self.config.local_admin.socket_path.chmod(0o666)
            script = """import os,socket,sys
os.setgid(65534)
os.setuid(65534)
s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
s.settimeout(2)
s.connect(sys.argv[1])
assert s.recv(1)==b''
s.close()
"""
            process = await asyncio.create_subprocess_exec(sys.executable, "-c", script,
                str(self.config.local_admin.socket_path), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            _, error = await asyncio.wait_for(process.communicate(), 4)
            self.assertEqual(process.returncode, 0, error.decode())
        else:
            self.peer_patch.stop()
            try:
                reader, writer = await asyncio.open_unix_connection(self.config.local_admin.socket_path)
                self.assertEqual(await asyncio.wait_for(reader.read(1), 2), b"")
                writer.close()
                await writer.wait_closed()
            finally:
                self.peer_patch.start()
        self.assertIsNone(self.resources.store.recovery_state())
        self.assertEqual(self.hasher.created, 0)

    async def test_client_disconnect_during_provision_does_not_replay_or_cancel_commit(self):
        await self.start()
        admin = await self.client()
        await asyncio.to_thread(admin.status)
        self.hasher.release.clear()
        pending = asyncio.create_task(asyncio.to_thread(admin.provision, PASSWORD, expected_generation=None))
        self.pending.append(pending)
        await eventually(self.hasher.started.is_set)
        admin.close()
        self.hasher.release.set()
        await asyncio.gather(pending, return_exceptions=True)
        await eventually(lambda: self.resources.store.recovery_state() is not None)
        self.assertEqual(self.hasher.created, 1)
        self.assertEqual(list(self.resources.store.pending_commands(10)), [])

    async def test_stop_drains_provision_before_closing_store_and_never_binds_late_reader(self):
        self.assembly.runtime._shutdown_timeout = 0.03
        await self.start()
        admin = await self.client()
        await asyncio.to_thread(admin.status)
        self.hasher.release.clear()
        pending = asyncio.create_task(asyncio.to_thread(admin.provision, PASSWORD, expected_generation=None))
        self.pending.append(pending)
        await eventually(self.hasher.started.is_set)
        self.stop.set()
        worker = self.assembly.local_read
        await eventually(lambda: worker._access._closed)
        await asyncio.sleep(0.08)
        self.assertFalse(self.running.done())
        self.resources.store.integrity_check()
        self.assertIsNone(self.assembly.local_read._server)
        self.hasher.release.set()
        with self.assertRaises(RuntimeFailure):
            await self.running
        self.assertFalse(self.config.local_read.socket_path.exists())
        with self.assertRaises(StoreError):
            self.resources.store.integrity_check()
