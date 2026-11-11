"""Linux-only filesystem IPC adapter, supplied to the existing Edge owner.

Runtime ownership is separate; no directory provisioning or central identity.
V1 remains read-only; V2 control uses the same authenticated owner/coordinator.
Desktop's endpoint/server verification lives in its own client.
"""

from __future__ import annotations

import asyncio
import math
import os
from pathlib import Path
import socket
import stat
import struct
import sys

from ..application.local_recovery import LocalRecoveryAccess
from ..application.local_camera_authority import CAMERA_SCOPE
from ..domain.local_policies import POLICY_SCOPE, PolicyRevisionChanged
from ..domain.local_read_protocol import (
    MAX_REQUEST_BYTES, CONTROL_SCOPE, InvalidLocalRequest, decode_request, encode_response, snapshot_document,
)
from ..domain.commands import CommandOperation, PhysicalCommand
from ..domain.errors import CommandHandoffBlocked, TransientAdapterError
from ..domain.local_recovery import (
    IDLE_MS, RecoveryBusy, RecoveryDenied, RecoveryThrottled,
)
from ..ports.local_snapshot import LocalPolicySource, LocalSnapshotSource

MAX_CONNECTIONS = 4


class LocalIPCError(RuntimeError):
    def __init__(self):
        super().__init__("local read endpoint is unavailable or insecure")


def _validate_parent(path: Path):
    if (not path.is_absolute() or ".." in path.parts or "\0" in str(path)
            or len(os.fsencode(path)) >= 108):
        raise LocalIPCError()
    owner = os.geteuid()
    for index, directory in enumerate((path.parent, *path.parent.parents)):
        details = directory.lstat()
        if not stat.S_ISDIR(details.st_mode) or details.st_uid not in {0, owner}:
            raise LocalIPCError()
        writable = details.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
        sticky_root_ancestor = index > 0 and details.st_uid == 0 and details.st_mode & stat.S_ISVTX
        if writable and not sticky_root_ancestor:
            raise LocalIPCError()
        if index == 0 and (details.st_uid != owner or details.st_mode & stat.S_IRWXO):
            raise LocalIPCError()
    return path.parent.lstat()


def _peer_uid(writer: asyncio.StreamWriter) -> int:
    peer = writer.get_extra_info("socket")
    if peer is None:
        raise LocalIPCError()
    pid, uid, gid = struct.unpack("3i", peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    if pid <= 0 or uid < 0 or gid < 0:
        raise LocalIPCError()
    return uid


class UnixLocalEndpoint:
    """Filesystem ownership/client drain shared by the two distinct protocols."""
    def __init__(self, *, path: Path, allowed_uids: frozenset[int],
                 io_timeout: float = 5.0, private: bool = False, max_clients: int = MAX_CONNECTIONS):
        if (not isinstance(path, Path) or type(allowed_uids) is not frozenset or not allowed_uids
                or any(type(uid) is not int or not 0 <= uid < 2**32 for uid in allowed_uids)
                or not math.isfinite(io_timeout) or io_timeout <= 0
                or type(max_clients) is not int or not 1 <= max_clients <= MAX_CONNECTIONS):
            raise ValueError("invalid local endpoint settings")
        self._path, self._allowed_uids = path, allowed_uids
        self._io_timeout = io_timeout
        self._private, self._max_clients = private, max_clients
        self._mode = 0o600 if private else 0o660
        self._server: asyncio.AbstractServer | None = None
        self._identity: tuple[int, int] | None = None
        self._clients: dict[asyncio.Task, asyncio.StreamWriter] = {}
        self._closing = True

    async def start(self) -> None:
        if sys.platform != "linux" or not hasattr(socket, "SO_PEERCRED") or self._server is not None:
            raise LocalIPCError()
        native = None
        try:
            directory = _validate_parent(self._path)
            if self._private and stat.S_IMODE(directory.st_mode) != 0o700:
                raise LocalIPCError()
            if self._path.exists() or self._path.is_symlink():
                raise LocalIPCError()
            native = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            native.setblocking(False)
            native.bind(str(self._path))
            details = self._path.lstat()
            if not stat.S_ISSOCK(details.st_mode) or details.st_uid != os.geteuid():
                raise LocalIPCError()
            self._identity = (details.st_dev, details.st_ino)
            if details.st_gid != directory.st_gid:
                os.chown(self._path, -1, directory.st_gid)
            os.chmod(self._path, self._mode)
            details = self._path.lstat()
            if ((details.st_dev, details.st_ino) != self._identity
                    or stat.S_IMODE(details.st_mode) != self._mode or details.st_gid != directory.st_gid):
                raise LocalIPCError()
            self._server = await asyncio.start_unix_server(
                self._accept, sock=native, backlog=MAX_CONNECTIONS,
                limit=MAX_REQUEST_BYTES, start_serving=False,
            )
            self._closing = False
            await self._server.start_serving()
        except BaseException as error:
            if native is not None:
                native.close()
            if self._server is not None:
                self._server.close()
                await self._server.wait_closed()
                self._server = None
            self._closing = True
            self._remove_owned_socket()
            if isinstance(error, asyncio.CancelledError):
                raise
            raise LocalIPCError() from None

    def _remove_owned_socket(self):
        if self._identity is None:
            return
        try:
            details = self._path.lstat()
            if stat.S_ISSOCK(details.st_mode) and (details.st_dev, details.st_ino) == self._identity:
                self._path.unlink()
        except FileNotFoundError:
            pass
        self._identity = None

    def _accept(self, reader, writer):
        try:
            allowed = _peer_uid(writer) in self._allowed_uids
        except (OSError, ValueError, struct.error, LocalIPCError):
            allowed = False
        if self._closing or len(self._clients) >= self._max_clients or not allowed:
            writer.close()
            return
        task = asyncio.create_task(self._serve(reader, writer), name="edge-local-ipc-client")
        self._clients[task] = writer
        task.add_done_callback(self._finished)

    def _finished(self, task):
        self._clients.pop(task, None)
        if not task.cancelled():
            task.exception()

    async def _serve(self, reader, writer):
        raise NotImplementedError

    async def close(self) -> None:
        self._closing = True
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        clients = tuple(self._clients.items())
        for task, writer in clients:
            writer.close()
            task.cancel()
        try:
            await asyncio.gather(*(task for task, _ in clients), return_exceptions=True)
        finally:
            self._remove_owned_socket()


class UnixLocalReadServer(UnixLocalEndpoint):
    def __init__(self, *, path: Path, allowed_uids: frozenset[int],
                 access: LocalRecoveryAccess, source: LocalSnapshotSource, io_timeout: float = 5.0,
                 coordinator=None, camera_authority=None, policies: LocalPolicySource | None = None):
        super().__init__(path=path, allowed_uids=allowed_uids, io_timeout=io_timeout)
        self._access, self._source = access, source
        self._coordinator = coordinator
        self._camera_authority = camera_authority
        self._policies = policies
        if coordinator is not None:
            coordinator.bind_local_recovery(access)

    async def _line(self, reader, authenticated):
        timeout = IDLE_MS / 1000 if authenticated else self._io_timeout
        first = await asyncio.wait_for(reader.read(1), timeout)
        if not first:
            return None
        if first == b"\n":
            raise InvalidLocalRequest()
        rest = await asyncio.wait_for(reader.readuntil(b"\n"), self._io_timeout)
        return first + rest

    async def _send(self, writer, response):
        writer.write(encode_response(response))
        await asyncio.wait_for(writer.drain(), self._io_timeout)

    async def _login(self, reader, password, channel):
        # A pending login must notice EOF, not wait for a late successful hash.
        # Pipelining is not part of v1; an extra byte before the response closes it.
        login = asyncio.create_task(self._access.login(password, channel=channel))
        incoming = asyncio.create_task(reader.read(1))
        try:
            done, _ = await asyncio.wait({login, incoming}, timeout=self._io_timeout,
                                         return_when=asyncio.FIRST_COMPLETED)
            if incoming in done:
                if incoming.result():
                    raise InvalidLocalRequest()
                raise ConnectionError()
            if login not in done:
                raise asyncio.TimeoutError()
            return login.result()
        except BaseException:
            self._access.close_channel(channel)
            raise
        finally:
            for task in (login, incoming):
                if not task.done():
                    task.cancel()
            await asyncio.gather(login, incoming, return_exceptions=True)

    async def _command(self, reader, request, channel):
        command = PhysicalCommand(request['command_uuid'], CommandOperation.SET_STATE,
                                  actuator_key=request['actuator_key'], state=request['state'])
        operation = asyncio.create_task(self._coordinator.submit_local(
            command, token=request['token'], channel=channel), name='edge-local-command')
        incoming = asyncio.create_task(reader.read(1))
        try:
            done, _ = await asyncio.wait({operation, incoming}, timeout=self._io_timeout,
                                         return_when=asyncio.FIRST_COMPLETED)
            if incoming in done:
                if incoming.result():
                    raise InvalidLocalRequest()
                raise ConnectionError()
            if operation not in done:
                raise asyncio.TimeoutError()
            return operation.result()
        except (CommandHandoffBlocked, TransientAdapterError):
            raise
        except BaseException:
            self._access.close_channel(channel)
            raise
        finally:
            incoming.cancel()
            await asyncio.gather(incoming, return_exceptions=True)
            # Retire queued admission through its auth guard; never cancel an
            # already admitted physical operation or release its store early.
            while not operation.done():
                try:
                    await asyncio.shield(operation)
                except asyncio.CancelledError:
                    self._access.close_channel(channel)
                except Exception:
                    break
            if operation.done() and not operation.cancelled():
                operation.exception()

    async def _serve(self, reader, writer):
        channel = object()  # generated by server AFTER kernel peer validation
        authenticated = False
        correlation = None
        version = None
        last_command = None
        try:
            while not self._closing:
                correlation = None
                try:
                    wire = await self._line(reader, authenticated)
                    if wire is None:
                        break
                    request = decode_request(wire, allow_control=True,
                                             allow_camera=self._camera_authority is not None,
                                             allow_policies=self._policies is not None)
                    if version is not None and request['v'] != version:
                        raise InvalidLocalRequest()
                    version = request['v']
                    correlation = request["id"]
                    operation = request["op"]
                    if operation == "login":
                        grant = await self._login(reader, request.pop("password"), channel)
                        data = {"token": grant.token, "principal_uuid": grant.principal.principal_uuid,
                                "scopes": grant.principal.scopes
                                    + ((CONTROL_SCOPE,) if version in (2, 3, 4) and self._coordinator is not None else ())
                                    + ((CAMERA_SCOPE,) if version in (3, 4) and self._camera_authority is not None else ())
                                    + ((POLICY_SCOPE,) if version == 4 else ())}
                        grant = None
                        authenticated = True
                    else:
                        self._access.authorize_read(request["token"], channel=channel)
                        if operation == "logout":
                            self._access.close_channel(channel)
                            await self._send(writer, {"v": version, "id": correlation, "ok": True, "data": {}})
                            break
                        if operation == 'policy_page':
                            data = self._policies.local_policy_page(request['collection'],
                                after=request['after'], revision=request['revision'])
                        elif operation == 'camera_ticket':
                            permit = self._camera_authority.issue(request['token'], channel=channel,
                                                                 viewer_uid=_peer_uid(writer))
                            data = {'ticket': permit.token, 'scope': CAMERA_SCOPE,
                                    'site_key': permit.site_key, 'device_key': permit.device_key,
                                    'valid_for_ms': permit.valid_for_ms}
                        elif operation in ('set_state', 'command_status'):
                            if self._coordinator is None:
                                raise CommandHandoffBlocked('local control unavailable')
                            if operation == 'set_state':
                                try:
                                    await self._command(reader, request, channel)
                                except (CommandHandoffBlocked, TransientAdapterError):
                                    # A transport failure after durable admission
                                    # is still an unresolved command, not failure.
                                    if self._coordinator.local_command_document(request['command_uuid'], token=request['token'], channel=channel) is None:
                                        raise CommandHandoffBlocked('local command not admitted') from None
                            document = self._coordinator.local_command_document(request['command_uuid'], token=request['token'], channel=channel)
                            if document is not None:
                                last_command = document['command_uuid']
                            data = {'command': document}
                        else:
                            data = snapshot_document(self._source.snapshot())
                            if version in (2, 3, 4):
                                data['control'] = None if self._coordinator is None else {
                                    'authority': self._coordinator.local_authority_document(),
                                    'command': (self._coordinator.local_command_document(last_command, token=request['token'], channel=channel)
                                                if last_command is not None else None)}
                    await self._send(writer, {"v": version, "id": correlation, "ok": True, "data": data})
                    data = None
                except PolicyRevisionChanged:
                    await self._send(writer, {'v': version, 'id': correlation, 'ok': False,
                                              'error': {'code': 'changed'}})
                except CommandHandoffBlocked:
                    await self._send(writer, {'v': version or 1, 'id': correlation, 'ok': False, 'error': {'code': 'blocked'}})
                except RecoveryThrottled as error:
                    await self._send(writer, {"v": version or 1, "id": correlation, "ok": False,
                                             "error": {"code": "throttled", "retry_after_ms": error.retry_after_ms}})
                except (RecoveryDenied, RecoveryBusy) as error:
                    code = "busy" if isinstance(error, RecoveryBusy) else "denied"
                    await self._send(writer, {"v": version or 1, "id": correlation, "ok": False, "error": {"code": code}})
                    if code == "denied" and operation != "login":
                        break
        except asyncio.CancelledError:
            raise
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        except Exception as error:
            if isinstance(error, (InvalidLocalRequest, asyncio.LimitOverrunError)):
                code = "invalid_request"
            elif isinstance(error, asyncio.TimeoutError):
                code = "timeout"
            else:
                code = "unavailable"
            try:
                await self._send(writer, {"v": version or 1, "id": correlation, "ok": False, "error": {"code": code}})
            except Exception:
                pass
        finally:
            self._access.close_channel(channel)
            if self._camera_authority is not None:
                self._camera_authority.close_owner_channel(channel)
            writer.close()
            try:
                await asyncio.wait_for(writer.wait_closed(), self._io_timeout)
            except (OSError, asyncio.TimeoutError):
                pass
