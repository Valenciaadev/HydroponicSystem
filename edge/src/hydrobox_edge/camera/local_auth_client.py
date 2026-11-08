"""Async camera-service client for Core's PRIVATE local authorization endpoint.

No password, retry, media, capture, SQLite or GUI. A caller must gate every local
frame on authorized(lease); a late response cannot move expiry past request start
+1s. Native capture and remote viewers never wait on these operations.
"""
import asyncio
from dataclasses import dataclass, field
import math
import os
from pathlib import Path
import secrets
import socket
import stat
import struct
import sys
import time

from ..domain.local_camera_protocol import (
    MAX_BYTES, InvalidCameraDocument, decode_auth_response, encode_auth_request,
)


RPC_SECONDS = .25


class LocalCameraAuthError(Exception):
    def __init__(self, code='unavailable'):
        self.code = code if code in {'unavailable', 'untrusted', 'unsupported', 'invalid_response',
                                    'invalid_request', 'denied', 'busy', 'timeout', 'cancelled'} else 'unavailable'
        super().__init__('local camera authorization: ' + self.code)


@dataclass(frozen=True)
class LocalCameraLease:
    token: str = field(repr=False)
    channel: object = field(repr=False)
    deadline: float


class UnixLocalCameraAuthClient:
    def __init__(self, *, path: Path, server_uid: int, site_key: str, device_key: str, monotonic=None):
        if (not isinstance(path, Path) or not path.is_absolute() or '..' in path.parts
                or '\0' in str(path) or len(os.fsencode(path)) >= 108
                or type(server_uid) is not int or not 0 <= server_uid < 2**32):
            raise ValueError('invalid local camera authorization endpoint')
        # Apply the same closed key validation without issuing a capability.
        encode_auth_request({'v': 1, 'id': 'scope-check', 'op': 'consume', 'ticket': 'lcam-ticket-1.'+'0'*64,
                             'viewer_uid': 0, 'site_key': site_key, 'device_key': device_key})
        self._path, self._uid = path, server_uid
        self._site, self._device = site_key, device_key
        self._monotonic = monotonic or time.monotonic
        self._reader = self._writer = self._channel = None
        self._leases = {}
        self._last = None
        self._busy = self._closed = False
        self._operation_task = None

    def _now(self):
        now = self._monotonic()
        if (type(now) not in (float, int) or not math.isfinite(now) or now < 0
                or (self._last is not None and now < self._last)):
            self._leases.clear()
            raise LocalCameraAuthError('denied')
        self._last = now
        for token, lease in tuple(self._leases.items()):
            if now >= lease.deadline:
                del self._leases[token]
        return now

    def authorized(self, lease):
        try:
            now = self._now()
        except LocalCameraAuthError:
            return False
        return (not self._closed and type(lease) is LocalCameraLease and self._channel is not None
                and lease.channel is self._channel and self._leases.get(lease.token) is lease
                and now < lease.deadline)

    @staticmethod
    def _endpoint(path, uid):
        parent = path.parent.lstat()
        if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != uid or parent.st_mode & 0o027:
            raise LocalCameraAuthError('untrusted')
        for ancestor in path.parent.parents:
            data = ancestor.lstat()
            sticky = data.st_uid == 0 and data.st_mode & stat.S_ISVTX
            if (not stat.S_ISDIR(data.st_mode) or data.st_uid not in (0, uid)
                    or (data.st_mode & 0o022 and not sticky)):
                raise LocalCameraAuthError('untrusted')
        data = path.lstat()
        if (not stat.S_ISSOCK(data.st_mode) or data.st_uid != uid or data.st_gid != parent.st_gid
                or stat.S_IMODE(data.st_mode) != 0o660):
            raise LocalCameraAuthError('untrusted')
        return data.st_dev, data.st_ino

    async def _connect(self):
        if self._writer is not None:
            return
        if sys.platform != 'linux' or not hasattr(socket, 'SO_PEERCRED'):
            raise LocalCameraAuthError('unsupported')
        try:
            before = self._endpoint(self._path, self._uid)
            self._reader, self._writer = await asyncio.open_unix_connection(self._path, limit=MAX_BYTES)
            if self._closed:
                raise LocalCameraAuthError('cancelled')
            peer = self._writer.get_extra_info('socket')
            if peer is None:
                raise LocalCameraAuthError('untrusted')
            pid, uid, gid = struct.unpack('3i', peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if (pid <= 0 or uid != self._uid or gid < 0
                    or before != self._endpoint(self._path, self._uid)):
                raise LocalCameraAuthError('untrusted')
            self._channel = object()
        except (OSError, ValueError, struct.error):
            raise LocalCameraAuthError('untrusted') from None

    async def _disconnect(self):
        writer, self._writer = self._writer, None
        self._reader = self._channel = None
        self._leases.clear()
        if writer is not None:
            writer.close()
            try:
                await asyncio.wait_for(writer.wait_closed(), RPC_SECONDS)
            except (OSError, asyncio.TimeoutError):
                pass

    async def _exchange(self, operation, fields):
        started = self._now()
        correlation = secrets.token_hex(16)
        try:
            wire = encode_auth_request({'v': 1, 'id': correlation, 'op': operation, **fields})
        except InvalidCameraDocument:
            raise LocalCameraAuthError('invalid_request') from None
        async def send():
            await self._connect()
            if self._closed:
                raise LocalCameraAuthError('cancelled')
            self._writer.write(wire)
            await self._writer.drain()
            raw = await self._reader.readuntil(b'\n')
            return decode_auth_response(raw, correlation=correlation, operation=operation,
                                        site_key=self._site, device_key=self._device)
        try:
            response = await asyncio.wait_for(send(), RPC_SECONDS)
            now = self._now()
            if now - started >= RPC_SECONDS:
                raise LocalCameraAuthError('timeout')
        except BaseException as error:
            await self._disconnect()
            if isinstance(error, asyncio.CancelledError):
                raise
            if isinstance(error, LocalCameraAuthError):
                raise
            if isinstance(error, asyncio.TimeoutError):
                raise LocalCameraAuthError('timeout') from None
            if isinstance(error, (InvalidCameraDocument, asyncio.LimitOverrunError)):
                raise LocalCameraAuthError('invalid_response') from None
            if isinstance(error, (OSError, asyncio.IncompleteReadError, ConnectionError)):
                raise LocalCameraAuthError('unavailable') from None
            raise
        if not response['ok']:
            raise LocalCameraAuthError(response['error']['code'])
        data = response['data']
        if self._closed or self._channel is None:
            raise LocalCameraAuthError('cancelled')
        if operation == 'release':
            return None
        deadline = started + data['valid_for_ms']/1000
        if self._now() >= deadline:
            raise LocalCameraAuthError('denied')
        return LocalCameraLease(data['lease'], self._channel, deadline)

    def _begin(self):
        if self._closed:
            raise LocalCameraAuthError('cancelled')
        if self._busy:
            raise LocalCameraAuthError('busy')
        self._busy = True
        self._operation_task = asyncio.current_task()

    async def consume(self, ticket, *, viewer_uid):
        self._begin()
        try:
            self._now()
            if len(self._leases) >= 4:
                raise LocalCameraAuthError('busy')
            lease = await self._exchange('consume', {'ticket': ticket, 'viewer_uid': viewer_uid,
                                        'site_key': self._site, 'device_key': self._device})
            if lease.token in self._leases:
                await self._disconnect()
                raise LocalCameraAuthError('invalid_response')
            self._leases[lease.token] = lease
            return lease
        finally:
            self._busy = False
            self._operation_task = None

    async def renew(self, lease):
        self._begin()
        try:
            if not self.authorized(lease):
                raise LocalCameraAuthError('denied')
            try:
                updated = await self._exchange('renew', {'lease': lease.token})
                if updated.token != lease.token or updated.channel is not lease.channel:
                    await self._disconnect()
                    raise LocalCameraAuthError('invalid_response')
                self._leases[lease.token] = updated
                return updated
            except BaseException:
                self._leases.pop(lease.token, None)
                raise
        finally:
            self._busy = False
            self._operation_task = None

    async def release(self, lease):
        self._begin()
        try:
            if not self.authorized(lease):
                return
            del self._leases[lease.token]  # fail closed before any potentially slow I/O
            await self._exchange('release', {'lease': lease.token})
        finally:
            self._busy = False
            self._operation_task = None

    async def close(self):
        self._closed = True
        self._leases.clear()
        self._channel = None
        if self._writer is not None:
            self._writer.close()
        operation = self._operation_task
        cancelled = False
        if operation is not None and operation is not asyncio.current_task():
            operation.cancel()
            while not operation.done():
                try:
                    await asyncio.shield(operation)
                except asyncio.CancelledError:
                    if not operation.cancelled():
                        cancelled = True
                except Exception:
                    break
            if not operation.cancelled():
                operation.exception()
        await self._disconnect()
        if cancelled:
            raise asyncio.CancelledError()
