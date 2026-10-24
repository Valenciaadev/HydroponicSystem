"""Synchronous root-only client; no SQLite, hashing, retries or physical control."""
import os
from pathlib import Path
import secrets
import socket
import stat
import struct
import sys
import time

from ..domain.local_admin_protocol import (
    MAX_BYTES, canonical_uuid, decode_document, encode_document,
)
from ..domain.local_recovery import RecoveryProvisionReceipt, password_bytes


class LocalAdminError(Exception):
    def __init__(self, code="unavailable"):
        self.code = code if code in {"unavailable", "unsupported", "denied", "untrusted", "invalid_response",
                                    "invalid_request", "busy", "conflict", "timeout"} else "unavailable"
        super().__init__("local recovery administration: " + self.code)


class LocalAdminClient:
    def __init__(self, path, server_uid):
        self._socket = None
        if sys.platform != "linux" or not hasattr(socket, "SO_PEERCRED"):
            raise LocalAdminError("unsupported")
        if os.geteuid() != 0:
            raise LocalAdminError("denied")
        try:
            path = Path(path)
            if (type(server_uid) is not int or not 0 <= server_uid <= 0x7FFFFFFF
                    or not path.is_absolute() or ".." in path.parts or "\0" in str(path)
                    or len(os.fsencode(path)) >= 108):
                raise LocalAdminError("untrusted")
            before = self._endpoint(path, server_uid)
            self._socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._socket.settimeout(5)
            self._socket.connect(str(path))
            pid, uid, gid = struct.unpack("3i", self._socket.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if pid <= 0 or gid < 0 or uid != server_uid or before != self._endpoint(path, server_uid):
                raise LocalAdminError("untrusted")
        except Exception:
            self.close()
            raise LocalAdminError("untrusted") from None

    @staticmethod
    def _endpoint(path, uid):
        for index, directory in enumerate((path.parent, *path.parent.parents)):
            data = directory.lstat()
            sticky = index > 0 and data.st_uid == 0 and data.st_mode & stat.S_ISVTX
            if (not stat.S_ISDIR(data.st_mode) or data.st_uid not in (0, uid)
                    or (data.st_mode & 0o022 and not sticky)
                    or (index == 0 and (data.st_uid != uid or stat.S_IMODE(data.st_mode) != 0o700))):
                raise LocalAdminError("untrusted")
        data = path.lstat()
        if not stat.S_ISSOCK(data.st_mode) or data.st_uid != uid or stat.S_IMODE(data.st_mode) != 0o600:
            raise LocalAdminError("untrusted")
        return data.st_dev, data.st_ino

    def _exchange(self, operation, **fields):
        correlation = secrets.token_hex(16)
        deadline = time.monotonic() + 5
        def remaining():
            left = deadline - time.monotonic()
            if left <= 0:
                raise LocalAdminError("timeout")
            self._socket.settimeout(left)
        try:
            remaining()
            self._socket.sendall(encode_document({"v": 1, "id": correlation, "op": operation, **fields}))
            response = bytearray()
            while True:
                remaining()
                chunk = self._socket.recv(min(1024, MAX_BYTES + 1 - len(response)))
                if not chunk:
                    raise LocalAdminError()
                response.extend(chunk)
                if len(response) > MAX_BYTES:
                    raise LocalAdminError("invalid_response")
                if b"\n" in chunk:
                    if response.count(b"\n") != 1 or not response.endswith(b"\n"):
                        raise LocalAdminError("invalid_response")
                    break
            document = decode_document(bytes(response))
            if document["id"] != correlation or type(document.get("ok")) is not bool:
                raise LocalAdminError("invalid_response")
            if document["ok"]:
                if set(document) != {"v", "id", "ok", "data"} or type(document["data"]) is not dict:
                    raise LocalAdminError("invalid_response")
                return document["data"]
            if (set(document) != {"v", "id", "ok", "error"} or type(document["error"]) is not dict
                    or set(document["error"]) != {"code"}
                    or document["error"]["code"] not in {"busy", "conflict", "unavailable", "timeout", "invalid_request"}):
                raise LocalAdminError("invalid_response")
            raise LocalAdminError(document["error"]["code"])
        except LocalAdminError:
            self.close()
            raise
        except socket.timeout:
            self.close()
            raise LocalAdminError("timeout") from None
        except Exception:
            self.close()
            raise LocalAdminError("invalid_response") from None

    def status(self):
        data = self._exchange("status")
        if set(data) != {"generation"} or (data["generation"] is not None and not canonical_uuid(data["generation"])):
            self.close()
            raise LocalAdminError("invalid_response")
        return data["generation"]

    def provision(self, password, *, expected_generation):
        password_bytes(password)
        if expected_generation is not None and not canonical_uuid(expected_generation):
            raise ValueError("invalid expected generation")
        data = self._exchange("provision", password=password, expected_generation=expected_generation)
        if (set(data) != {"principal_uuid", "generation", "operation_uuid"}
                or not all(canonical_uuid(value) for value in data.values())
                or data["generation"] == expected_generation):
            self.close()
            raise LocalAdminError("invalid_response")
        return RecoveryProvisionReceipt(**data)

    def close(self):
        connection, self._socket = self._socket, None
        if connection is not None:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            connection.close()
