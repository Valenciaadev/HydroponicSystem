"""Optional GStreamer capture adapter. Constructing/importing it never opens a device."""
from __future__ import annotations

import asyncio
from datetime import timedelta
from pathlib import PurePosixPath

from .domain import CameraConfigurationError, CameraError, EncodedFrame, PermanentCameraError, TransientCameraError
from .ports import CameraClock


# Candidate explicitly advertised by the user's MX Brio705 inventory. No fallback.
# Static graph: a device path is assigned as a property, never interpolated here.
# Both the appsink and each viewer retain only the latest AU. Encode every AU
# as SPS/PPS+IDR so dropping one cannot break a prediction chain until the next
# one-second keyframe. Keep bounded queues, freshness and decoder reset guards.
PIPELINE = (
    'v4l2src name=capture_src do-timestamp=true ! '
    'image/jpeg,width=1280,height=720,framerate=30/1 ! jpegdec ! videoconvert ! '
    'video/x-raw,format=I420 ! x264enc tune=zerolatency speed-preset=ultrafast '
    'bitrate=1500 key-int-max=1 byte-stream=true ! h264parse config-interval=-1 ! '
    'video/x-h264,profile=constrained-baseline,stream-format=byte-stream,alignment=au ! '
    'appsink name=capture_sink emit-signals=false max-buffers=1 drop=true wait-on-eos=false sync=false'
)
MAX_FRAME_BYTES = 2 * 1024 * 1024
MAX_FRAME_AGE_NS = 2_000_000_000


def capture_pipeline(capture_format):
    """Two fixed 720p30 graphs, selected explicitly; never probe/fallback on failure."""
    if type(capture_format) is not str or capture_format not in {'mjpeg', 'nv12'}:
        raise CameraConfigurationError('camera capture format is unsupported')
    if capture_format == 'nv12':
        return PIPELINE.replace(
            'image/jpeg,width=1280,height=720,framerate=30/1 ! jpegdec ! ',
            'video/x-raw,format=NV12,width=1280,height=720,framerate=30/1 ! ', 1)
    return PIPELINE


def _load_gst():
    try:
        import gi
        gi.require_version('Gst', '1.0')
        from gi.repository import Gst
        Gst.init(None)
        return Gst
    except Exception:
        raise PermanentCameraError('camera.gstreamer_unavailable') from None


class _GstCapture:
    """Blocking GI operations, called only by the adapter's serialized worker."""
    def __init__(self, device_path: str, clock: CameraClock, *, capture_format='mjpeg'):
        self.device_path = device_path
        self.clock = clock
        self.graph = capture_pipeline(capture_format)
        self.gst = None
        self.pipeline = None
        self.sink = None

    def open(self):
        self.gst = _load_gst()
        try:
            self.pipeline = self.gst.parse_launch(self.graph)
        except Exception:
            raise PermanentCameraError('camera.gstreamer_pipeline_unavailable') from None
        source = self.pipeline.get_by_name('capture_src')
        self.sink = self.pipeline.get_by_name('capture_sink')
        if source is None or self.sink is None:
            raise PermanentCameraError('camera.gstreamer_pipeline_invalid')
        source.set_property('device', self.device_path)
        if self.pipeline.set_state(self.gst.State.PLAYING) == self.gst.StateChangeReturn.FAILURE:
            raise TransientCameraError('camera.capture_start_failed')
        result, current, _ = self.pipeline.get_state(5 * self.gst.SECOND)
        if result == self.gst.StateChangeReturn.FAILURE or current != self.gst.State.PLAYING:
            raise TransientCameraError('camera.capture_start_timeout')

    def _check_bus(self):
        message = self.pipeline.get_bus().timed_pop_filtered(0, self.gst.MessageType.ERROR | self.gst.MessageType.EOS)
        if message is not None:
            # Driver/debug text can contain paths or credentials; expose only a fixed code.
            raise TransientCameraError('camera.capture_ended' if message.type == self.gst.MessageType.EOS
                                       else 'camera.capture_error')

    def read(self):
        self._check_bus()
        sample = self.sink.emit('try-pull-sample', self.gst.SECOND)
        if sample is None:
            self._check_bus()
            raise TransientCameraError('camera.capture_frame_timeout')
        caps = sample.get_caps()
        structure = None if caps is None else caps.get_structure(0)
        if (structure is None or structure.get_name() != 'video/x-h264'
                or structure.get_string('stream-format') != 'byte-stream'
                or structure.get_string('alignment') != 'au'):
            raise PermanentCameraError('camera.capture_caps_invalid')
        buffer = sample.get_buffer()
        size = buffer.get_size()
        if not 0 < size <= MAX_FRAME_BYTES:
            raise TransientCameraError('camera.capture_frame_size_invalid')
        segment = sample.get_segment()
        clock = self.pipeline.get_clock()
        if segment is None or clock is None or buffer.pts == self.gst.CLOCK_TIME_NONE:
            raise TransientCameraError('camera.capture_clock_unavailable')
        # x264 may offset PTS. Segment translation is essential; raw PTS is not age.
        running = segment.to_running_time(self.gst.Format.TIME, buffer.pts)
        if running == self.gst.CLOCK_TIME_NONE:
            raise TransientCameraError('camera.capture_clock_unavailable')
        age = clock.get_time() - self.pipeline.get_base_time() - running
        if not 0 <= age <= MAX_FRAME_AGE_NS:
            raise TransientCameraError('camera.capture_frame_stale')
        captured_at = self.clock.now_utc() - timedelta(microseconds=age // 1000)
        payload = bytes(buffer.extract_dup(0, size))
        if len(payload) != size:
            raise TransientCameraError('camera.capture_frame_incomplete')
        return payload, captured_at

    def close(self):
        if self.pipeline is not None:
            if self.pipeline.set_state(self.gst.State.NULL) == self.gst.StateChangeReturn.FAILURE:
                raise TransientCameraError('camera.capture_close_failed')
            self.pipeline = None
            self.sink = None


class GStreamerCapture:
    """One owner, bounded appsink, drained cancellation, no UI/SQLite/media transport."""
    def __init__(self, device_path: str, *, clock: CameraClock, capture_format='mjpeg', backend_factory=_GstCapture):
        if (not isinstance(device_path, str) or not device_path or '\x00' in device_path
                or len(device_path) > 4096 or not PurePosixPath(device_path).is_absolute()
                or '..' in PurePosixPath(device_path).parts):
            raise CameraConfigurationError('camera explicit absolute device path required')
        self._device_path = device_path
        capture_pipeline(capture_format)  # Validate before any dependency/device is opened.
        self._capture_format = capture_format
        self._clock = clock
        self._factory = backend_factory
        self._backend = None
        self._ready = False
        self._sequence = 0
        self._lock = asyncio.Lock()

    async def _call(self, operation):
        def invoke():
            try:
                return operation()
            except CameraError:
                raise
            except Exception:
                raise TransientCameraError('camera.capture_operation_failed') from None
        task = asyncio.create_task(asyncio.to_thread(invoke))
        cancelled = False
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                # Repeated cancellation must not abandon the worker either.
                cancelled = True
        result = task.result()  # A failed close retains its resource for retry.
        if cancelled:
            raise asyncio.CancelledError
        return result

    def _open_blocking(self):
        self._backend = self._factory(self._device_path, self._clock, capture_format=self._capture_format)
        self._backend.open()

    async def _close_locked(self):
        self._ready = False
        if self._backend is not None:
            try:
                await self._call(self._backend.close)
            except asyncio.CancelledError:
                self._backend = None  # The successful close was drained by _call.
                raise
            self._backend = None

    async def open(self):
        async with self._lock:
            if self._ready:
                return
            await self._close_locked()
            try:
                await self._call(self._open_blocking)
                self._ready = True
            except BaseException:
                await self._close_locked()
                raise

    async def read(self):
        async with self._lock:
            if not self._ready:
                raise TransientCameraError('camera.capture_not_open')
            payload, captured_at = await self._call(self._backend.read)
            if not isinstance(payload, bytes) or not 0 < len(payload) <= MAX_FRAME_BYTES:
                raise TransientCameraError('camera.capture_frame_size_invalid')
            try:
                frame = EncodedFrame(self._sequence, captured_at, payload, 'video/h264')
            except (ValueError, TypeError, AttributeError):
                raise TransientCameraError('camera.capture_frame_invalid') from None
            self._sequence += 1
            return frame

    async def close(self):
        async with self._lock:
            await self._close_locked()
