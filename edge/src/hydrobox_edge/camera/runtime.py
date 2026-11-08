"""Cancelable camera lifecycle with bounded latest-frame backpressure."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import time

from .domain import (
    CameraDemand,
    CameraError,
    CameraLifecycleState,
    EncodedFrame,
    TransientCameraError,
)
from .ports import CameraClock, CameraControlPlane, CaptureDevice, LocalPreview, MediaPublisher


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
    local_sessions: int = 0
    frames_previewed: int = 0
    remote_state: CameraLifecycleState = CameraLifecycleState.UNAVAILABLE
    remote_error_code: str | None = None
    local_error_code: str | None = None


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
        local_preview: LocalPreview | None = None,
        monotonic=None,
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
        self._capture_owned = False
        self._state = CameraLifecycleState.UNAVAILABLE
        self._active_sessions = 0
        self._frames_published = 0
        self._last_error_code: str | None = None
        self._preview = local_preview
        self._local_sessions = self._frames_previewed = 0
        self._local_error_code = self._remote_error_code = None
        self._remote_state = CameraLifecycleState.UNAVAILABLE
        self._demand_task: asyncio.Task | None = None
        self._publish_task: asyncio.Task | None = None
        self._publisher_grant: CameraDemand | None = None
        self._publisher_open = False
        self._closing = False
        self._owner_lock = asyncio.Lock()
        self._monotonic = monotonic or time.monotonic
        self._next_poll = None
        self._run_stop = None
        self._closed = asyncio.Event()
        self._has_run = False

    @property
    def snapshot(self) -> CameraRuntimeSnapshot:
        return CameraRuntimeSnapshot(
            state=self._state,
            active_sessions=self._active_sessions,
            frames_published=self._frames_published,
            frames_dropped=self._buffer.dropped_frames,
            last_error_code=self._last_error_code,
            local_sessions=self._local_sessions,
            frames_previewed=self._frames_previewed,
            remote_state=self._remote_state,
            remote_error_code=self._remote_error_code,
            local_error_code=self._local_error_code,
        )

    async def run(self, stop: asyncio.Event) -> None:
        if self._has_run or self._closing:
            raise RuntimeError('camera runtime cannot be started twice')
        self._has_run = True
        self._run_stop = stop
        try:
            while not self._stopping():
                try:
                    now = self._monotonic()
                    poll_remote = self._next_poll is None or now >= self._next_poll
                    if poll_remote:
                        self._next_poll = now + self._poll_seconds
                    await self.step(poll_remote=poll_remote)
                    if not self._opened and not self._stopping():
                        delay = (min(self._poll_seconds, .1) if self._preview is not None
                                 else self._poll_seconds)
                        await self._wait_or_stop(stop, delay)
                except asyncio.CancelledError:
                    raise
                except TransientCameraError:
                    self._state = CameraLifecycleState.DEGRADED
                    self._last_error_code = "MEDIA_TRANSIENT_ERROR"
                    await self._close_pipeline()
                    if not self._stopping():
                        await self._wait_or_stop(stop, self._retry_seconds)
        finally:
            self._closing = True
            self._state = CameraLifecycleState.STOPPING
            await self._close_pipeline()
            self._state = CameraLifecycleState.DISABLED

    def _stopping(self):
        return self._closing or (self._run_stop is not None and self._run_stop.is_set())

    async def _wait_or_stop(self, stop, delay):
        tasks = [asyncio.create_task(self._clock.sleep(delay)),
                 asyncio.create_task(stop.wait()), asyncio.create_task(self._closed.wait())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    def _local_count(self) -> int:
        count = 0 if self._preview is None else self._preview.active_sessions
        if type(count) is not int or not 0 <= count <= 4:
            raise ValueError("invalid local preview session count")
        return count

    def _remote_active(self, demand: CameraDemand | None) -> bool:
        return not self._stopping() and demand is not None and demand.is_active_at(self._clock.now_utc())

    async def _poll_demand(self, *, allow_start=True) -> None:
        # One in-flight request, never an HTTP wait on the capture path.
        if self._demand_task is None:
            if not allow_start:
                return
            self._demand_task = asyncio.create_task(self._control_plane.current_demand(),
                                                    name="camera-remote-demand")
        await asyncio.sleep(0)
        if not self._demand_task.done():
            return
        task, self._demand_task = self._demand_task, None
        try:
            demand = task.result()
            if not isinstance(demand, CameraDemand):
                raise ValueError("invalid camera demand")
            self._grant = demand
            if not self._remote_active(demand):
                self._remote_error_code = None
                self._remote_state = CameraLifecycleState.UNAVAILABLE
            elif self._remote_error_code == "REMOTE_DEMAND_UNAVAILABLE":
                self._remote_error_code = None
        except CameraError:
            # No cached permission after a known failure, including auth denial.
            self._grant = None
            self._remote_state = CameraLifecycleState.DEGRADED
            self._remote_error_code = "REMOTE_DEMAND_UNAVAILABLE"

    def _schedule_publisher(self) -> None:
        if self._publish_task is not None:
            if not self._publish_task.done():
                return
            task, self._publish_task = self._publish_task, None
            task.result()  # Unexpected adapter defects remain visible to the owner.
        if self._remote_active(self._grant) or self._publisher_open:
            self._publish_task = asyncio.create_task(self._publish_latest(), name="camera-remote-publish")

    async def _close_publisher(self) -> None:
        try:
            await self._publisher.close()
        finally:
            self._publisher_open = False
            self._publisher_grant = None

    async def _publish_latest(self) -> None:
        try:
            while True:
                demand = self._grant
                if not self._remote_active(demand):
                    await self._close_publisher()
                    if self._remote_error_code is None:
                        self._remote_state = CameraLifecycleState.UNAVAILABLE
                    return
                if not self._publisher_open or not demand.same_grant(self._publisher_grant):
                    await self._close_publisher()
                    self._remote_state = CameraLifecycleState.STARTING
                    await self._publisher.open(demand)
                    self._publisher_open = True
                    self._publisher_grant = demand
                # Opening may have waited past expiry or a grant rotation.
                if not self._remote_active(demand) or not demand.same_grant(self._grant):
                    continue
                latest = self._buffer.take()
                if latest is None:
                    return
                await self._publisher.publish(latest)
                self._frames_published += 1
                self._remote_error_code = None
                self._remote_state = CameraLifecycleState.READY
        except CameraError:
            self._buffer.clear()
            self._remote_state = CameraLifecycleState.DEGRADED
            self._remote_error_code = "REMOTE_MEDIA_UNAVAILABLE"
            try:
                await self._close_publisher()
            except CameraError:
                pass

    async def _close_capture(self) -> None:
        self._opened = False
        if self._capture_owned:
            # Failed native cleanup retains ownership for another explicit
            # close; "not ready" is not evidence that the device was released.
            await self._capture.close()
            self._capture_owned = False

    async def _go_idle(self):
        await self._close_capture()
        self._buffer.clear()
        if self._preview is not None:
            self._preview.clear()
        self._active_sessions = self._local_sessions = 0
        self._schedule_publisher()
        await asyncio.sleep(0)
        self._state = CameraLifecycleState.UNAVAILABLE
        return self.snapshot

    async def step(self, *, poll_remote=True) -> CameraRuntimeSnapshot:
        async with self._owner_lock:
            return await self._step(poll_remote=poll_remote)

    async def _step(self, *, poll_remote=True) -> CameraRuntimeSnapshot:
        if self._closing:
            raise RuntimeError("camera runtime is closed")
        self._local_sessions = self._local_count()
        await self._poll_demand(allow_start=poll_remote)
        if self._stopping():
            return self.snapshot
        remote = self._grant if self._remote_active(self._grant) else None
        self._active_sessions = remote.active_sessions if remote is not None else 0
        if remote is None:
            self._buffer.clear()
        if self._local_sessions == 0 and self._preview is not None:
            self._preview.clear()
        if self._local_sessions == 0 and remote is None:
            return await self._go_idle()
        if not self._opened:
            self._state = CameraLifecycleState.STARTING
            if self._capture_owned:
                await self._close_capture()
            self._capture_owned = True
            try:
                await self._capture.open()
                self._opened = True
            except BaseException:
                # Even a partially opened capture belongs to this owner.
                await self._close_capture()
                raise
        if self._stopping():
            return self.snapshot
        # Native open may outlive a grant or local logout. Do not start another
        # native read after demand is known to be absent.
        self._local_sessions = self._local_count()
        if not self._local_sessions and not self._remote_active(self._grant):
            return await self._go_idle()
        frame = await self._capture.read()
        if self._stopping():
            return self.snapshot
        # A session may have been revoked while capture.read() was suspended.
        self._local_sessions = self._local_count()
        if self._local_sessions:
            try:
                self._preview.offer(frame)
                self._frames_previewed += 1
                self._local_error_code = None
            except CameraError:
                self._preview.clear()
                self._local_error_code = "LOCAL_PREVIEW_UNAVAILABLE"
        elif self._preview is not None:
            self._preview.clear()
        if not self._local_sessions and not self._remote_active(self._grant):
            return await self._go_idle()
        if self._remote_active(self._grant):
            self._buffer.offer(frame)
        self._schedule_publisher()
        await asyncio.sleep(0)
        self._last_error_code = None
        self._state = (CameraLifecycleState.DEGRADED
                       if not self._local_sessions and self._remote_error_code
                       else CameraLifecycleState.READY)
        return self.snapshot

    async def close(self) -> None:
        self._closing = True
        self._closed.set()
        self._state = CameraLifecycleState.STOPPING
        await self._close_pipeline()
        self._state = CameraLifecycleState.DISABLED

    async def _close_pipeline(self) -> None:
        async with self._owner_lock:
            await self._close_owned_resources()

    async def _close_owned_resources(self) -> None:
        tasks = [task for task in (self._demand_task, self._publish_task) if task is not None]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._demand_task = self._publish_task = None
        self._buffer.clear()
        self._grant = None
        errors: list[BaseException] = []
        for close in (self._close_publisher, self._close_capture):
            try:
                await close()
            except BaseException as error:
                errors.append(error)
        if self._preview is not None:
            self._preview.clear()
        self._active_sessions = self._local_sessions = 0
        self._remote_state = CameraLifecycleState.UNAVAILABLE
        if errors:
            raise TransientCameraError("camera cleanup failed") from errors[0]
