"""Programmable at-least-once message bus fake with no sockets."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncIterator, Iterable

from ...domain.errors import TransientAdapterError
from ...ports.message_bus import MessageBusMessage


_CLOSED = object()


class FakeMessageBus:
    def __init__(self, *, connect_failures: Iterable[Exception] = ()):
        self._connect_failures = deque(connect_failures)
        self._incoming: asyncio.Queue[MessageBusMessage | object] = asyncio.Queue()
        self._disconnected = asyncio.Event()
        self.connected = False
        self.connect_attempts = 0
        self.close_calls = 0
        self.published: list[tuple[str, bytes, str]] = []
        self.acknowledged: list[int | str] = []
        self.fail_next_publish: Exception | None = None
        self._delivery_id = 0

    async def connect(self) -> None:
        self.connect_attempts += 1
        if self._connect_failures:
            raise self._connect_failures.popleft()
        self._incoming = asyncio.Queue()
        self.connected = True
        self._disconnected.clear()

    async def wait_until_disconnected(self) -> None:
        await self._disconnected.wait()

    async def publish(self, topic: str, payload: bytes, *, idempotency_key: str) -> None:
        if not self.connected:
            raise TransientAdapterError("message bus is disconnected")
        if self.fail_next_publish is not None:
            failure = self.fail_next_publish
            self.fail_next_publish = None
            raise failure
        self.published.append((topic, bytes(payload), idempotency_key))

    async def inject(
        self,
        topic: str,
        payload: bytes,
        *,
        duplicates: int = 1,
        qos: int = 1,
        retained: bool = False,
    ) -> None:
        if not self.connected:
            raise TransientAdapterError("cannot inject into disconnected bus")
        for _ in range(duplicates):
            self._delivery_id += 1
            await self._incoming.put(
                MessageBusMessage(
                    topic, bytes(payload), self._delivery_id, qos, retained
                )
            )

    async def acknowledge(self, message: MessageBusMessage) -> None:
        if not self.connected:
            raise TransientAdapterError("cannot acknowledge on disconnected bus")
        self.acknowledged.append(message.delivery_id)

    async def disconnect(self) -> None:
        if self.connected:
            self.connected = False
            self._disconnected.set()
            await self._incoming.put(_CLOSED)

    async def close(self) -> None:
        self.close_calls += 1
        await self.disconnect()

    async def messages(self) -> AsyncIterator[MessageBusMessage]:
        while True:
            item = await self._incoming.get()
            if item is _CLOSED:
                return
            yield item
