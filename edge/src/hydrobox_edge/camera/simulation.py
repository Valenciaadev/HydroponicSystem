"""Side-effect-free camera adapters for tests and contract simulation."""

from __future__ import annotations

from collections import deque

from .domain import CameraDemand, EncodedFrame, TransientCameraError


class FakeControlPlane:
    def __init__(self, demands: list[CameraDemand] | None = None) -> None:
        self.demands = deque(demands or [CameraDemand(active_sessions=0)])
        self.last = CameraDemand(active_sessions=0)

    async def current_demand(self) -> CameraDemand:
        if self.demands:
            self.last = self.demands.popleft()
        return self.last


class FakeCaptureDevice:
    def __init__(self, frames: list[EncodedFrame] | None = None) -> None:
        self.frames = deque(frames or [])
        self.open_calls = 0
        self.close_calls = 0
        self.is_open = False
        self.fail_open = False

    async def open(self) -> None:
        self.open_calls += 1
        if self.fail_open:
            raise TransientCameraError("capture unavailable")
        self.is_open = True

    async def read(self) -> EncodedFrame:
        if not self.is_open or not self.frames:
            raise TransientCameraError("capture frame unavailable")
        return self.frames.popleft()

    async def close(self) -> None:
        self.close_calls += 1
        self.is_open = False


class FakeMediaPublisher:
    def __init__(self) -> None:
        self.open_calls = 0
        self.close_calls = 0
        self.published: list[EncodedFrame] = []
        self.is_open = False
        self.fail_publish = False

    async def open(self, demand: CameraDemand) -> None:
        if not demand.access_token:
            raise TransientCameraError("publish grant unavailable")
        self.open_calls += 1
        self.is_open = True

    async def publish(self, frame: EncodedFrame) -> None:
        if not self.is_open or self.fail_publish:
            raise TransientCameraError("publisher unavailable")
        self.published.append(frame)

    async def close(self) -> None:
        self.close_calls += 1
        self.is_open = False
