import asyncio
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path
from io import StringIO
import os
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.application.local_recovery import LocalRecoveryAccess
from hydrobox_edge.application.local_snapshot_source import EdgeLocalSnapshotSource
from hydrobox_edge.bootstrap import bootstrap_resources
from hydrobox_edge.composition import compose_simulated_runtime
from hydrobox_edge.config import LocalReadConfig
from hydrobox_edge.domain.errors import ConfigurationError, StoreError
from hydrobox_edge.health import ComponentState
from hydrobox_edge.instance_lock import ProcessLock
from hydrobox_edge.local_read_runtime import LocalReadWorker
from hydrobox_edge.runtime import EdgeRuntime, RuntimeFailure
from tests.integration.test_local_recovery_access import SyntheticHasher
from tests.integration.test_runtime import config_for, eventually
from tests.integration.test_unix_local_read import desktop_client_module
from tests.unit.test_local_recovery import PASSWORD, credential


def config_with_local(directory):
    root = Path(directory).resolve()
    return replace(config_for(directory), state_dir=root / "private",
        database_path=root / "private" / "edge.sqlite3", central_api_adapter="disabled",
        local_read=LocalReadConfig(root / "ipc" / "read.sock", frozenset({getattr(os, "geteuid", lambda: 1000)()})))


def provision_synthetic(resources):
    # Test fixture only; production composition contains no credential installer.
    access = LocalRecoveryAccess(store=resources.store, clock=FakeClock(), hasher=SyntheticHasher())
    access.install_credential_for_owner(credential())
    return access


class LocalReadCompositionTests(unittest.IsolatedAsyncioTestCase):
    async def test_disabled_configuration_constructs_no_service_or_listener(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch("hydrobox_edge.local_read_runtime.LocalRecoveryAccess") as service, \
                patch("hydrobox_edge.local_read_runtime.UnixLocalReadServer") as server:
            resources = bootstrap_resources(config_for(directory))
            try:
                assembly = compose_simulated_runtime(resources)
                self.assertIsNone(assembly.local_read)
                self.assertNotIn("local-read", assembly.runtime._components)
                service.assert_not_called()
                server.assert_not_called()
            finally:
                resources.close()

    async def test_unprovisioned_runtime_does_not_bind_or_create_an_account(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch("hydrobox_edge.local_read_runtime.UnixLocalReadServer") as server:
            config = config_with_local(directory)
            resources = bootstrap_resources(config)
            assembly = compose_simulated_runtime(resources)
            stop = asyncio.Event()
            running = asyncio.create_task(assembly.runtime.run(stop))
            try:
                await eventually(lambda: "local_read" in resources.health.snapshot().components)
                self.assertEqual(resources.health.snapshot().components["local_read"].detail_code, "LOCAL_READ_UNPROVISIONED")
                self.assertIsNone(resources.store.recovery_state())
                self.assertFalse(config.local_read.socket_path.parent.exists())
                server.assert_not_called()
                await eventually(lambda: assembly.physical_link.ready)
            finally:
                stop.set()
                await running

    async def test_source_without_serial_preserves_unknown_and_rejects_partial_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            resources = bootstrap_resources(config_for(directory))
            try:
                clock = FakeClock()
                source = EdgeLocalSnapshotSource(store=resources.store, clock=clock,
                    session=None, physical=None, freshness_ms=5000)
                data = source.snapshot()
                self.assertEqual((len(data.sensors), len(data.actuators)), (6, 6))
                self.assertTrue(all(s.evidence.freshness == "absent" for s in data.sensors))
                self.assertTrue(all(a.reported_state is None for a in data.actuators))
                resources.store.record_reported_state({"actuator_key": "fan", "state": 1,
                    "basis": "output_applied"}, observed_at=clock.now_utc().isoformat())
                report = source.snapshot().actuators[0]
                self.assertEqual(report.reported_state, 1)
                self.assertEqual(report.evidence.freshness, "unverified")
                with self.assertRaises(ValueError):
                    EdgeLocalSnapshotSource(store=resources.store, session=None, physical=Mock(), freshness_ms=5000)
            finally:
                resources.close()

    async def test_cancellation_during_start_cleans_service_without_closing_owner_store(self):
        started = asyncio.Event()
        class StartingServer:
            closed = False
            async def start(self):
                started.set()
                await asyncio.Event().wait()
            async def close(self):
                self.closed = True
        server = StartingServer()
        with tempfile.TemporaryDirectory() as directory, \
                patch("hydrobox_edge.local_read_runtime.UnixLocalReadServer", return_value=server):
            resources = bootstrap_resources(config_with_local(directory))
            try:
                fixture = provision_synthetic(resources)
                await fixture.aclose()
                worker = compose_simulated_runtime(resources).local_read
                running = asyncio.create_task(worker.run(asyncio.Event()))
                await asyncio.wait_for(started.wait(), 2)
                running.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await running
                self.assertTrue(server.closed)
                self.assertTrue(worker._access._closed)
                resources.store.integrity_check()
            finally:
                resources.close()

    async def test_cleanup_failure_still_drains_access_and_reports_static_error(self):
        started = asyncio.Event()
        class Server:
            async def start(self):
                started.set()
            async def close(self):
                raise OSError("private-cleanup-path")
        with tempfile.TemporaryDirectory() as directory, \
                patch("hydrobox_edge.local_read_runtime.UnixLocalReadServer", return_value=Server()):
            resources = bootstrap_resources(config_with_local(directory))
            try:
                fixture = provision_synthetic(resources)
                await fixture.aclose()
                worker = compose_simulated_runtime(resources).local_read
                stop = asyncio.Event()
                running = asyncio.create_task(worker.run(stop))
                await asyncio.wait_for(started.wait(), 2)
                stop.set()
                with self.assertRaises(RuntimeFailure) as caught:
                    await running
                self.assertNotIn("private-cleanup", str(caught.exception))
                self.assertTrue(worker._access._closed)
                self.assertEqual(resources.health.snapshot().components["local_read"].detail_code, "LOCAL_READ_CLEANUP_FAILED")
                resources.store.integrity_check()
            finally:
                resources.close()

    async def test_non_run_cli_modes_never_construct_local_service_or_endpoint(self):
        from hydrobox_edge.__main__ import main
        with tempfile.TemporaryDirectory() as directory, \
                patch("hydrobox_edge.local_read_runtime.UnixLocalReadServer") as server, \
                patch("hydrobox_edge.local_read_runtime.LocalRecoveryAccess") as service:
            config = config_with_local(directory)
            values = {"HYDROBOX_EDGE_SITE_ID": "site_test", "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
                "HYDROBOX_EDGE_ENVIRONMENT": "test", "HYDROBOX_EDGE_STATE_DIR": str(config.state_dir),
                "HYDROBOX_EDGE_LOCAL_READ_SOCKET": str(config.local_read.socket_path),
                "HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS": "1000"}
            for mode in ("--check-config", "--self-test", "--diagnostics"):
                with patch.dict(os.environ, values, clear=True), redirect_stdout(StringIO()):
                    self.assertEqual(main([mode]), 0)
            self.assertFalse(config.local_read.socket_path.parent.exists())
            service.assert_not_called()
            server.assert_not_called()

    async def test_endpoint_failure_is_reported_once_and_does_not_stop_serial(self):
        class FailedServer:
            calls = 0
            async def start(self):
                self.calls += 1
                raise OSError("private-path-or-provider-detail")
            async def close(self):
                pass

        failed = FailedServer()
        with tempfile.TemporaryDirectory() as directory, \
                patch("hydrobox_edge.local_read_runtime.UnixLocalReadServer", return_value=failed), \
                patch("hydrobox_edge.local_read_runtime.ScryptRecoveryHasher", return_value=SyntheticHasher()):
            config = config_with_local(directory)
            resources = bootstrap_resources(config)
            fixture = provision_synthetic(resources)
            await fixture.aclose()
            assembly = compose_simulated_runtime(resources)
            stop = asyncio.Event()
            running = asyncio.create_task(assembly.runtime.run(stop))
            try:
                with self.assertLogs("hydrobox_edge.local_read", level="WARNING") as logs:
                    await eventually(lambda: "local_read" in resources.health.snapshot().components)
                self.assertNotIn("private-path", str(logs.output))
                self.assertEqual(len(logs.output), 1)
                self.assertEqual(resources.health.snapshot().components["local_read"].state, ComponentState.FAILED)
                await eventually(lambda: assembly.physical_link.ready)
                self.assertFalse(stop.is_set())
                self.assertFalse(running.done())
                self.assertEqual(failed.calls, 1)
            finally:
                stop.set()
                await running

    async def test_composition_reuses_store_link_and_makes_no_listener_until_run(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch("hydrobox_edge.local_read_runtime.UnixLocalReadServer") as server:
            resources = bootstrap_resources(config_with_local(directory))
            try:
                assembly = compose_simulated_runtime(resources)
                source = assembly.local_read._source
                self.assertIs(source._store, resources.store)
                self.assertIs(source._physical, assembly.physical_link)
                self.assertIs(source._session, assembly.physical_link.session)
                server.assert_not_called()
            finally:
                resources.close()


@unittest.skipUnless(sys.platform == "linux", "runtime IPC requires Linux filesystem and SO_PEERCRED")
class LocalReadLinuxRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="hb-run-")
        self.addCleanup(self.directory.cleanup)
        self.config = config_with_local(self.directory.name)
        self.config.local_read.socket_path.parent.mkdir(mode=0o750)
        self.resources = bootstrap_resources(self.config)
        self.hasher = SyntheticHasher()
        self.addCleanup(self.hasher.release.set)
        fixture = provision_synthetic(self.resources)
        await fixture.aclose()
        self.patcher = patch("hydrobox_edge.local_read_runtime.ScryptRecoveryHasher", return_value=self.hasher)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.assembly = compose_simulated_runtime(self.resources)
        self.stop = asyncio.Event()
        self.running = None
        self.clients = []
        self.pending = []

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
        await eventually(lambda: self.resources.health.snapshot().components.get("local_read") is not None)
        self.assertEqual(self.resources.health.snapshot().components["local_read"].detail_code, "LOCAL_READ_READY")

    async def client(self):
        client = desktop_client_module().LocalReadClient(self.config.local_read.socket_path, os.geteuid())
        self.clients.append(client)
        await asyncio.to_thread(client.login, PASSWORD)
        return client

    async def test_runtime_real_listener_preserves_serial_and_other_viewer_after_logout(self):
        await self.start()
        await eventually(lambda: self.assembly.physical_link.ready)
        first, second = await self.client(), await self.client()
        link = self.assembly.physical_link
        await link.transport._emit("TELEMETRY", {"boot_id": link.session.boot_id,
            "edge_session": link.session.edge_session, "batch_seq": "1", "batch_size": "6", "index": "0",
            "sensor_key": "water_level", "unit": "cm", "status": "ok", "value": "0", "uptime_ms": "100"})
        await eventually(lambda: self.resources.store.latest_telemetry("water_level") is not None)
        snapshot = await asyncio.to_thread(first.snapshot)
        self.assertEqual((len(snapshot.sensors), len(snapshot.actuators)), (6, 6))
        water = next(s for s in snapshot.sensors if s.sensor_key == "water_level")
        self.assertTrue(water.is_live)
        self.assertEqual(water.value, 0)
        await asyncio.to_thread(first.logout)
        self.assertEqual(len((await asyncio.to_thread(second.snapshot)).sensors), 6)
        self.assertTrue(self.assembly.physical_link.ready)
        self.assertFalse(self.stop.is_set())
        self.assertEqual(list(self.resources.store.pending_commands(10)), [])
        self.stop.set()
        await self.running
        self.assertFalse(self.config.local_read.socket_path.exists())
        lock = ProcessLock(self.config.state_dir / ".hydrobox-edge.lock")
        lock.acquire()
        lock.release()

    async def test_actual_unsafe_path_is_not_repaired_and_serial_still_runs(self):
        self.config.local_read.socket_path.parent.chmod(0o770)
        self.running = asyncio.create_task(self.assembly.runtime.run(self.stop))
        await eventually(lambda: self.resources.health.snapshot().components.get("local_read") is not None)
        self.assertEqual(self.resources.health.snapshot().components["local_read"].detail_code, "LOCAL_READ_UNAVAILABLE")
        self.assertFalse(self.config.local_read.socket_path.exists())
        self.assertEqual(self.config.local_read.socket_path.parent.stat().st_mode & 0o777, 0o770)
        await eventually(lambda: self.assembly.physical_link.ready)
        self.assertFalse(self.running.done())

    async def test_private_store_is_required_even_in_development_without_permission_repair(self):
        self.resources.close()
        self.config.state_dir.chmod(0o750)
        with self.assertRaises(ConfigurationError):
            bootstrap_resources(self.config)
        self.assertEqual(self.config.state_dir.stat().st_mode & 0o777, 0o750)

    async def test_shutdown_timeout_still_drains_hash_before_store_close_without_blocking_loop(self):
        # Force the existing runtime deadline in the fixture, not the product.
        self.assembly.runtime._shutdown_timeout = 0.03
        await self.start()
        client = desktop_client_module().LocalReadClient(self.config.local_read.socket_path, os.geteuid())
        self.clients.append(client)
        self.hasher.release.clear()
        pending = asyncio.create_task(asyncio.to_thread(client.login, PASSWORD))
        self.pending.append(pending)
        await eventually(self.hasher.started.is_set)
        self.stop.set()
        await asyncio.sleep(0.08)
        self.assertFalse(self.running.done())
        self.resources.store.integrity_check()  # store/lock still owned during drain
        self.assertIsNone(self.assembly.local_read._server._server)  # listener already closed
        self.assertFalse(self.assembly.local_read._access._attempt.active)
        self.hasher.release.set()
        with self.assertRaises(RuntimeFailure):
            await self.running
        await asyncio.gather(pending, return_exceptions=True)
        self.assertEqual(self.assembly.local_read._access._sessions, {})
        self.assertFalse(self.config.local_read.socket_path.exists())  # own inode removed after client drain
        with self.assertRaises(StoreError):
            self.resources.store.integrity_check()

    async def test_existing_path_is_preserved_without_rebinding_or_stopping_owner(self):
        path = self.config.local_read.socket_path
        path.write_text("preserve fixture file", encoding="ascii")
        self.running = asyncio.create_task(self.assembly.runtime.run(self.stop))
        await eventually(lambda: self.resources.health.snapshot().components.get("local_read") is not None)
        self.assertEqual(path.read_text(encoding="ascii"), "preserve fixture file")
        await eventually(lambda: self.assembly.physical_link.ready)
        self.assertFalse(self.stop.is_set())
