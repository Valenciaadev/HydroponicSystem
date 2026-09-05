"""Central message-bus boundary with no concrete MQTT dependency."""

from __future__ import annotations

from typing import AsyncIterator, Protocol


class MessageBus(Protocol):
    async def connect(self) -> None: ...

    async def wait_until_disconnected(self) -> None: ...

    async def publish(self, topic: str, payload: bytes, *, idempotency_key: str) -> None: ...

    def messages(self) -> AsyncIterator[tuple[str, bytes]]: ...

    async def close(self) -> None: ...
