import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from hydrobox_edge.adapters.unix_local_read import LocalIPCError, UnixLocalReadServer
from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec, encode_frame
from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.event_router import PhysicalEventRouter
from hydrobox_edge.application.local_snapshot_source import EdgeLocalSnapshotSource
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.application.telemetry_coordinator import TelemetryCoordinator
from hydrobox_edge.domain.local_read_protocol import (
    MAX_REQUEST_BYTES, InvalidLocalRequest, decode_request, encode_response, snapshot_document,
)
from hydrobox_edge.domain.errors import StoreError
from tests.unit.test_physical_session import activate_session


class LocalReadProtocolTests(unittest.TestCase):
    def test_only_three_exact_request_shapes_are_accepted(self):
        for operation, value in (("login", {"password": "synthetic phrase"}),
                                 ("snapshot", {"token": "a" * 64}), ("logout", {"token": "b" * 64})):
            request = {"v": 1, "id": "request-1", "op": operation, **value}
            self.assertEqual(decode_request((json.dumps(request) + "\n").encode()), request)
            with self.assertRaises(InvalidLocalRequest):
                decode_request((json.dumps({**request, "uid": 0}) + "\n").encode())

    def test_invalid_requests_do_not_echo_input_or_accept_control(self):
        invalid = (
            b"", b"{}", b"[]\n", b"{}\n{}\n", b"\xff\n",
            b'{"v":1,"v":1,"id":"a","op":"login","password":"secret"}\n',
            b'{"v":true,"id":"a","op":"login","password":"secret"}\n',
            b'{"v":1,"id":"a","op":"control","token":"secret"}\n',
            b'{"v":1,"id":"a","op":"login","password":NaN}\n',
            b'{"v":1,"id":"a","op":"login","password":{}}\n',
            b'{"v":1,"id":"a","op":"snapshot","token":"short"}\n',
            b"[" * 2000 + b"0" + b"]" * 2000 + b"\n",
            b" " * MAX_REQUEST_BYTES + b"\n",
        )
        for wire in invalid:
            with self.subTest(wire=wire[:10]), self.assertRaises(InvalidLocalRequest) as raised:
                decode_request(wire)
            self.assertNotIn("secret", str(raised.exception))

    def test_response_rejects_non_finite_oversized_or_unknown_objects(self):
        for value in ({"value": float("nan")}, {"value": "a" * 32768}, {"value": object()},
                      {"value": datetime(2026, 1, 1)}):
            with self.assertRaises(ValueError):
                encode_response(value)
        with self.assertRaises(ValueError):
            snapshot_document({"password": "not-a-snapshot"})

    def test_endpoint_configuration_requires_an_explicit_uid_allowlist(self):
        for values in (frozenset(), frozenset({True}), frozenset({-1}), {0}):
            with self.assertRaises(ValueError):
                UnixLocalReadServer(path=Path("/tmp/not-opened.sock"), allowed_uids=values,
                                    access=None, source=None)

    def test_non_linux_start_never_falls_back_to_tcp_or_named_pipe(self):
        server = UnixLocalReadServer(path=Path("/tmp/not-opened.sock"), allowed_uids=frozenset({0}),
                                     access=None, source=None)
        with patch("hydrobox_edge.adapters.unix_local_read.sys.platform", "win32"):
            with self.assertRaises(LocalIPCError):
                asyncio.run(server.start())

    def test_missing_kernel_peer_credentials_close_before_creating_a_task(self):
        server = UnixLocalReadServer(path=Path("/tmp/not-opened.sock"), allowed_uids=frozenset({0}),
                                     access=None, source=None)
        writer = Mock()
        writer.get_extra_info.return_value = None
        server._accept(None, writer)
        writer.close.assert_called_once_with()
        self.assertEqual(server._clients, {})


class LocalReadSourceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = SQLiteEventStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.addCleanup(self.store.close)
        self.clock = FakeClock(datetime(2026, 10, 23, 12, tzinfo=timezone.utc))
        self.session = PhysicalSession(
            "11111111-1111-4111-8111-111111111111", clock=self.clock, codec=ProtocolV1Codec(),
            session_id_factory=lambda: "22222222-2222-4222-8222-222222222222",
            required_capability_keys=frozenset({"water_level", "water_pump"}),
        )
        activate_session(self.session)
        self.telemetry = TelemetryCoordinator(store=self.store, clock=self.clock)
        self.router = PhysicalEventRouter(store=self.store, session=self.session, telemetry=self.telemetry)
        self.physical = SimpleNamespace(ready=True, telemetry_freshness=self.router.telemetry_freshness,
                                        reported_state_freshness=self.router.reported_state_freshness)
        self.source = EdgeLocalSnapshotSource(store=self.store, session=self.session,
                                              physical=self.physical, freshness_ms=5000)

    def seed(self):
        self.telemetry.handle({
            "boot_id": self.session.boot_id, "edge_session": self.session.edge_session,
            "batch_seq": 1, "batch_size": 6, "index": 0, "sensor_key": "water_level",
            "unit": "cm", "status": "ok", "value": 0, "uptime_ms": 100,
        })
        self.router.handle(encode_frame("STATE", 40, {
            "boot_id": self.session.boot_id, "edge_session": self.session.edge_session,
            "actuator_key": "water_pump", "state": "1", "basis": "output_applied", "uptime_ms": "100",
        }))

    def test_source_reads_existing_state_without_persisting_or_dispatching(self):
        self.seed()
        before = list(self.store.journal_events())
        snapshot = self.source.snapshot()
        self.assertEqual((len(snapshot.sensors), len(snapshot.actuators)), (6, 6))
        self.assertTrue(next(item for item in snapshot.sensors if item.sensor_key == "water_level").is_live)
        self.assertEqual(snapshot.actuators[-1].reported_state, 1)
        self.assertEqual(snapshot.actuators[-1].evidence.freshness, "current")
        self.assertEqual(list(self.store.journal_events()), before)
        self.assertEqual(list(self.store.pending_commands(10)), [])
        document = json.loads(encode_response(snapshot_document(snapshot)))
        water = next(item for item in document["sensors"] if item["sensor_key"] == "water_level")
        self.assertEqual(water["value"], 0)
        self.assertTrue(document["generated_at"].endswith("Z"))
        self.assertNotIn("acknowledged", str(document))

    def test_repeated_reads_do_not_refresh_age_and_disconnect_cannot_be_live(self):
        self.seed()
        self.source.snapshot()
        self.clock.advance_ms(5000)
        self.assertEqual(self.source.snapshot().actuators[-1].evidence.freshness, "stale")
        self.physical.ready = False
        self.session.disconnect()
        self.assertFalse(any(item.is_live for item in self.source.snapshot().sensors))

    def test_empty_data_is_absent_and_store_error_is_not_empty_success(self):
        self.assertTrue(all(item.evidence.freshness == "absent" for item in self.source.snapshot().sensors))
        self.store.close()
        with self.assertRaises(StoreError):
            self.source.snapshot()
