"""Exclusive serial transport boundary; implementations own cleanup."""

from __future__ import annotations

from typing import AsyncIterator, Callable, Protocol


class FrameSender(Protocol):
    async def send(self, frame: bytes) -> None: ...


class GuardedFrameSender(FrameSender, Protocol):
    async def send_guarded(self, frame: bytes, *, before_write: Callable[[], bool]) -> bool:
        """Run a synchronous admission after waiting, immediately before I/O.

        Only literal True permits the write. False means no bytes were offered
        to the transport. An exception must propagate without writing. A
        transport below this boundary must not add another admission queue.
        """
        ...


class SerialTransport(FrameSender, Protocol):
    async def connect(self) -> None: ...

    async def handshake(self) -> None: ...

    async def wait_until_disconnected(self) -> None: ...

    async def send(self, frame: bytes) -> None: ...

    def events(self) -> AsyncIterator[bytes]: ...

    async def close(self) -> None: ...
