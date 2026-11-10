"""Lifecycle fakes plus explicitly opted-in real GStreamer with synthetic video."""
import asyncio
from datetime import datetime, timezone, timedelta
import os
import re
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from hydrobox_edge.camera import gstreamer_capture as capture
from hydrobox_edge.camera.domain import CameraConfigurationError, PermanentCameraError, TransientCameraError

NOW = datetime(2026, 11, 5, 12, tzinfo=timezone.utc)
CLOCK = SimpleNamespace(now_utc=lambda: NOW)


class Backend:
    def __init__(self):
        self.opens = self.closes = self.reads = 0
        self.block = None
        self.started = threading.Event()
        self.release = threading.Event()
        self.failure = None
        self.payload = b'\x00\x00\x00\x01synthetic'

    def operation(self, name):
        if self.block == name:
            self.started.set()
            if not self.release.wait(3):
                raise RuntimeError('synthetic barrier not released')
        if self.failure == name:
            raise RuntimeError('synthetic sensitive driver detail')

    def open(self):
        self.opens += 1
        self.operation('open')

    def read(self):
        self.reads += 1
        self.operation('read')
        return self.payload, NOW

    def close(self):
        self.closes += 1
        self.operation('close')


class GStreamerCaptureTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.backend = Backend()
        self.created = []
        def factory(device, clock, *, capture_format):
            self.assertEqual(capture_format, 'mjpeg')
            self.created.append((device, clock))
            return self.backend
        self.capture = capture.GStreamerCapture('/dev/v4l/by-id/synthetic', clock=CLOCK, backend_factory=factory)

    async def asyncTearDown(self):
        self.backend.release.set()
        self.backend.failure = None
        await self.capture.close()

    async def test_no_device_or_dependency_is_opened_by_construction_and_open_is_idempotent(self):
        self.assertEqual(self.created, [])
        with self.assertRaises(TransientCameraError):
            await self.capture.read()
        await asyncio.gather(self.capture.open(), self.capture.open())
        self.assertEqual(self.backend.opens, 1)
        self.assertEqual(len(self.created), 1)
        first, second = await self.capture.read(), await self.capture.read()
        self.assertEqual((first.sequence, second.sequence), (0, 1))
        self.assertEqual(first.content_type, 'video/h264')
        self.assertEqual(first.captured_at, NOW)
        await self.capture.close()
        await self.capture.close()
        self.assertEqual(self.backend.closes, 1)

    async def test_cancelled_open_drains_started_operation_and_closes_partial_resource(self):
        self.backend.block = 'open'
        task = asyncio.create_task(self.capture.open())
        try:
            self.assertTrue(await asyncio.to_thread(self.backend.started.wait, 2))
            task.cancel()
            await asyncio.sleep(0)
            self.assertFalse(task.done())
            task.cancel()
            await asyncio.sleep(0)
            self.assertFalse(task.done())
            self.backend.release.set()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(self.backend.closes, 1)
            self.assertIsNone(self.capture._backend)
        finally:
            self.backend.release.set()
            await asyncio.gather(task, return_exceptions=True)

    async def test_cancelled_read_has_no_late_frame_and_close_waits_for_the_reader(self):
        await self.capture.open()
        self.backend.block = 'read'
        reader = asyncio.create_task(self.capture.read())
        closer = None
        try:
            self.assertTrue(await asyncio.to_thread(self.backend.started.wait, 2))
            reader.cancel()
            closer = asyncio.create_task(self.capture.close())
            await asyncio.sleep(0)
            self.assertEqual(self.backend.closes, 0)
            self.backend.release.set()
            with self.assertRaises(asyncio.CancelledError):
                await reader
            await closer
            self.assertEqual(self.capture._sequence, 0)
            self.assertEqual(self.backend.closes, 1)
        finally:
            self.backend.release.set()
            await asyncio.gather(reader, *([] if closer is None else [closer]), return_exceptions=True)

    async def test_cancelled_close_drains_and_is_not_repeated(self):
        await self.capture.open()
        self.backend.block = 'close'
        task = asyncio.create_task(self.capture.close())
        try:
            self.assertTrue(await asyncio.to_thread(self.backend.started.wait, 2))
            task.cancel()
            await asyncio.sleep(0)
            self.assertFalse(task.done())
            self.backend.release.set()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertIsNone(self.capture._backend)
            await self.capture.close()
            self.assertEqual(self.backend.closes, 1)
        finally:
            self.backend.release.set()
            await asyncio.gather(task, return_exceptions=True)

    async def test_failed_close_blocks_reads_and_can_be_cleaned_before_reopen(self):
        await self.capture.open()
        self.backend.failure = 'close'
        with self.assertRaises(TransientCameraError) as raised:
            await self.capture.close()
        self.assertNotIn('sensitive', str(raised.exception))
        with self.assertRaises(TransientCameraError):
            await self.capture.read()
        self.backend.failure = None
        await self.capture.open()
        self.assertEqual(self.backend.closes, 2)
        self.assertEqual(self.backend.opens, 2)

    async def test_cancelled_failing_close_retains_resource_until_cleanup_succeeds(self):
        await self.capture.open()
        self.backend.block = self.backend.failure = 'close'
        task = asyncio.create_task(self.capture.close())
        try:
            self.assertTrue(await asyncio.to_thread(self.backend.started.wait, 2))
            task.cancel()
            await asyncio.sleep(0)
            self.backend.release.set()
            with self.assertRaises(TransientCameraError):
                await task
            self.assertIs(self.capture._backend, self.backend)
            with self.assertRaises(TransientCameraError):
                await self.capture.read()
            self.backend.failure = None
            await self.capture.close()
            self.assertIsNone(self.capture._backend)
            self.assertEqual(self.backend.closes, 2)
        finally:
            self.backend.release.set()
            await asyncio.gather(task, return_exceptions=True)

    async def test_open_failure_cleans_up_and_does_not_expose_driver_text(self):
        self.backend.failure = 'open'
        with self.assertRaises(TransientCameraError) as raised:
            await self.capture.open()
        self.assertNotIn('sensitive', str(raised.exception))
        self.assertEqual(self.backend.closes, 1)
        self.assertIsNone(self.capture._backend)

    async def test_oversized_or_invalid_frames_are_not_delivered(self):
        await self.capture.open()
        for value in (b'', 'not-bytes', b'x' * (capture.MAX_FRAME_BYTES + 1)):
            self.backend.payload = value
            with self.assertRaises(TransientCameraError):
                await self.capture.read()
        self.assertEqual(self.capture._sequence, 0)

    async def test_explicit_device_path_is_required_without_echoing_bad_values(self):
        for path in ('', 'video0', '/dev/../private', '/dev/video\x00secret', None):
            with self.subTest(path=path), self.assertRaises(CameraConfigurationError) as raised:
                capture.GStreamerCapture(path, clock=CLOCK)
            self.assertNotIn('secret', str(raised.exception))

    async def test_invalid_format_is_rejected_before_backend_selection(self):
        for value in ('auto', 'nv12 ! private', None, []):
            with self.subTest(value=value), self.assertRaises(CameraConfigurationError):
                capture.GStreamerCapture('/dev/v4l/by-id/synthetic', clock=CLOCK, capture_format=value)
        self.assertEqual(self.created, [])

    async def test_missing_gstreamer_is_optional_until_open_and_has_a_fixed_error(self):
        with patch.object(capture, '_load_gst', side_effect=PermanentCameraError('camera.gstreamer_unavailable')):
            device = capture.GStreamerCapture('/dev/v4l/by-id/synthetic', clock=CLOCK)
            with self.assertRaises(PermanentCameraError):
                await device.open()
            await device.close()


@unittest.skipUnless(os.environ.get('HYDROBOX_GST_TEST_NATIVE') == '1', 'explicit synthetic native GStreamer fixture required')
class NativeGStreamerCaptureTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_120_encoder_caps_clock_and_bounded_sink_without_any_camera(self):
        await self.check_encoder('mjpeg')

    async def test_real_nv12_encoder_preserves_caps_clock_and_bounded_sink(self):
        await self.check_encoder('nv12')

    async def check_encoder(self, capture_format):
        gst = capture._load_gst()
        self.assertEqual(gst.version()[:2], (1, 20))
        original_parse = gst.parse_launch
        paths = []
        real_pipelines = []
        class Pipeline:
            def __init__(self, real):
                self.real = real
            def __getattr__(self, key):
                return getattr(self.real, key)
            def get_by_name(self, name):
                if name == 'capture_src':
                    return SimpleNamespace(set_property=lambda key, value: paths.append((key, value)))
                return self.real.get_by_name(name)
        def synthetic_graph(text):
            self.assertEqual(text, capture.capture_pipeline(capture_format))
            source = 'v4l2src name=capture_src do-timestamp=true ! '
            self.assertIn(source, text)
            substitute = 'videotestsrc name=capture_src is-live=true do-timestamp=true ! '
            text = text.replace(source, substitute + ('jpegenc ! ' if capture_format == 'mjpeg' else ''), 1)
            self.assertNotIn('v4l2src', text)
            real = original_parse(text)
            real_pipelines.append(real)
            return Pipeline(real)
        clock = SimpleNamespace(now_utc=lambda: datetime.now(timezone.utc))
        device = capture.GStreamerCapture('/dev/this-device-does-not-exist', clock=clock, capture_format=capture_format)
        with patch.object(gst, 'parse_launch', side_effect=synthetic_graph):
            try:
                await device.open()
                first, second = await device.read(), await device.read()
                self.assertEqual((first.sequence, second.sequence), (0, 1))
                self.assertTrue(first.payload.startswith((b'\x00\x00\x00\x01', b'\x00\x00\x01')))
                self.assertEqual(first.content_type, 'video/h264')
                for value in (first, second):
                    kinds = [match[0] & 31 for match in re.findall(b'\x00\x00\x01(.)', value.payload, re.DOTALL)]
                    self.assertIn(5, kinds)
                    self.assertTrue({7, 8}.issubset(kinds[:kinds.index(5)]))
                    self.assertNotIn(1, kinds)  # No dependency on a dropped previous AU.
                self.assertLessEqual(first.captured_at, clock.now_utc())
                self.assertGreater(first.captured_at, clock.now_utc() - timedelta(seconds=2))
                sink = real_pipelines[0].get_by_name('capture_sink')
                self.assertEqual(sink.get_property('max-buffers'), 1)
                self.assertTrue(sink.get_property('drop'))
                self.assertFalse(sink.get_property('wait-on-eos'))
                self.assertEqual(paths, [('device', '/dev/this-device-does-not-exist')])

                # The runtime must consume this actual encoder continuously,
                # independently of its slower remote control-plane interval.
                from hydrobox_edge.adapters.simulation import SystemClock
                from hydrobox_edge.camera.domain import CameraDemand
                from hydrobox_edge.camera.runtime import CameraRuntime
                from hydrobox_edge.camera.simulation import FakeMediaPublisher
                class Control:
                    calls = 0
                    async def current_demand(self):
                        self.calls += 1
                        return CameraDemand(0)
                class Preview:
                    active_sessions = 1  # Synthetic authorized port only.
                    offers = 0
                    latest = None
                    def offer(self, value):
                        self.offers += 1
                        self.latest = value
                    def clear(self):
                        self.latest = None
                stop = asyncio.Event()
                original_read = device.read
                reads = 0
                async def read_until_stop():
                    nonlocal reads
                    result = await original_read()
                    reads += 1
                    if reads == 15:
                        stop.set()
                    return result
                control, preview = Control(), Preview()
                publisher = FakeMediaPublisher()
                runtime = CameraRuntime(control_plane=control, capture=device,
                    publisher=publisher, clock=SystemClock(), local_preview=preview,
                    poll_seconds=.2)
                with patch.object(device, 'read', side_effect=read_until_stop):
                    await asyncio.wait_for(runtime.run(stop), 5)
                self.assertEqual(preview.offers, 14)
                self.assertIsNone(preview.latest)
                self.assertGreaterEqual(control.calls, 2)
                self.assertLess(control.calls, preview.offers)
                self.assertEqual(publisher.open_calls, 0)
            finally:
                await device.close()
            self.assertEqual(real_pipelines[0].get_state(gst.SECOND)[1], gst.State.NULL)
