"""Single camera owner, isolated local demand and bounded remote work. No hardware."""
import asyncio
import unittest

from hydrobox_edge.adapters.simulation.clock import FakeClock
from hydrobox_edge.camera.domain import CameraDemand, CameraLifecycleState, PermanentCameraError, TransientCameraError
from hydrobox_edge.camera.runtime import CameraRuntime
from hydrobox_edge.camera.simulation import FakeCaptureDevice, FakeControlPlane, FakeMediaPublisher
from tests.unit.test_camera_runtime import NOW, active_demand, frame


class Preview:
    def __init__(self):
        self.active_sessions = 1  # Synthetic, pre-authorized test port; no anonymous endpoint.
        self.latest = None
        self.offers = 0
        self.fail = False

    def offer(self, value):
        if self.fail:
            raise TransientCameraError('synthetic local transport failure')
        self.latest = value
        self.offers += 1

    def clear(self):
        self.latest = None


class LocalCameraFanoutTests(unittest.IsolatedAsyncioTestCase):
    def runtime(self, *, control=None, capture=None, publisher=None):
        self.preview = Preview()
        self.clock = FakeClock(NOW)
        self.capture = capture or FakeCaptureDevice([frame(n) for n in range(1, 30)])
        self.publisher = publisher or FakeMediaPublisher()
        result = CameraRuntime(control_plane=control or FakeControlPlane(), capture=self.capture,
                               publisher=self.publisher, clock=self.clock, local_preview=self.preview)
        self.addAsyncCleanup(result.close)
        return result

    async def test_api_absent_or_denied_keeps_local_preview_without_remote_grant(self):
        for error in (TransientCameraError, PermanentCameraError):
            class FailedControl:
                async def current_demand(self):
                    raise error('synthetic failure must not appear in diagnostics')
            runtime = self.runtime(control=FailedControl())
            result = await runtime.step()
            self.assertEqual(result.state, CameraLifecycleState.READY)
            self.assertEqual(result.remote_error_code, 'REMOTE_DEMAND_UNAVAILABLE')
            self.assertEqual(result.active_sessions, 0)
            self.assertEqual((result.local_sessions, result.frames_previewed), (1, 1))
            self.assertEqual(self.preview.latest.sequence, 1)
            self.assertEqual(self.publisher.open_calls, 0)
            self.assertNotIn('synthetic failure', repr(result))
            await runtime.close()

    async def test_local_logout_keeps_remote_viewers_and_same_capture(self):
        runtime = self.runtime(control=FakeControlPlane([active_demand()]))
        await runtime.step()
        self.preview.active_sessions = 0
        result = await runtime.step()
        self.assertIsNone(self.preview.latest)
        self.assertEqual(result.local_sessions, 0)
        self.assertEqual(result.frames_published, 2)
        self.assertEqual((self.capture.open_calls, self.capture.close_calls), (1, 0))
        self.assertTrue(self.publisher.is_open)

    async def test_remote_idle_or_expiry_keeps_local_capture(self):
        runtime = self.runtime(control=FakeControlPlane([active_demand(), CameraDemand(0)]))
        await runtime.step()
        self.clock.advance_ms(360000)
        result = await runtime.step()
        self.assertEqual(result.frames_previewed, 2)
        self.assertEqual(result.active_sessions, 0)
        self.assertEqual(result.remote_state, CameraLifecycleState.UNAVAILABLE)
        self.assertFalse(self.publisher.is_open)
        self.assertEqual((self.capture.open_calls, self.capture.close_calls), (1, 0))

    async def test_slow_api_has_one_request_while_local_frames_continue(self):
        class SlowControl:
            calls = 0
            async def current_demand(self):
                self.calls += 1
                await asyncio.Event().wait()
        control = SlowControl()
        runtime = self.runtime(control=control)
        for _ in range(8):
            await asyncio.wait_for(runtime.step(), 1)
        self.assertEqual(control.calls, 1)
        self.assertEqual(self.preview.latest.sequence, 8)
        self.assertEqual(runtime.snapshot.frames_previewed, 8)
        self.assertEqual(self.publisher.open_calls, 0)

    async def test_slow_remote_publisher_drops_old_pending_frames_without_stalling_preview(self):
        gate = asyncio.Event()
        class SlowPublisher(FakeMediaPublisher):
            async def publish(self, value):
                if value.sequence == 1:
                    await gate.wait()
                await super().publish(value)
        publisher = SlowPublisher()
        runtime = self.runtime(control=FakeControlPlane([active_demand()]), publisher=publisher)
        for _ in range(8):
            await asyncio.wait_for(runtime.step(), 1)
        self.assertEqual(self.preview.latest.sequence, 8)
        self.assertEqual(runtime.snapshot.frames_dropped, 6)
        self.assertEqual(publisher.published, [])
        gate.set()
        await asyncio.sleep(0)
        self.assertEqual([f.sequence for f in publisher.published], [1, 8])
        self.assertEqual(self.capture.open_calls, 1)

    async def test_cached_grant_expires_even_while_api_request_is_still_pending(self):
        class SlowAfterGrant:
            calls = 0
            async def current_demand(self):
                self.calls += 1
                if self.calls == 1:
                    return active_demand()
                await asyncio.Event().wait()
        control = SlowAfterGrant()
        runtime = self.runtime(control=control)
        await runtime.step()
        await runtime.step()
        self.clock.advance_ms(360000)
        result = await runtime.step()
        self.assertEqual(control.calls, 2)
        self.assertEqual(result.active_sessions, 0)
        self.assertEqual(result.frames_previewed, 3)
        self.assertFalse(self.publisher.is_open)
        self.assertEqual([f.sequence for f in self.publisher.published], [1, 2])

    async def test_expiry_during_remote_open_never_publishes_after_wait(self):
        gate = asyncio.Event()
        class SlowOpen(FakeMediaPublisher):
            async def open(self, demand):
                await gate.wait()
                await super().open(demand)
        runtime = self.runtime(control=FakeControlPlane([active_demand()]), publisher=SlowOpen())
        await runtime.step()
        self.clock.advance_ms(360000)
        gate.set()
        await asyncio.sleep(0)
        result = await runtime.step()
        self.assertEqual(self.publisher.published, [])
        self.assertEqual(result.frames_previewed, 2)
        self.assertTrue(self.capture.is_open)

    async def test_remote_failure_is_visible_and_recovery_does_not_reopen_capture(self):
        runtime = self.runtime(control=FakeControlPlane([active_demand()]))
        self.publisher.fail_publish = True
        result = await runtime.step()
        self.assertEqual(result.state, CameraLifecycleState.READY)
        self.assertEqual(result.remote_state, CameraLifecycleState.DEGRADED)
        self.assertEqual(result.remote_error_code, 'REMOTE_MEDIA_UNAVAILABLE')
        self.publisher.fail_publish = False
        result = await runtime.step()
        self.assertEqual(result.frames_published, 1)
        self.assertIsNone(result.remote_error_code)
        self.assertEqual(self.capture.open_calls, 1)

    async def test_local_preview_failure_does_not_stop_remote(self):
        runtime = self.runtime(control=FakeControlPlane([active_demand()]))
        self.preview.fail = True
        result = await runtime.step()
        self.assertEqual(result.local_error_code, 'LOCAL_PREVIEW_UNAVAILABLE')
        self.assertEqual(result.frames_published, 1)
        self.assertIsNone(self.preview.latest)
        self.preview.fail = False
        self.assertIsNone((await runtime.step()).local_error_code)
        self.assertEqual(self.capture.open_calls, 1)

    async def test_revocation_during_capture_does_not_deliver_late_frame_or_keep_capture_open(self):
        gate, started = asyncio.Event(), asyncio.Event()
        class DelayedCapture(FakeCaptureDevice):
            async def read(self):
                started.set()
                await gate.wait()
                return await super().read()
        runtime = self.runtime(capture=DelayedCapture([frame(1)]))
        reading = asyncio.create_task(runtime.step())
        await started.wait()
        self.preview.active_sessions = 0
        self.preview.clear()
        gate.set()
        result = await reading
        self.assertEqual(self.preview.offers, 0)
        self.assertEqual(result.state, CameraLifecycleState.UNAVAILABLE)
        self.assertFalse(self.capture.is_open)

    async def test_close_cancels_both_owned_tasks_and_clears_preview(self):
        gate = asyncio.Event()
        class SlowPublisher(FakeMediaPublisher):
            async def publish(self, value):
                await gate.wait()
        runtime = self.runtime(control=FakeControlPlane([active_demand()]), publisher=SlowPublisher())
        await runtime.step()
        owned = runtime._publish_task
        await runtime.close()
        self.assertTrue(owned.done())
        self.assertIsNone(runtime._demand_task)
        self.assertIsNone(runtime._publish_task)
        self.assertIsNone(self.preview.latest)
        self.assertFalse(self.capture.is_open or self.publisher.is_open)
        with self.assertRaises(RuntimeError):
            await runtime.step()

    async def test_local_session_count_is_strict_before_open_or_api(self):
        for invalid in (True, -1, 5):
            runtime = self.runtime()
            self.preview.active_sessions = invalid
            with self.assertRaises(ValueError):
                await runtime.step()
            self.assertEqual(self.capture.open_calls, 0)
            self.assertIsNone(runtime._demand_task)

    async def test_close_waits_started_capture_and_never_delivers_a_late_frame(self):
        gate, started = asyncio.Event(), asyncio.Event()
        class DelayedCapture(FakeCaptureDevice):
            async def read(self):
                started.set()
                await gate.wait()
                return await super().read()
        runtime = self.runtime(capture=DelayedCapture([frame(1)]))
        reading = asyncio.create_task(runtime.step())
        await started.wait()
        closing = asyncio.create_task(runtime.close())
        await asyncio.sleep(0)
        self.assertFalse(closing.done())
        gate.set()
        await reading
        await closing
        self.assertEqual(self.preview.offers, 0)
        self.assertEqual(self.capture.close_calls, 1)
        self.assertEqual(runtime.snapshot.state, CameraLifecycleState.DISABLED)

    async def test_expired_grant_discards_unsent_frames_but_does_not_claim_to_recall_started_io(self):
        gate = asyncio.Event()
        class SlowPublisher(FakeMediaPublisher):
            async def publish(self, value):
                if value.sequence == 1:
                    await gate.wait()
                await super().publish(value)
        runtime = self.runtime(control=FakeControlPlane([active_demand()]), publisher=SlowPublisher())
        await runtime.step()
        await runtime.step()
        self.clock.advance_ms(360000)
        result = await runtime.step()
        self.assertEqual(result.frames_previewed, 3)
        gate.set()
        await asyncio.sleep(0)
        self.assertEqual([f.sequence for f in self.publisher.published], [1])
        self.assertFalse(self.publisher.is_open)
