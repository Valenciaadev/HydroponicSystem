import copy
import json
from pathlib import Path, PurePosixPath
import socket
import stat
import struct
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from services.local_read_client import (
    ACTUATORS, MAX_RESPONSE, SCOPES, SENSOR_UNITS, LocalReadClient,
    LocalReadError, UnixReadConnection,
)


PASSWORD = "only a synthetic recovery phrase"
TOKEN = "a" * 64
PRINCIPAL = "11111111-1111-4111-8111-111111111111"
NOW = "2026-10-23T12:00:00.000Z"


def snapshot():
    evidence = {"observed_at": None, "age_ms": None, "freshness": "absent", "reason": "no_sample"}
    return {"generated_at": NOW,
            "sensors": [{"sensor_key": k, "unit": u, "status": None, "value": None,
                         "error_code": None, "evidence": copy.deepcopy(evidence)} for k, u in SENSOR_UNITS.items()],
            "actuators": [{"actuator_key": k, "reported_state": None, "basis": None,
                           "command_uuid": None, "evidence": copy.deepcopy(evidence)} for k in sorted(ACTUATORS)]}


class Connection:
    def __init__(self):
        self.requests = []
        self.closed = False
        self.response = None
        self.entered, self.release = threading.Event(), threading.Event()
        self.release.set()

    def exchange(self, wire, timeout):
        request = json.loads(wire)
        self.requests.append(request)
        self.entered.set()
        if not self.release.wait(2):
            raise AssertionError("test worker not released")
        if self.response is not None:
            return self.response(request)
        data = {"token": TOKEN, "principal_uuid": PRINCIPAL, "scopes": list(SCOPES)}
        if request["op"] == "snapshot":
            data = snapshot()
        elif request["op"] == "logout":
            data = {}
        return json.dumps({"v": 1, "id": request["id"], "ok": True, "data": data}).encode() + b"\n"

    def close(self):
        self.closed = True
        self.release.set()


class LocalReadClientTests(unittest.TestCase):
    def client(self, connection=None, **kwargs):
        connection = connection or Connection()
        client = LocalReadClient("/run/hydrobox/read.sock", 1000,
                                 connector=lambda *args: connection, **kwargs)
        self.addCleanup(client.close)
        return client, connection

    def test_exact_flow_returns_immutable_data_not_session_secret(self):
        client, port = self.client()
        principal = client.login(PASSWORD)
        self.assertEqual(principal.principal_uuid, PRINCIPAL)
        self.assertNotIn(TOKEN, repr(principal))
        data = client.snapshot()
        self.assertEqual((len(data.sensors), len(data.actuators)), (6, 6))
        self.assertFalse(any(s.is_live for s in data.sensors))
        self.assertTrue(all(s.value is None for s in data.sensors))
        self.assertIsNone(client.logout())
        self.assertTrue(port.closed)
        self.assertIsNone(client._token)
        self.assertEqual([r["op"] for r in port.requests], ["login", "snapshot", "logout"])
        self.assertEqual(len({r["id"] for r in port.requests}), 3)
        self.assertNotIn("password", port.requests[1])
        self.assertEqual(port.requests[1]["token"], TOKEN)

    def test_zero_missing_error_and_stale_remain_distinct(self):
        client, port = self.client()
        client.login(PASSWORD)
        data = snapshot()
        first = data["sensors"][0]
        first.update(status="ok", value=0, evidence={"observed_at": NOW, "age_ms": 0,
                     "freshness": "current", "reason": "current_session_sample"})
        second = data["sensors"][1]
        second.update(status="missing", error_code="unavailable", evidence=first["evidence"])
        data["sensors"][2].update(status="ok", value=3, evidence={**first["evidence"], "freshness": "stale"})
        port.response = lambda r: json.dumps({"v": 1, "id": r["id"], "ok": True, "data": data}).encode() + b"\n"
        result = client.snapshot()
        self.assertTrue(result.sensors[0].is_live)
        self.assertEqual(result.sensors[0].value, 0)
        self.assertFalse(result.sensors[1].is_live)
        self.assertIsNone(result.sensors[1].value)
        self.assertFalse(result.sensors[2].is_live)

    def test_password_validation_never_connects_or_normalizes(self):
        for bad in (None, True, "a" * 14, "a" * 129, "a" * 15 + "\ud800"):
            with self.subTest(kind=type(bad)):
                client, port = self.client()
                with self.assertRaises(LocalReadError) as caught:
                    client.login(bad)
                self.assertEqual(caught.exception.code, "invalid_request")
                self.assertEqual(port.requests, [])
        client, port = self.client()
        phrase = " " * 15
        client.login(phrase)
        self.assertEqual(port.requests[0]["password"], phrase)

    def test_invalid_login_data_never_admits_or_exposes_secret(self):
        for change in ({"token": "bad"}, {"principal_uuid": "email@example.test"},
                       {"scopes": [*SCOPES, "actuators.write"]}, {"extra": TOKEN}):
            with self.subTest(fields=list(change)):
                client, port = self.client()
                data = {"token": TOKEN, "principal_uuid": PRINCIPAL, "scopes": list(SCOPES), **change}
                port.response = lambda r: json.dumps({"v": 1, "id": r["id"], "ok": True, "data": data}).encode() + b"\n"
                with self.assertRaises(LocalReadError) as caught:
                    client.login(PASSWORD)
                self.assertEqual(caught.exception.code, "invalid_response")
                self.assertNotIn(TOKEN, str(caught.exception))
                self.assertIsNone(client._token)
                self.assertTrue(port.closed)

    def test_malformed_envelopes_fail_closed_without_replay(self):
        variations = (
            lambda r: b"\xff\n", lambda r: b"{}", lambda r: b"x" * (MAX_RESPONSE + 1) + b"\n",
            lambda r: b'{"v":1,"v":1}\n', lambda r: b'{"value":NaN}\n',
            lambda r: b"[" * 2000 + b"0" + b"]" * 2000 + b"\n",
            lambda r: json.dumps({"v": True, "id": r["id"], "ok": True, "data": {}}).encode() + b"\n",
            lambda r: json.dumps({"v": 1, "id": "wrong", "ok": True, "data": {}}).encode() + b"\n",
            lambda r: json.dumps({"v": 1, "id": r["id"], "ok": 1, "data": {}}).encode() + b"\n",
            lambda r: json.dumps({"v": 1, "id": r["id"], "ok": False, "error": {"code": "secret"}}).encode() + b"\n",
        )
        for response in variations:
            with self.subTest(response=variations.index(response)):
                client, port = self.client()
                port.response = response
                with self.assertRaises(LocalReadError) as caught:
                    client.login(PASSWORD)
                self.assertEqual(caught.exception.code, "invalid_response")
                self.assertTrue(port.closed)
                self.assertEqual(len(port.requests), 1)

    def test_errors_are_bounded_and_retry_is_never_automatic(self):
        for code in ("denied", "busy", "throttled", "unavailable", "timeout", "invalid_request"):
            with self.subTest(code=code):
                client, port = self.client()
                error = {"code": code}
                if code == "throttled":
                    error["retry_after_ms"] = 30000
                port.response = lambda r: json.dumps({"v": 1, "id": r["id"], "ok": False, "error": error}).encode() + b"\n"
                with self.assertRaises(LocalReadError) as caught:
                    client.login(PASSWORD)
                self.assertEqual(caught.exception.code, code)
                self.assertEqual(len(port.requests), 1)
                self.assertTrue(port.closed)

    def test_bad_throttle_and_extra_fields_are_not_public_diagnostics(self):
        for error in ({"code": "throttled", "retry_after_ms": True},
                      {"code": "throttled", "retry_after_ms": 30001},
                      {"code": "denied", "detail": PASSWORD}):
            client, port = self.client()
            port.response = lambda r: json.dumps({"v": 1, "id": r["id"], "ok": False, "error": error}).encode() + b"\n"
            with self.assertRaises(LocalReadError) as caught:
                client.login(PASSWORD)
            self.assertEqual(caught.exception.code, "invalid_response")
            self.assertNotIn(PASSWORD, repr(caught.exception))

    def test_invalid_snapshot_shapes_and_evidence_are_not_displayed(self):
        mutations = (
            lambda d: d["sensors"].pop(),
            lambda d: d["sensors"].__setitem__(1, d["sensors"][0]),
            lambda d: d["sensors"][0].update(unit="wrong"),
            lambda d: d["sensors"][0].update(status="ok", value=True),
            lambda d: d["sensors"][0].update(status="ok", value=float("inf")),
            lambda d: d["sensors"][0].update(status="missing", error_code="\ud800"),
            lambda d: d["sensors"][0]["evidence"].update(freshness="current"),
            lambda d: d["sensors"][0]["evidence"].update(age_ms=True),
            lambda d: d["actuators"][0].update(reported_state=True),
            lambda d: d["actuators"][0].update(reported_state=1, basis="desired"),
            lambda d: d["actuators"][0].update(command_uuid="bad"),
            lambda d: d.update(generated_at="2026-10-23"),
            lambda d: d["sensors"][0].update(status="ok", value=0,
                evidence={"observed_at": "2026-10-24T12:00:00.000Z", "age_ms": 0,
                          "freshness": "current", "reason": "current_session_sample"}),
        )
        for mutate in mutations:
            client, port = self.client()
            client.login(PASSWORD)
            data = snapshot()
            mutate(data)
            port.response = lambda r: json.dumps({"v": 1, "id": r["id"], "ok": True, "data": data}).encode() + b"\n"
            with self.assertRaises(LocalReadError) as caught:
                client.snapshot()
            self.assertEqual(caught.exception.code, "invalid_response")
            self.assertIsNone(client._token)
            self.assertTrue(port.closed)

    def test_close_interrupts_worker_and_prevents_late_grant(self):
        client, port = self.client()
        port.release.clear()
        results = []
        def work():
            try:
                results.append(client.login(PASSWORD))
            except LocalReadError as exc:
                results.append(exc.code)
        worker = threading.Thread(target=work)
        worker.start()
        self.addCleanup(worker.join, 3)
        self.assertTrue(port.entered.wait(1))
        with self.assertRaises(LocalReadError) as caught:
            client.snapshot()
        self.assertEqual(caught.exception.code, "busy")
        client.close()
        worker.join(2)
        self.assertEqual(results, ["cancelled"])
        self.assertIsNone(client._token)

    def test_close_during_connect_sends_no_password(self):
        port = Connection()
        client = None
        def connect(*args):
            client.close()
            return port
        client = LocalReadClient("/path", 1, connector=connect)
        with self.assertRaises(LocalReadError) as caught:
            client.login(PASSWORD)
        self.assertEqual(caught.exception.code, "cancelled")
        self.assertEqual(port.requests, [])
        self.assertTrue(port.closed)

    def test_read_before_login_and_reuse_after_close_never_connect(self):
        client, port = self.client()
        with self.assertRaises(LocalReadError):
            client.snapshot()
        with self.assertRaises(LocalReadError):
            client.login(PASSWORD)
        self.assertEqual(port.requests, [])

    def test_no_edge_dependency_api_credentials_or_activation(self):
        source = (Path(__file__).resolve().parents[1] / "services/local_read_client.py").read_text(encoding="utf-8")
        for forbidden in ("hydrobox_edge", "PyQt", "sqlite3", "serial.Serial", "APIHumanSession", "QTimer"):
            self.assertNotIn(forbidden, source)
        self.assertNotIn("local_read_client", (Path(__file__).resolve().parents[1] / "main.py").read_text(encoding="utf-8"))


class UnixConnectionValidationTests(unittest.TestCase):
    def test_server_identity_is_checked_before_first_write(self):
        connection = unittest.mock.Mock()
        connection.getsockopt.return_value = struct.pack("3i", 42, 1000, 1000)
        with patch("services.local_read_client.sys.platform", "linux"), \
                patch("services.local_read_client.Path", PurePosixPath), \
                patch("services.local_read_client.socket.SO_PEERCRED", 17, create=True), \
                patch("services.local_read_client.socket.AF_UNIX", 1, create=True), \
                patch("services.local_read_client.socket.socket", return_value=connection), \
                patch.object(UnixReadConnection, "_endpoint", side_effect=[(1, 2), (1, 2)]):
            port = UnixReadConnection("/run/hydrobox/read.sock", 1000, 1)
            connection.sendall.assert_not_called()
            port.close()

    def test_wrong_peer_replaced_inode_and_bad_path_send_nothing(self):
        for uid, identity in ((1001, (1, 2)), (1000, (1, 3))):
            connection = unittest.mock.Mock()
            connection.getsockopt.return_value = struct.pack("3i", 42, uid, 1000)
            with patch("services.local_read_client.sys.platform", "linux"), \
                    patch("services.local_read_client.Path", PurePosixPath), \
                    patch("services.local_read_client.socket.SO_PEERCRED", 17, create=True), \
                    patch("services.local_read_client.socket.AF_UNIX", 1, create=True), \
                    patch("services.local_read_client.socket.socket", return_value=connection), \
                    patch.object(UnixReadConnection, "_endpoint", side_effect=[(1, 2), identity]):
                with self.assertRaises(LocalReadError):
                    UnixReadConnection("/run/hydrobox/read.sock", 1000, 1)
                connection.sendall.assert_not_called()
                connection.close.assert_called_once()
        for path in ("relative.sock", "/run/../read.sock", "/run/\0read", "/" + "a" * 108):
            with patch("services.local_read_client.sys.platform", "linux"), \
                    patch("services.local_read_client.Path", PurePosixPath), \
                    patch("services.local_read_client.socket.SO_PEERCRED", 17, create=True), \
                    patch("services.local_read_client.socket.AF_UNIX", 1, create=True), \
                    patch("services.local_read_client.socket.socket") as create:
                with self.assertRaises(LocalReadError):
                    UnixReadConnection(path, 1000, 1)
                create.assert_not_called()

    def test_endpoint_checks_socket_owner_group_modes_and_ancestors(self):
        def info(mode, uid=1000, gid=1000, inode=2):
            return SimpleNamespace(st_mode=mode, st_uid=uid, st_gid=gid, st_ino=inode, st_dev=1)
        directory = info(stat.S_IFDIR | 0o750)
        root = info(stat.S_IFDIR | 0o755, uid=0)
        endpoint = info(stat.S_IFSOCK | 0o660)
        cases = ((directory, root, endpoint),
                 (info(stat.S_IFDIR | 0o770), root, endpoint),
                 (directory, info(stat.S_IFLNK | 0o777), endpoint),
                 (directory, root, info(stat.S_IFREG | 0o660)),
                 (directory, root, info(stat.S_IFSOCK | 0o666)),
                 (directory, root, info(stat.S_IFSOCK | 0o660, uid=1001)),
                 (directory, root, info(stat.S_IFSOCK | 0o660, gid=1001)))
        for index, (parent, ancestor, leaf) in enumerate(cases):
            with patch.object(Path, "lstat", side_effect=[parent, ancestor, leaf]):
                if index == 0:
                    self.assertEqual(UnixReadConnection._endpoint(Path("/ipc/read.sock"), 1000), (1, 2))
                else:
                    with self.assertRaises(LocalReadError):
                        UnixReadConnection._endpoint(Path("/ipc/read.sock"), 1000)

    def test_total_deadline_and_framing_not_per_chunk_timeout(self):
        port = object.__new__(UnixReadConnection)
        connection = unittest.mock.Mock()
        port._socket = connection
        connection.recv.side_effect = [b"a", b"b"]
        with patch("services.local_read_client.time.monotonic", side_effect=[0, 0, 0, 6]):
            with self.assertRaises(LocalReadError) as caught:
                port.exchange(b"{}\n", 5)
            self.assertEqual(caught.exception.code, "timeout")
        for chunks in ([b"{}\n{}\n"], [b"{}\nextra"], [b"x" * 4096] * 9, [b""]):
            connection.recv.side_effect = chunks
            with self.assertRaises(LocalReadError):
                port.exchange(b"{}\n", 5)

    def test_windows_has_no_tcp_fallback(self):
        with patch("services.local_read_client.sys.platform", "win32"), \
                patch("services.local_read_client.socket.socket") as create:
            with self.assertRaises(LocalReadError) as caught:
                UnixReadConnection("/path", 1000, 1)
            self.assertEqual(caught.exception.code, "unsupported")
            create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
