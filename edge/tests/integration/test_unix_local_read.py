import asyncio
from dataclasses import replace
import json
import importlib.util
import os
from pathlib import Path
import socket
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.unix_local_read import LocalIPCError, UnixLocalReadServer
from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.adapters.serial.physical_link import PhysicalLink
from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec, decode_frame
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.local_recovery import LocalRecoveryAccess
from hydrobox_edge.application.local_snapshot_source import EdgeLocalSnapshotSource
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.domain.local_snapshot import project_local_snapshot
from tests.integration.test_local_recovery_access import SyntheticHasher
from tests.integration.test_physical_link import ScriptedSerial
from tests.unit.test_local_recovery import PASSWORD, credential


def desktop_client_module():
    # Integration fixture only: the shipped Desktop client does not import Edge.
    name = "_desktop_local_read_integration"
    if name not in sys.modules:
        path = Path(__file__).resolve().parents[3] / "services" / "local_read_client.py"
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


async def until(predicate):
    async def wait():
        while not predicate():
            await asyncio.sleep(0)
    await asyncio.wait_for(wait(), 2)


class EmptySource:
    def __init__(self, clock):
        self.clock, self.calls, self.failure, self.oversized = clock, 0, False, False

    def snapshot(self):
        self.calls += 1
        if self.failure:
            raise RuntimeError("private-source-detail-must-not-escape")
        snapshot = project_local_snapshot(now=self.clock.now_utc(), boot_id=None,
            edge_session=None, link_online=False, telemetry={}, reported_states={},
            telemetry_freshness={}, freshness_ms=5000)
        if self.oversized:
            snapshot = replace(snapshot, sensors=(replace(snapshot.sensors[0], error_code="x" * 40000),))
        return snapshot


@unittest.skipUnless(sys.platform == "linux", "filesystem IPC and SO_PEERCRED require Linux")
class UnixLocalReadTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="hb-ipc-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.ipc = self.root / "ipc"
        self.ipc.mkdir(mode=0o750)
        self.path = self.ipc / "read.sock"
        self.store = SQLiteEventStore(self.root / "private" / "edge.sqlite3", private=True)
        self.store.open()
        self.addCleanup(self.store.close)
        self.clock = FakeClock()
        self.hasher = SyntheticHasher()
        self.access = LocalRecoveryAccess(store=self.store, clock=self.clock, hasher=self.hasher)
        self.access.install_credential_for_owner(credential())
        self.addAsyncCleanup(self.access.aclose)
        self.addCleanup(self.hasher.release.set)
        self.source = EmptySource(self.clock)
        self.server = self.make_server()
        await self.server.start()
        self.addAsyncCleanup(self.server.close)
        self.writers = []
        self.addAsyncCleanup(self.close_writers)

    def make_server(self, **changes):
        values = dict(path=self.path, allowed_uids=frozenset({os.geteuid()}),
                      access=self.access, source=self.source)
        return UnixLocalReadServer(**{**values, **changes})

    async def close_writers(self):
        self.hasher.release.set()
        for writer in self.writers:
            writer.close()
        await asyncio.gather(*(writer.wait_closed() for writer in self.writers), return_exceptions=True)

    async def connect(self, path=None):
        reader, writer = await asyncio.open_unix_connection(str(path or self.path))
        self.writers.append(writer)
        return reader, writer

    async def request(self, peer, operation, **fields):
        reader, writer = peer
        writer.write((json.dumps({"v": 1, "id": "test-1", "op": operation, **fields}) + "\n").encode())
        await writer.drain()
        return json.loads(await asyncio.wait_for(reader.readline(), 2))

    async def login(self, peer):
        response = await self.request(peer, "login", password=PASSWORD)
        self.assertTrue(response["ok"], response)
        return response["data"]["token"]

    async def test_authenticated_read_and_logout_use_only_existing_service_and_store(self):
        peer = await self.connect()
        token = await self.login(peer)
        data = (await self.request(peer, "snapshot", token=token))["data"]
        self.assertEqual((len(data["sensors"]), len(data["actuators"])), (6, 6))
        self.assertTrue(all(item["evidence"]["freshness"] == "absent" for item in data["sensors"]))
        self.assertTrue((await self.request(peer, "logout", token=token))["ok"])
        self.assertEqual(await asyncio.wait_for(peer[0].read(1), 1), b"")
        self.assertEqual(list(self.store.pending_commands(10)), [])
        self.assertEqual(list(self.store.pending_outbox(10)), [])
        self.assertEqual(self.access._sessions, {})

    async def test_desktop_client_real_socket_login_read_logout_and_other_viewer_survives(self):
        module = desktop_client_module()
        client = module.LocalReadClient(self.path, os.geteuid())
        self.addCleanup(client.close)
        other = await self.connect()
        other_token = await self.login(other)
        principal = await asyncio.to_thread(client.login, PASSWORD)
        self.assertEqual(principal.scopes, ("sensors.read", "actuators.state.read"))
        data = await asyncio.to_thread(client.snapshot)
        self.assertEqual((len(data.sensors), len(data.actuators)), (6, 6))
        self.assertTrue(all(s.evidence.freshness == "absent" for s in data.sensors))
        await asyncio.to_thread(client.logout)
        self.assertTrue((await self.request(other, "snapshot", token=other_token))["ok"])
        self.assertEqual(list(self.store.pending_commands(10)), [])
        self.assertEqual(list(self.store.pending_outbox(10)), [])

    async def test_desktop_client_close_during_hash_cannot_deliver_late_session(self):
        module = desktop_client_module()
        client = module.LocalReadClient(self.path, os.geteuid())
        self.addCleanup(client.close)
        self.hasher.release.clear()
        task = asyncio.create_task(asyncio.to_thread(client.login, PASSWORD))
        await until(self.hasher.started.is_set)
        client.close()
        with self.assertRaises(module.LocalReadError):
            await task
        self.hasher.release.set()
        await until(lambda: self.access._pending is None)
        self.assertEqual(self.access._sessions, {})
        self.assertIsNone(client._token)

    async def test_desktop_client_rejects_real_insecure_endpoint_without_hashing(self):
        module = desktop_client_module()
        for mutate, restore in (
                (lambda: self.path.chmod(0o666), lambda: self.path.chmod(0o660)),
                (lambda: self.ipc.chmod(0o770), lambda: self.ipc.chmod(0o750))):
            mutate()
            try:
                client = module.LocalReadClient(self.path, os.geteuid())
                with self.assertRaises(module.LocalReadError) as caught:
                    await asyncio.to_thread(client.login, PASSWORD)
                self.assertEqual(caught.exception.code, "untrusted")
            finally:
                restore()
        client = module.LocalReadClient(self.path, os.geteuid() + 1)
        with self.assertRaises(module.LocalReadError):
            await asyncio.to_thread(client.login, PASSWORD)
        alias = self.root / "alias"
        alias.symlink_to(self.ipc, target_is_directory=True)
        client = module.LocalReadClient(alias / "read.sock", os.geteuid())
        with self.assertRaises(module.LocalReadError):
            await asyncio.to_thread(client.login, PASSWORD)
        self.assertEqual(self.hasher.calls, 0)

    async def test_desktop_client_no_reconnection_after_server_loss(self):
        module = desktop_client_module()
        client = module.LocalReadClient(self.path, os.geteuid())
        self.addCleanup(client.close)
        await asyncio.to_thread(client.login, PASSWORD)
        await self.server.close()
        with self.assertRaises(module.LocalReadError):
            await asyncio.to_thread(client.snapshot)
        self.assertIsNone(client._token)
        self.assertEqual(self.hasher.calls, 1)
        with self.assertRaises(module.LocalReadError):
            await asyncio.to_thread(client.snapshot)

    @unittest.skipUnless(getattr(os, "geteuid", lambda: -1)() == 0,
                         "different-UID server fixture requires disposable root container")
    async def test_desktop_client_checks_kernel_server_uid_even_with_trusted_path_owner(self):
        module = desktop_client_module()
        forged = self.ipc / "forged.sock"
        self.root.chmod(0o750)
        self.ipc.chmod(0o770)  # temporary fixture permits the child to bind
        script = """import os,socket,sys
os.setgid(0)
os.setuid(65534)
s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
s.bind(sys.argv[1])
s.listen(1)
s.settimeout(3)
print('ready',flush=True)
c,_=s.accept()
c.settimeout(3)
print(len(c.recv(4096)),flush=True)
c.close()
s.close()
"""
        process = await asyncio.create_subprocess_exec(sys.executable, "-c", script, str(forged),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        try:
            self.assertEqual(await asyncio.wait_for(process.stdout.readline(), 3), b"ready\n")
            self.ipc.chmod(0o750)
            os.chown(forged, 0, 0)
            forged.chmod(0o660)  # filesystem now looks trusted, but kernel peer is not root
            client = module.LocalReadClient(forged, 0)
            with self.assertRaises(module.LocalReadError) as caught:
                await asyncio.to_thread(client.login, PASSWORD)
            self.assertEqual(caught.exception.code, "untrusted")
            output, error = await asyncio.wait_for(process.communicate(), 4)
            self.assertEqual(process.returncode, 0, error.decode())
            self.assertEqual(output, b"0\n")  # no password/request reached the false server
            self.assertEqual(self.hasher.calls, 0)
        finally:
            self.ipc.chmod(0o750)
            if process.returncode is None:
                process.kill()
                await process.wait()

    async def test_another_connection_cannot_reuse_or_logout_others_token(self):
        first, other = await self.connect(), await self.connect()
        token = await self.login(first)
        self.assertEqual((await self.request(other, "logout", token=token))["error"]["code"], "denied")
        self.assertTrue((await self.request(first, "snapshot", token=token))["ok"])

    async def test_uid_comes_from_kernel_and_denied_peer_never_reaches_hasher(self):
        await self.server.close()
        self.server = self.make_server(allowed_uids=frozenset({os.geteuid() + 10000}))
        await self.server.start()
        self.addAsyncCleanup(self.server.close)
        peer = await self.connect()
        self.assertEqual(await asyncio.wait_for(peer[0].read(1), 1), b"")
        self.assertEqual(self.hasher.calls, 0)

    @unittest.skipUnless(getattr(os, "geteuid", lambda: -1)() == 0,
                         "different-UID child requires root in disposable test container")
    async def test_same_group_different_uid_child_cannot_bypass_kernel_allowlist(self):
        self.root.chmod(0o750)  # only disposable test parent, group traversal for child
        script = """import os,socket,sys
os.setgid(0)
os.setuid(65534)
s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
s.settimeout(2)
s.connect(sys.argv[1])
assert s.recv(1)==b''
s.close()
"""
        process = await asyncio.create_subprocess_exec(sys.executable, "-c", script, str(self.path),
                                                       stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        _, error = await asyncio.wait_for(process.communicate(), 4)
        self.assertEqual(process.returncode, 0, error.decode())
        self.assertEqual(self.hasher.calls, 0)

    async def test_permissions_are_restricted_and_preexisting_endpoint_is_not_replaced(self):
        details = self.path.lstat()
        self.assertEqual(stat.S_IMODE(details.st_mode), 0o660)
        self.assertEqual(details.st_uid, os.geteuid())
        duplicate = self.make_server()
        with self.assertRaises(LocalIPCError):
            await duplicate.start()
        self.assertEqual(self.path.lstat().st_ino, details.st_ino)
        await self.server.close()
        self.path.write_text("keep-this-file", encoding="ascii")
        with self.assertRaises(LocalIPCError):
            await self.make_server().start()
        self.assertEqual(self.path.read_text(), "keep-this-file")

    async def test_insecure_or_symlink_directory_is_rejected_without_permission_repair(self):
        await self.server.close()
        self.ipc.chmod(0o777)
        with self.assertRaises(LocalIPCError):
            await self.make_server().start()
        self.assertEqual(stat.S_IMODE(self.ipc.stat().st_mode), 0o777)
        self.ipc.chmod(0o750)
        alias = self.root / "alias"
        alias.symlink_to(self.ipc, target_is_directory=True)
        with self.assertRaises(LocalIPCError):
            await self.make_server(path=alias / "read.sock").start()

    async def test_relative_overlong_and_abstract_paths_never_bind(self):
        for path in (Path("relative.sock"), Path("\0abstract"), self.ipc / ("a" * 108)):
            with self.subTest(path=str(path)[:12]), self.assertRaises(LocalIPCError):
                await self.make_server(path=path).start()

    async def test_cleanup_preserves_a_replacement_socket_inode(self):
        self.path.unlink()
        replacement = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(replacement.close)
        replacement.bind(str(self.path))
        inode = self.path.lstat().st_ino
        await self.server.close()
        self.assertTrue(self.path.exists())
        self.assertEqual(self.path.lstat().st_ino, inode)

    async def test_start_cancellation_closes_native_socket_and_own_path(self):
        await self.server.close()
        cancelled = self.make_server()
        with patch("hydrobox_edge.adapters.unix_local_read.asyncio.start_unix_server",
                   side_effect=asyncio.CancelledError()):
            with self.assertRaises(asyncio.CancelledError):
                await cancelled.start()
        self.assertFalse(self.path.exists())

    async def test_invalid_oversized_and_control_frames_close_without_echoing(self):
        for wire in (b'{"v":1,"id":"x","op":"control","password":"secret"}\n',
                     b'{"v":1,"v":1}\n', b"x" * 5000 + b"\n", b"\xff\n"):
            reader, writer = await self.connect()
            writer.write(wire)
            await writer.drain()
            response = await asyncio.wait_for(reader.readline(), 2)
            self.assertEqual(json.loads(response)["error"]["code"], "invalid_request")
            self.assertNotIn(b"secret", response)
            self.assertEqual(await asyncio.wait_for(reader.read(1), 1), b"")
        self.assertEqual(self.hasher.calls, 0)

    async def test_connection_limit_is_bounded_before_creating_another_task(self):
        peers = [await self.connect() for _ in range(4)]
        await until(lambda: len(self.server._clients) == 4)
        extra = await self.connect()
        self.assertEqual(await asyncio.wait_for(extra[0].read(1), 1), b"")
        self.assertEqual(len(self.server._clients), 4)
        self.assertEqual(self.hasher.calls, 0)
        for _, writer in peers:
            writer.close()

    async def test_pipelined_login_is_rejected_without_a_late_session(self):
        reader, writer = await self.connect()
        self.hasher.release.clear()
        first = {"v": 1, "id": "one", "op": "login", "password": PASSWORD}
        second = {"v": 1, "id": "two", "op": "snapshot", "token": "a" * 64}
        writer.write((json.dumps(first) + "\n" + json.dumps(second) + "\n").encode())
        await writer.drain()
        response = json.loads(await asyncio.wait_for(reader.readline(), 2))
        self.assertEqual(response["error"]["code"], "invalid_request")
        self.hasher.release.set()
        await until(lambda: self.access._pending is None)
        self.assertEqual(self.access._sessions, {})
        self.assertEqual(self.source.calls, 0)

    async def test_source_failure_and_oversized_response_are_redacted_and_do_not_kill_listener(self):
        for name in ("failure", "oversized"):
            setattr(self.source, name, True)
            peer = await self.connect()
            token = await self.login(peer)
            response = await self.request(peer, "snapshot", token=token)
            self.assertEqual(response["error"]["code"], "unavailable")
            self.assertNotIn("private-source", str(response))
            setattr(self.source, name, False)
            await until(lambda: not self.access._sessions)
        healthy = await self.connect()
        token = await self.login(healthy)
        self.assertTrue((await self.request(healthy, "snapshot", token=token))["ok"])

    async def test_throttle_and_automatic_reads_preserve_service_policy(self):
        peer = await self.connect()
        for _ in range(5):
            response = await self.request(peer, "login", password=PASSWORD + "wrong")
            self.assertEqual(response["error"]["code"], "denied")
        response = await self.request(peer, "login", password=PASSWORD)
        self.assertEqual(response["error"], {"code": "throttled", "retry_after_ms": 30000})
        self.clock.advance_ms(30000)
        token = await self.login(peer)
        for _ in range(3):
            self.clock.advance_ms(29 * 60 * 1000)
            self.assertTrue((await self.request(peer, "snapshot", token=token))["ok"])

    async def test_disconnect_during_hash_invalidates_channel_without_releasing_worker_early(self):
        peer = await self.connect()
        self.hasher.release.clear()
        peer[1].write((json.dumps({"v": 1, "id": "pending", "op": "login", "password": PASSWORD}) + "\n").encode())
        await peer[1].drain()
        self.assertTrue(await asyncio.to_thread(self.hasher.started.wait, 2))
        peer[1].close()
        await until(lambda: self.access._attempt is not None and not self.access._attempt.active)
        other = await self.connect()
        self.assertEqual((await self.request(other, "login", password=PASSWORD))["error"]["code"], "busy")
        self.hasher.release.set()
        await until(lambda: self.access._pending is None)
        self.assertEqual(self.access._sessions, {})

    async def test_partial_frame_and_pending_login_timeout_are_bounded(self):
        await self.server.close()
        self.server = self.make_server(io_timeout=0.2)
        await self.server.start()
        self.addAsyncCleanup(self.server.close)
        reader, writer = await self.connect()
        writer.write(b"{")
        await writer.drain()
        self.assertEqual(json.loads(await asyncio.wait_for(reader.readline(), 2))["error"]["code"], "timeout")
        self.hasher.release.clear()
        peer = await self.connect()
        result = await self.request(peer, "login", password=PASSWORD)
        self.assertEqual(result["error"]["code"], "timeout")
        self.assertFalse(self.access._attempt.active)
        self.hasher.release.set()
        await until(lambda: self.access._pending is None)
        self.assertEqual(self.access._sessions, {})

    async def test_closing_listener_cancels_only_clients_not_the_owner_service(self):
        peer = await self.connect()
        await self.login(peer)
        await self.server.close()
        self.assertFalse(self.path.exists())
        self.assertEqual(self.access._sessions, {})
        self.assertFalse(self.access._closed)
        grant = await self.access.login(PASSWORD, channel=object())
        self.assertEqual(grant.principal.scopes, ("sensors.read", "actuators.state.read"))

    async def test_real_socket_reads_existing_single_serial_owner_without_sending_commands(self):
        serial = ScriptedSerial()
        session = PhysicalSession("11111111-1111-4111-8111-111111111111", clock=self.clock,
                                   codec=ProtocolV1Codec(), session_id_factory=lambda: "22222222-2222-4222-8222-222222222222")
        link = PhysicalLink(transport=serial, session=session, store=self.store)
        await link.connect()
        await link.handshake()
        self.addAsyncCleanup(link.close)
        # Snapshot expiry is deliberately shorter than the physical watchdog.
        self.server._source = EdgeLocalSnapshotSource(store=self.store, session=session, physical=link, freshness_ms=1000)
        await serial.emit("STATE", {"actuator_key": "water_pump", "state": "1", "basis": "output_applied",
                                    "boot_id": session.boot_id, "edge_session": session.edge_session, "uptime_ms": "100"})
        await until(lambda: self.store.reported_state("water_pump") is not None)
        peer = await self.connect()
        token = await self.login(peer)
        first = (await self.request(peer, "snapshot", token=token))["data"]["actuators"][-1]
        self.assertEqual(first["reported_state"], 1)
        self.assertEqual(first["evidence"]["freshness"], "current")
        self.clock.advance_ms(1000)
        later = (await self.request(peer, "snapshot", token=token))["data"]["actuators"][-1]
        self.assertEqual(later["evidence"]["freshness"], "stale")
        await self.request(peer, "logout", token=token)
        self.assertTrue(link.ready)
        self.assertEqual(serial.max_readers, 1)
        self.assertFalse(any(decode_frame(wire).message_type == "COMMAND" for wire in serial.sent))
