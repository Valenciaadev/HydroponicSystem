import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from hydrobox_edge.adapters.simulation.clock import FakeClock
from hydrobox_edge.camera.domain import (
    CameraConfigurationError,
    CameraDemand,
    CameraLifecycleState,
    EncodedFrame,
)
from hydrobox_edge.camera.runtime import CameraRuntime, LatestFrameBuffer
from hydrobox_edge.camera.simulation import (
    FakeCaptureDevice,
    FakeControlPlane,
    FakeMediaPublisher,
)


NOW = datetime(2026, 9, 26, 12, 0, tzinfo=timezone.utc)


def active_demand(token: str = "ephemeral-token-1234") -> CameraDemand:
    return CameraDemand(
        active_sessions=1,
        publish_url="https://relay.example.invalid/whip/site-a",
        access_token=token,
        expires_at=NOW + timedelta(minutes=5),
    )


def frame(sequence: int) -> EncodedFrame:
    return EncodedFrame(sequence, NOW, f"frame-{sequence}".encode())


class CameraDomainTests(unittest.TestCase):
    def test_active_grant_requires_https_secret_and_aware_expiry(self) -> None:
        with self.assertRaises(CameraConfigurationError):
            CameraDemand(1, "http://relay/whip", "short", NOW)
        with self.assertRaises(CameraConfigurationError):
            CameraDemand(0, "https://relay/whip", "ephemeral-token-1234", NOW)
        self.assertTrue(active_demand().is_active_at(NOW))
        self.assertFalse(active_demand().is_active_at(NOW + timedelta(minutes=6)))

    def test_latest_buffer_drops_old_frame_without_growth(self) -> None:
        buffer = LatestFrameBuffer()
        buffer.offer(frame(1))
        buffer.offer(frame(2))
        self.assertEqual(buffer.dropped_frames, 1)
        self.assertEqual(buffer.take().sequence, 2)
        self.assertIsNone(buffer.take())


class CameraRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_viewer_leaving_does_not_stop_capture_for_remaining_viewers(self) -> None:
        demand = active_demand()
        capture = FakeCaptureDevice([frame(1), frame(2), frame(3)])
        publisher = FakeMediaPublisher()
        runtime = CameraRuntime(
            control_plane=FakeControlPlane([replace(demand, active_sessions=2), demand, demand]),
            capture=capture, publisher=publisher, clock=FakeClock(NOW),
        )
        await runtime.step()
        initial_closes = capture.close_calls, publisher.close_calls
        await runtime.step()
        remaining = await runtime.step()
        self.assertEqual(remaining.state, CameraLifecycleState.READY)
        self.assertEqual(remaining.active_sessions, 1)
        self.assertEqual(remaining.frames_published, 3)
        self.assertEqual((capture.open_calls, publisher.open_calls), (1, 1))
        self.assertEqual((capture.close_calls, publisher.close_calls), initial_closes)
        self.assertTrue(capture.is_open and publisher.is_open)
        await runtime.close()

    async def test_demand_opens_once_publishes_and_idle_closes(self) -> None:
        capture = FakeCaptureDevice([frame(1), frame(2)])
        publisher = FakeMediaPublisher()
        runtime = CameraRuntime(
            control_plane=FakeControlPlane([active_demand(), active_demand(), CameraDemand(0)]),
            capture=capture,
            publisher=publisher,
            clock=FakeClock(NOW),
        )

        first = await runtime.step()
        second = await runtime.step()
        idle = await runtime.step()

        self.assertEqual(first.state, CameraLifecycleState.READY)
        self.assertEqual(second.frames_published, 2)
        self.assertEqual(capture.open_calls, 1)
        self.assertEqual(publisher.open_calls, 1)
        self.assertEqual([item.sequence for item in publisher.published], [1, 2])
        self.assertEqual(idle.state, CameraLifecycleState.UNAVAILABLE)
        self.assertFalse(capture.is_open)
        self.assertFalse(publisher.is_open)

    async def test_rotated_grant_restarts_publisher_without_reopening_capture(self) -> None:
        capture = FakeCaptureDevice([frame(1), frame(2)])
        publisher = FakeMediaPublisher()
        runtime = CameraRuntime(
            control_plane=FakeControlPlane([
                active_demand("first-ephemeral-token"),
                active_demand("second-ephemeral-token"),
            ]),
            capture=capture,
            publisher=publisher,
            clock=FakeClock(NOW),
        )
        await runtime.step()
        await runtime.step()
        self.assertEqual(capture.open_calls, 1)
        self.assertEqual(publisher.open_calls, 2)
        self.assertEqual(capture.close_calls, 0)
        await runtime.close()

    async def test_expired_grant_never_opens_camera(self) -> None:
        expired = CameraDemand(
            1,
            "https://relay.example.invalid/whip/site-a",
            "expired-token-1234",
            NOW - timedelta(seconds=1),
        )
        capture = FakeCaptureDevice([frame(1)])
        runtime = CameraRuntime(
            control_plane=FakeControlPlane([expired]),
            capture=capture,
            publisher=FakeMediaPublisher(),
            clock=FakeClock(NOW),
        )
        snapshot = await runtime.step()
        self.assertEqual(snapshot.state, CameraLifecycleState.UNAVAILABLE)
        self.assertEqual(capture.open_calls, 0)

    async def test_cancellation_always_closes_resources(self) -> None:
        capture = FakeCaptureDevice([frame(index) for index in range(10)])
        publisher = FakeMediaPublisher()
        runtime = CameraRuntime(
            control_plane=FakeControlPlane([active_demand()]),
            capture=capture,
            publisher=publisher,
            clock=FakeClock(NOW),
            poll_seconds=0.001,
        )
        stop = asyncio.Event()
        task = asyncio.create_task(runtime.run(stop))
        await asyncio.sleep(0)
        stop.set()
        await task
        self.assertEqual(runtime.snapshot.state, CameraLifecycleState.DISABLED)
        self.assertFalse(capture.is_open)
        self.assertFalse(publisher.is_open)


if __name__ == "__main__":
    unittest.main()
