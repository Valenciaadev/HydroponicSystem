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
