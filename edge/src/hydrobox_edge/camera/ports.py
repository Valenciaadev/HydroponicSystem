"""Ports for the isolated camera process."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from .domain import CameraDemand, EncodedFrame


class CameraClock(Protocol):
    def now_utc(self) -> datetime: ...

    async def sleep(self, seconds: float) -> None: ...


class CameraControlPlane(Protocol):
    async def current_demand(self) -> CameraDemand: ...


class CaptureDevice(Protocol):
    async def open(self) -> None: ...

    async def read(self) -> EncodedFrame: ...

    async def close(self) -> None: ...


class MediaPublisher(Protocol):
    async def open(self, demand: CameraDemand) -> None: ...

    async def publish(self, frame: EncodedFrame) -> None: ...

    async def close(self) -> None: ...


class LocalPreview(Protocol):
    """Trusted authenticated consumer, not an auth endpoint or capture owner.

    All methods are bounded in-memory operations, never transport or decoding.
    An adapter must retain at most the latest frame and clear it on revocation.
    """

    @property
    def active_sessions(self) -> int: ...

    def offer(self, frame: EncodedFrame) -> None: ...

    def clear(self) -> None: ...
