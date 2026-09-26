"""Cancelable camera lifecycle with bounded latest-frame backpressure."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from .domain import (
    CameraDemand,
    CameraLifecycleState,
    EncodedFrame,
    TransientCameraError,
)
from .ports import CameraClock, CameraControlPlane, CaptureDevice, MediaPublisher


class LatestFrameBuffer:
    """Keep only the newest frame so a slow publisher cannot grow memory."""

    def __init__(self) -> None:
        self._frame: EncodedFrame | None = None
        self.dropped_frames = 0

    def offer(self, frame: EncodedFrame) -> None:
        if self._frame is not None:
            self.dropped_frames += 1
        self._frame = frame

    def take(self) -> EncodedFrame | None:
        frame = self._frame
        self._frame = None
        return frame

    def clear(self) -> None:
        self._frame = None


@dataclass(frozen=True)
class CameraRuntimeSnapshot:
    state: CameraLifecycleState
    active_sessions: int
    frames_published: int
    frames_dropped: int
    last_error_code: str | None


class CameraRuntime:
    def __init__(
        self,
        *,
        control_plane: CameraControlPlane,
        capture: CaptureDevice,
        publisher: MediaPublisher,
        clock: CameraClock,
        poll_seconds: float = 1.0,
        retry_seconds: float = 1.0,
    ) -> None:
        if poll_seconds <= 0 or retry_seconds <= 0:
            raise ValueError("camera delays must be positive")
        self._control_plane = control_plane
        self._capture = capture
        self._publisher = publisher
        self._clock = clock
        self._poll_seconds = poll_seconds
        self._retry_seconds = retry_seconds
        self._buffer = LatestFrameBuffer()
        self._grant: CameraDemand | None = None
        self._opened = False
        self._state = CameraLifecycleState.UNAVAILABLE
        self._active_sessions = 0
        self._frames_published = 0
        self._last_error_code: str | None = None

    @property
    def snapshot(self) -> CameraRuntimeSnapshot:
        return CameraRuntimeSnapshot(
            state=self._state,
            active_sessions=self._active_sessions,
            frames_published=self._frames_published,
            frames_dropped=self._buffer.dropped_frames,
            last_error_code=self._last_error_code,
        )

    async def run(self, stop: asyncio.Event) -> None:
        try:
            while not stop.is_set():
                try:
                    await self.step()
                    await self._clock.sleep(self._poll_seconds)
                except asyncio.CancelledError:
                    raise
                except TransientCameraError:
                    self._state = CameraLifecycleState.DEGRADED
                    self._last_error_code = "MEDIA_TRANSIENT_ERROR"
                    await self._close_pipeline()
                    await self._clock.sleep(self._retry_seconds)
        finally:
            self._state = CameraLifecycleState.STOPPING
            await self._close_pipeline()
            self._state = CameraLifecycleState.DISABLED

    async def step(self) -> CameraRuntimeSnapshot:
        demand = await self._control_plane.current_demand()
        now = self._clock.now_utc()
        if not demand.is_active_at(now):
            self._active_sessions = 0
            await self._close_pipeline()
            self._state = CameraLifecycleState.UNAVAILABLE
            return self.snapshot

        self._active_sessions = demand.active_sessions
        if not self._opened or not demand.same_grant(self._grant):
            await self._close_pipeline()
            self._state = CameraLifecycleState.STARTING
            try:
                await self._capture.open()
                await self._publisher.open(demand)
            except BaseException:
                await self._close_pipeline()
                raise
            self._opened = True
            self._grant = demand

        frame = await self._capture.read()
        self._buffer.offer(frame)
        latest = self._buffer.take()
        if latest is not None:
            await self._publisher.publish(latest)
            self._frames_published += 1
        self._last_error_code = None
        self._state = CameraLifecycleState.READY
        return self.snapshot

    async def close(self) -> None:
        self._state = CameraLifecycleState.STOPPING
        await self._close_pipeline()
        self._state = CameraLifecycleState.DISABLED

    async def _close_pipeline(self) -> None:
        self._buffer.clear()
        errors: list[BaseException] = []
        try:
            await self._publisher.close()
        except BaseException as error:
            errors.append(error)
        try:
            await self._capture.close()
        except BaseException as error:
            errors.append(error)
        self._opened = False
        self._grant = None
        if errors:
            raise TransientCameraError("camera cleanup failed") from errors[0]
