"""Linux serial bytes under the existing single-reader PhysicalLink.

Constructing this adapter never opens a port. Runtime composition deliberately
does not select it yet; real-device validation is separate from PTY tests.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
import os
from pathlib import Path, PurePosixPath
import stat
import sys
from typing import Any

from ...domain.errors import ConfigurationError, PermanentAdapterError, ProtocolViolation, TransientAdapterError
from .protocol_v1 import MAX_FRAME_BYTES


class PySerialTransport:
    def __init__(self, port: str, *, baudrate: int, dtr: bool, rts: bool,
                 serial_factory: Callable[..., Any] | None = None):
        if (not isinstance(port, str) or not port.startswith('/dev/')
                or '..' in PurePosixPath(port).parts or '\x00' in port):
            raise ConfigurationError('serial explicit Linux device path required')
        if type(baudrate) is not int or not 1200 <= baudrate <= 2_000_000:
            raise ConfigurationError('serial baudrate is invalid')
        if type(dtr) is not bool or type(rts) is not bool:
            raise ConfigurationError('serial DTR/RTS must be explicit booleans')
        self._port, self._baudrate, self._dtr, self._rts = port, baudrate, dtr, rts
        self._factory = serial_factory
        self._backend = None
        self._fd: int | None = None
        self._connected = False
        self._transport_ready = False
        self._closing = True
        self._generation = 0
        self._lifecycle = asyncio.Lock()
        self._reader_token = None
        self._reader_waiter = None
        self._reader_fd = None
        self._reader_loop = None
        self._disconnected = asyncio.Event()
        self._disconnected.set()

    @property
    def connected(self) -> bool:
        return self._connected and not self._closing

    async def _call(self, operation):
        # Drain native lifecycle work even after repeated cancellation. Only
        # open/close use a thread; frame writes must never enter this queue.
        task = asyncio.create_task(asyncio.to_thread(operation))
        cancelled = False
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                cancelled = True
                self._closing = True
        result = task.result()
        if cancelled:
            raise asyncio.CancelledError
        return result

    def _open_blocking(self):
        if self._closing:
            raise TransientAdapterError('serial opening was closed')
        resolved = Path(self._port).resolve(strict=True)
        identity = resolved.stat()
        if not stat.S_ISCHR(identity.st_mode):
            raise PermanentAdapterError('serial character device required')
        factory = self._factory
        if factory is None:
            try:
                from serial import Serial
            except ImportError:
                raise ConfigurationError('serial dependency unavailable') from None
            factory = Serial
        backend = factory(port=None, baudrate=self._baudrate, bytesize=8,
                          parity='N', stopbits=1, timeout=0, write_timeout=0,
                          xonxoff=False, rtscts=False, dsrdtr=False, exclusive=True)
        self._backend = backend
        backend.dtr, backend.rts = self._dtr, self._rts
        backend.port = str(resolved)
        if self._closing:
            raise TransientAdapterError('serial opening was closed')
        backend.open()
        descriptor = backend.fileno()
        opened = os.fstat(descriptor)
        if (not stat.S_ISCHR(opened.st_mode) or opened.st_rdev != identity.st_rdev
                or os.get_blocking(descriptor)):
            raise PermanentAdapterError('serial device identity or nonblocking mode invalid')
        self._fd = descriptor

    async def connect(self) -> None:
        if sys.platform != 'linux':
            raise ConfigurationError('native serial transport requires Linux')
        async with self._lifecycle:
            if self.connected:
                return
            await self._close_locked()
            self._closing = False
            try:
                await self._call(self._open_blocking)
                if self._closing:
                    raise TransientAdapterError('serial opening was closed')
                self._generation += 1
                self._connected = True
                self._transport_ready = False
                self._disconnected.clear()
            except BaseException as error:
                await self._close_locked()
                if isinstance(error, PermissionError):
                    raise PermanentAdapterError('serial device permissions required') from None
                if isinstance(error, OSError):
                    raise TransientAdapterError('serial device open failed') from None
                raise

    async def handshake(self) -> None:
        if not self.connected:
            raise TransientAdapterError('serial device is not connected')
        # This only confirms transport setup. HELLO/CAPS/READY and session
        # authorization remain exclusively in PhysicalLink/PhysicalSession.
        self._transport_ready = True

    async def wait_until_disconnected(self) -> None:
        await self._disconnected.wait()

    async def send(self, frame: bytes) -> None:
        # There is deliberately NO await between the caller's synchronous
        # admission and this single nonblocking offer to the kernel.
        if not self.connected or not self._transport_ready or self._fd is None:
            raise TransientAdapterError('serial device is not ready')
        if not isinstance(frame, bytes) or not 1 <= len(frame) <= MAX_FRAME_BYTES:
            raise ProtocolViolation('serial write size or type invalid')
        try:
            written = os.write(self._fd, frame)
        except OSError:
            self._mark_disconnected()
            raise TransientAdapterError('serial write outcome uncertain') from None
        if written != len(frame):
            self._mark_disconnected()
            raise TransientAdapterError('serial partial write outcome uncertain')
        # Completion means bytes accepted by the kernel, never physical ACK.

    def _mark_disconnected(self):
        self._connected = False
        self._transport_ready = False
        self._disconnected.set()
        self._reader_token = None
        if self._reader_fd is not None:
            self._reader_loop.remove_reader(self._reader_fd)
            self._reader_fd = None
        if self._reader_waiter is not None and not self._reader_waiter.done():
            self._reader_waiter.set_result(None)

    async def events(self) -> AsyncIterator[bytes]:
        if self._reader_token is not None:
            raise ProtocolViolation('serial transport already has a reader')
        if not self.connected or not self._transport_ready or self._fd is None:
            raise TransientAdapterError('serial device is not ready')
        token = object()
        self._reader_token = token
        generation, descriptor = self._generation, self._fd
        loop = asyncio.get_running_loop()
        try:
            while self.connected and generation == self._generation:
                waiter = loop.create_future()
                self._reader_loop, self._reader_fd, self._reader_waiter = loop, descriptor, waiter
                def readable(target=waiter):
                    if not target.done():
                        target.set_result(None)
                try:
                    loop.add_reader(descriptor, readable)
                    await waiter
                finally:
                    if self._reader_waiter is waiter:
                        if self._reader_fd is not None:
                            loop.remove_reader(descriptor)
                            self._reader_fd = None
                        self._reader_waiter = None
                if not self.connected or generation != self._generation:
                    return
                try:
                    chunk = os.read(descriptor, MAX_FRAME_BYTES)
                except BlockingIOError:
                    continue
                except OSError:
                    self._mark_disconnected()
                    raise TransientAdapterError('serial receive failed') from None
                if not chunk:
                    self._mark_disconnected()
                    return
                yield chunk
        finally:
            if self._reader_token is token:
                self._reader_token = None

    async def _close_locked(self):
        self._mark_disconnected()
        if self._backend is not None:
            try:
                await self._call(self._backend.close)
            except asyncio.CancelledError:
                self._backend, self._fd = None, None
                raise
            self._backend, self._fd = None, None

    async def close(self) -> None:
        self._closing = True
        self._mark_disconnected()
        async with self._lifecycle:
            await self._close_locked()
