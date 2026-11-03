"""Programmable serial fake; never opens an operating-system device."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncIterator, Callable, Iterable

from ...domain.errors import TransientAdapterError


_CLOSED = object()


class FakeSerialTransport:
    def __init__(
        self,
        *,
        connect_failures: Iterable[Exception] = (),
        handshake_failures: Iterable[Exception] = (),
    ):
        self._connect_failures = deque(connect_failures)
        self._handshake_failures = deque(handshake_failures)
        self._incoming: asyncio.Queue[bytes | object] = asyncio.Queue()
        self._disconnected = asyncio.Event()
        self.connected = False
        self.handshake_complete = False
        self.connect_attempts = 0
        self.close_calls = 0
        self.sent: list[bytes] = []
        self.fail_next_send: Exception | None = None

    async def connect(self) -> None:
        self.connect_attempts += 1
        if self._connect_failures:
            raise self._connect_failures.popleft()
        self._incoming = asyncio.Queue()
        self.connected = True
        self.handshake_complete = False
        self._disconnected.clear()

    async def handshake(self) -> None:
        if not self.connected:
            raise TransientAdapterError("serial is disconnected")
        if self._handshake_failures:
            raise self._handshake_failures.popleft()
        self.handshake_complete = True

    async def wait_until_disconnected(self) -> None:
        await self._disconnected.wait()

    async def send(self, frame: bytes) -> None:
        if not self.connected or not self.handshake_complete:
            raise TransientAdapterError("serial session is not ready")
        if self.fail_next_send is not None:
            failure = self.fail_next_send
            self.fail_next_send = None
            raise failure
        self.sent.append(bytes(frame))

    async def inject(self, frame: bytes) -> None:
        if not self.connected:
            raise TransientAdapterError("cannot inject into disconnected serial")
        await self._incoming.put(bytes(frame))

    async def send_guarded(self, frame: bytes, *, before_write: Callable[[], bool]) -> bool:
        """Immediate fake boundary only; queued runtime I/O uses PhysicalLink."""
        decision = before_write()
        if type(decision) is not bool:
            raise TypeError("physical admission must return a boolean")
        if decision:
            # Base fake send has no suspension point or I/O queue.
            await self.send(frame)
        return decision

    async def disconnect(self) -> None:
        if self.connected:
            self.connected = False
            self.handshake_complete = False
            self._disconnected.set()
            await self._incoming.put(_CLOSED)

    async def close(self) -> None:
        self.close_calls += 1
        await self.disconnect()

    async def events(self) -> AsyncIterator[bytes]:
        while True:
            item = await self._incoming.get()
            if item is _CLOSED:
                return
            yield item
