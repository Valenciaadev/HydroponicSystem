"""Continuous synthetic reads, bounded demand polling and responsive shutdown."""

import asyncio
from datetime import timedelta
import unittest

from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.camera.domain import CameraDemand, CameraLifecycleState, EncodedFrame, TransientCameraError
from hydrobox_edge.camera.runtime import CameraRuntime
from hydrobox_edge.camera.simulation import FakeCaptureDevice, FakeControlPlane, FakeMediaPublisher
from tests.unit.test_camera_runtime import NOW, active_demand, frame
from tests.unit.test_local_camera_fanout import Preview


class CameraCadenceTests(unittest.IsolatedAsyncioTestCase):
    def runtime(self, *, control=None, capture=None, **options):
        self.clock = FakeClock(NOW)
        self.stop = asyncio.Event()
        self.preview = Preview()  # Synthetic authorized port, not an auth endpoint.
        self.capture = capture or FakeCaptureDevice([frame(n) for n in range(100)])
        self.publisher = FakeMediaPublisher()
        runtime = CameraRuntime(control_plane=control or FakeControlPlane(), capture=self.capture,
            publisher=self.publisher, local_preview=self.preview, clock=self.clock,
            monotonic=lambda: self.clock.monotonic_ms() / 1000, **options)
        self.addAsyncCleanup(runtime.close)
        return runtime

    def timed_capture(self, count, observe=None):
        owner = self
        class TimedCapture(FakeCaptureDevice):
            reads = 0
            async def read(self):
                await asyncio.sleep(0)
                owner.clock.advance_ms(33)
                self.reads += 1
                if observe is not None:
                    observe(self.reads)
                if self.reads == count:
                    owner.stop.set()
                return EncodedFrame(self.reads, owner.clock.now_utc(), b'synthetic-au')
        return TimedCapture()

    async def test_active_run_consumes_each_frame_without_poll_sleep_and_throttles_http_monotonically(self):
        owner = self
        class Control(FakeControlPlane):
            calls = 0
            async def current_demand(self):
                self.calls += 1
                return CameraDemand(0)
        def adjust_civil_clock(reads):
            if reads == 10:
                owner.clock._now += timedelta(days=1)
        control = Control()
        runtime = self.runtime(control=control, capture=self.timed_capture(91, adjust_civil_clock), poll_seconds=1)
        await runtime.run(self.stop)
        self.assertEqual(self.capture.reads, 91)
        self.assertEqual(runtime.snapshot.frames_previewed, 90)
        self.assertEqual(control.calls, 3)
        self.assertEqual(self.clock.sleep_calls, [])
        self.assertEqual(self.clock.monotonic_ms(), 3003)
        self.assertEqual(self.capture.open_calls, 1)
        self.assertEqual(self.capture.close_calls, 1)

    async def test_slow_api_keeps_exactly_one_request_without_blocking_local_frames(self):
        class SlowControl:
            calls = 0
            async def current_demand(self):
                self.calls += 1
                await asyncio.Event().wait()
        control = SlowControl()
        runtime = self.runtime(control=control, capture=self.timed_capture(91), poll_seconds=.5)
        await runtime.run(self.stop)
        self.assertEqual(runtime.snapshot.frames_previewed, 90)
        self.assertEqual(control.calls, 1)
        self.assertIsNone(runtime._demand_task)
        self.assertEqual(self.publisher.open_calls, 0)

    async def test_grant_expires_while_later_query_waits_and_local_capture_continues(self):
        class Control:
            calls = 0
            async def current_demand(self):
                self.calls += 1
                if self.calls == 1:
                    from dataclasses import replace
                    return replace(active_demand(), expires_at=NOW + timedelta(seconds=1.05))
                await asyncio.Event().wait()
        observations = []
        runtime = None
        def observe(reads):
            if reads == 45:
                observations.append((self.publisher.is_open, runtime.snapshot.active_sessions,
                                     runtime.snapshot.frames_previewed))
        control = Control()
        runtime = self.runtime(control=control, capture=self.timed_capture(80, observe), poll_seconds=1)
        await runtime.run(self.stop)
        self.assertEqual(control.calls, 2)
        self.assertEqual(observations, [(False, 0, 44)])
        self.assertEqual(runtime.snapshot.frames_previewed, 79)
        self.assertEqual(self.capture.open_calls, 1)

    async def test_completed_request_is_processed_without_starting_another_poll(self):
        release = asyncio.Event()
        class Control:
            calls = 0
            async def current_demand(self):
                self.calls += 1
                await release.wait()
                return active_demand()
        control = Control()
        runtime = self.runtime(control=control)
        await runtime.step()
        release.set()
        await asyncio.sleep(0)
        result = await runtime.step(poll_remote=False)
        self.assertEqual(control.calls, 1)
        self.assertEqual(result.frames_previewed, 2)
        self.assertEqual(result.frames_published, 1)

    async def test_new_local_demand_is_observed_without_waiting_for_remote_poll_interval(self):
        runtime = self.runtime(capture=self.timed_capture(2), poll_seconds=2)
        self.preview.active_sessions = 0
        sleep = self.clock.sleep
        async def local_arrives(seconds):
            self.assertEqual(seconds, .1)
            await sleep(seconds)
            self.preview.active_sessions = 1
        self.clock.sleep = local_arrives
        await runtime.run(self.stop)
        self.assertEqual(self.clock.sleep_calls, [.1])
        self.assertEqual(runtime.snapshot.frames_previewed, 1)

    async def test_slow_open_does_not_create_a_backlog_of_missed_http_polls(self):
        class Control(FakeControlPlane):
            calls = 0
            async def current_demand(self):
                self.calls += 1
                return CameraDemand(0)
        control = Control()
        capture = self.timed_capture(3)
        original_open = capture.open
        async def slow_open():
            self.clock.advance_ms(5000)
            await original_open()
        capture.open = slow_open
        runtime = self.runtime(control=control, capture=capture, poll_seconds=1)
        await runtime.run(self.stop)
        self.assertEqual(control.calls, 2)
        self.assertEqual(runtime.snapshot.frames_previewed, 2)

    async def test_expiry_during_open_closes_without_reading_even_one_unauthorized_frame(self):
        from dataclasses import replace
        control = FakeControlPlane([replace(active_demand(), expires_at=NOW + timedelta(seconds=1))])
        capture = self.timed_capture(1)
        original_open = capture.open
        async def slow_open():
            self.clock.advance_ms(2000)
            await original_open()
        capture.open = slow_open
        runtime = self.runtime(control=control, capture=capture)
        self.preview.active_sessions = 0
        result = await runtime.step()
        self.assertEqual(capture.reads, 0)
        self.assertEqual(capture.close_calls, 1)
        self.assertEqual(result.active_sessions, 0)
        self.assertEqual(result.state, CameraLifecycleState.UNAVAILABLE)

    async def test_local_revocation_during_open_does_not_start_native_read(self):
        capture = self.timed_capture(1)
        original_open = capture.open
        async def revoked_open():
            await original_open()
            self.preview.active_sessions = 0
        capture.open = revoked_open
        runtime = self.runtime(capture=capture)
        result = await runtime.step()
        self.assertEqual(capture.reads, 0)
        self.assertEqual(capture.close_calls, 1)
        self.assertEqual(result.local_sessions, 0)

    async def assert_wait_interruptible(self, *, retry=False, close=False):
        runtime = self.runtime(poll_seconds=60, retry_seconds=60)
        sleeping = asyncio.Event()
        async def long_sleep(seconds):
            self.assertEqual(seconds, 60)
            sleeping.set()
            await asyncio.Event().wait()
        self.clock.sleep = long_sleep
        if retry:
            self.capture.fail_open = True
        else:
            runtime._preview = None
        running = asyncio.create_task(runtime.run(self.stop))
        try:
            await asyncio.wait_for(sleeping.wait(), 1)
            if close:
                await asyncio.wait_for(runtime.close(), 1)
            else:
                self.stop.set()
            await asyncio.wait_for(running, 1)
        finally:
            if not running.done():
                self.stop.set()
                running.cancel()
            await asyncio.gather(running, return_exceptions=True)
        self.assertEqual(runtime.snapshot.state, CameraLifecycleState.DISABLED)

    async def test_stop_interrupts_long_idle_without_waiting_for_poll_interval(self):
        await self.assert_wait_interruptible()

    async def test_close_interrupts_idle_without_setting_callers_stop_event(self):
        await self.assert_wait_interruptible(close=True)
        self.assertFalse(self.stop.is_set())

    async def test_stop_interrupts_retry_after_failed_capture_open(self):
        await self.assert_wait_interruptible(retry=True)

    async def assert_stop_during_capture(self, during):
        entered, release = asyncio.Event(), asyncio.Event()
        class Capture(FakeCaptureDevice):
            reads = 0
            async def open(self):
                if during == 'open':
                    entered.set()
                    await release.wait()
                await super().open()
            async def read(self):
                self.reads += 1
                if during == 'read':
                    entered.set()
                    await release.wait()
                return frame(1)
        runtime = self.runtime(capture=Capture())
        running = asyncio.create_task(runtime.run(self.stop))
        try:
            await asyncio.wait_for(entered.wait(), 1)
            self.stop.set()
            release.set()
            await asyncio.wait_for(running, 1)
        finally:
            release.set()
            self.stop.set()
            await asyncio.gather(running, return_exceptions=True)
        self.assertEqual(self.capture.reads, 0 if during == 'open' else 1)
        self.assertEqual(self.preview.offers, 0)
        self.assertEqual(self.publisher.published, [])
        self.assertEqual(self.capture.close_calls, 1)

    async def test_stop_after_open_does_not_start_read_or_offer_frame(self):
        await self.assert_stop_during_capture('open')

    async def test_stop_during_read_drains_without_offering_or_publishing_late_frame(self):
        await self.assert_stop_during_capture('read')

    async def test_two_runs_cannot_share_the_same_capture_owner(self):
        entered, release = asyncio.Event(), asyncio.Event()
        class Capture(FakeCaptureDevice):
            async def read(self):
                entered.set()
                await release.wait()
                return frame(1)
        runtime = self.runtime(capture=Capture())
        running = asyncio.create_task(runtime.run(self.stop))
        try:
            await asyncio.wait_for(entered.wait(), 1)
            with self.assertRaises(RuntimeError):
                await runtime.run(asyncio.Event())
            self.assertFalse(running.done())
        finally:
            self.stop.set()
            release.set()
            await running
        with self.assertRaises(RuntimeError):
            await runtime.run(asyncio.Event())

    async def test_clock_sleep_defect_is_not_hidden_as_a_network_retry(self):
        runtime = self.runtime()
        runtime._preview = None
        async def bad_sleep(seconds):
            raise RuntimeError('synthetic local clock defect')
        self.clock.sleep = bad_sleep
        with self.assertRaises(RuntimeError):
            await runtime.run(self.stop)
        self.assertEqual(runtime.snapshot.state, CameraLifecycleState.DISABLED)

    async def test_failed_cleanup_after_partial_open_remains_owned_until_close_succeeds(self):
        class Capture(FakeCaptureDevice):
            async def open(self):
                self.is_open = True
                raise TransientCameraError('synthetic partial native open')
            async def close(self):
                self.close_calls += 1
                if self.close_calls < 3:
                    raise TransientCameraError('synthetic native cleanup failure')
                self.is_open = False
        capture = Capture()
        runtime = self.runtime(capture=capture)
        with self.assertRaises(TransientCameraError):
            await runtime.step()
        self.assertTrue(capture.is_open)
        self.assertTrue(runtime._capture_owned)
        with self.assertRaises(TransientCameraError):
            await runtime.close()
        self.assertTrue(runtime._capture_owned)
        self.assertEqual(runtime.snapshot.state, CameraLifecycleState.STOPPING)
        await runtime.close()
        self.assertFalse(capture.is_open)
        self.assertFalse(runtime._capture_owned)
        self.assertEqual(capture.close_calls, 3)

    async def test_failed_close_blocks_reads_and_preserves_cleanup_reference_for_retry(self):
        class Capture(FakeCaptureDevice):
            fail_close = True
            async def close(self):
                self.close_calls += 1
                if self.fail_close:
                    raise TransientCameraError('synthetic failed native close')
                self.is_open = False
        capture = Capture([frame(1), frame(2)])
        runtime = self.runtime(capture=capture)
        await runtime.step()
        with self.assertRaises(TransientCameraError):
            await runtime.close()
        self.assertFalse(runtime._opened)
        self.assertTrue(runtime._capture_owned)
        with self.assertRaises(RuntimeError):
            await runtime.step()
        capture.fail_close = False
        await runtime.close()
        self.assertFalse(runtime._capture_owned)
