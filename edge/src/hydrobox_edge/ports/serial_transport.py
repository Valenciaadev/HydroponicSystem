"""Exclusive serial transport boundary; implementations own cleanup."""

from __future__ import annotations

from typing import AsyncIterator, Protocol


class SerialTransport(Protocol):
    async def connect(self) -> None: ...

    async def handshake(self) -> None: ...

    async def send(self, frame: bytes) -> None: ...

    def events(self) -> AsyncIterator[bytes]: ...

    async def close(self) -> None: ...
