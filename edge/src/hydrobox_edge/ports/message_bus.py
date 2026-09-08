"""Central message-bus boundary with no concrete MQTT dependency."""

from __future__ import annotations

from dataclasses import dataclass
from typing import AsyncIterator, Protocol


@dataclass(frozen=True)
class MessageBusMessage:
    topic: str
    payload: bytes
    delivery_id: int | str
    qos: int
    retained: bool


class MessageBus(Protocol):
    async def connect(self) -> None: ...

    async def wait_until_disconnected(self) -> None: ...

    async def publish(self, topic: str, payload: bytes, *, idempotency_key: str) -> None: ...

    def messages(self) -> AsyncIterator[MessageBusMessage]: ...

    async def acknowledge(self, message: MessageBusMessage) -> None: ...

    async def close(self) -> None: ...
