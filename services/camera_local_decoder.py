"""Worker-only local H.264 preview; no capture, transport, auth or Qt ownership."""

from datetime import datetime, timezone
import math
from threading import Event, get_ident
import time

from services.camera_api import CameraAPIError
from services.camera_media import LatestFrame, RGBFrame


MAX_AU_BYTES = 2 * 1024 * 1024
MAX_WIDTH, MAX_HEIGHT = 1280, 720
MAX_AGE_SECONDS = 2
# Candidate capture is fixed at 30 fps. Its bounded appsink may drop an AU
# before assigning EncodedFrame.sequence, so sequence alone cannot prove continuity.
MAX_FRAME_GAP_SECONDS = .05


def _nal_types(payload):
    """Inspect bounded Annex-B headers, not an incremental/SPS/network parser."""
    index = payload.find(b'\x00\x00\x01')
    if index not in (0, 1) or any(payload[:index]):
        raise CameraAPIError('invalid_response')
    kinds = []
    while index != -1:
        header = index + 3
        following = payload.find(b'\x00\x00\x01', header + 1)
        end = len(payload) if following == -1 else following
        if header + 1 >= end or payload[header] & 0x80:
            raise CameraAPIError('invalid_response')
        kind = payload[header] & 31
        if kind not in {1, 5, 6, 7, 8, 9, 12} or len(kinds) >= 64:
            raise CameraAPIError('invalid_response')
        kinds.append(kind)
        index = following
    if kinds.count(9) > 1 or not ({1, 5} & set(kinds)):
        raise CameraAPIError('invalid_response')
    return tuple(kinds)


class _PyAVDecoder:
    def __init__(self):
        try:
            import av
            self._av = av
            self._codec = av.CodecContext.create('h264', 'r')
            self._codec.options = {'max_pixels': str(MAX_WIDTH * MAX_HEIGHT), 'threads': '1',
                                   'err_detect': 'explode'}
            self._codec.open()
            if self._codec.options:
                raise CameraAPIError('unavailable')
        except Exception:
            raise CameraAPIError('unavailable') from None

    def decode(self, payload):
        try:
            frames = self._codec.decode(self._av.Packet(payload))
            if not frames:
                return None
            if len(frames) != 1:
                raise CameraAPIError('invalid_response')
            frame = frames[0]
            if (not 1 <= frame.width <= MAX_WIDTH or not 1 <= frame.height <= MAX_HEIGHT
                    or frame.is_corrupt):
                raise CameraAPIError('invalid_response')
            rgb = frame.reformat(format='rgb24')
            plane = rgb.planes[0]
            return RGBFrame(rgb.width, rgb.height, plane.line_size, bytes(plane))
        except self._av.error.FFmpegError:
            raise CameraAPIError('invalid_response') from None


class LocalH264Decoder:
    """One stream, one calling worker, one latest frame, no hidden thread/queue.

    An authenticated transport must supply complete AUs and dispose this owner on
    revocation/reconnect. request_stop is nonblocking; close is a worker barrier.
    """
    def __init__(self, *, backend_factory=_PyAVDecoder, now_utc=None, monotonic=time.monotonic,
                 expiry_margin=0):
        self._factory = backend_factory
        self._now = now_utc or (lambda: datetime.now(timezone.utc))
        self._monotonic = monotonic
        self._backend = None
        self._last_sequence = None
        self._last_capture = None
        self._waiting = True
        self._worker = None
        self._stop = Event()
        self.frames = LatestFrame(monotonic=monotonic, expiry_margin=expiry_margin)

    @property
    def waiting_for_keyframe(self):
        return self._waiting

    def request_stop(self):
        self._stop.set()
        self.frames.finish()

    def _require_worker(self):
        current = get_ident()
        if self._worker is None:
            self._worker = current
        elif self._worker != current:
            raise CameraAPIError('conflict')

    def _reset(self, *, preserve_frame=False):
        # Dropping the context discards buffered native frames; never decode(None).
        self._backend = None
        self._waiting = True
        if not preserve_frame:
            self.frames.invalidate()

    def feed(self, sequence, captured_at, payload, *, valid_until=None):
        self._require_worker()
        if self._stop.is_set():
            return None
        if (type(sequence) is not int or sequence < 0 or not isinstance(captured_at, datetime)
                or captured_at.tzinfo is None or captured_at.utcoffset() is None
                or not isinstance(payload, bytes) or not 0 < len(payload) <= MAX_AU_BYTES):
            self._reset()
            raise CameraAPIError('invalid_response')
        if valid_until is not None and (type(valid_until) not in (float, int)
                or not math.isfinite(valid_until) or valid_until <= 0):
            self._reset()
            raise CameraAPIError('invalid_response')
        if self._last_sequence is not None and sequence <= self._last_sequence:
            return None
        age = (self._now() - captured_at).total_seconds()
        if not 0 <= age <= MAX_AGE_SECONDS:
            self._reset()
            return None
        started = self._monotonic()
        if valid_until is not None and valid_until <= started:
            self._reset()
            return None
        if valid_until is not None and valid_until - started > 1:
            self._reset()
            raise CameraAPIError('invalid_response')
        capture_gap = (None if self._last_capture is None
                       else (captured_at - self._last_capture).total_seconds())
        discontinuity = ((self._last_sequence is not None and sequence != self._last_sequence + 1)
                         or (capture_gap is not None and not 0 <= capture_gap <= MAX_FRAME_GAP_SECONDS))
        self._last_sequence = sequence
        self._last_capture = captured_at
        try:
            kinds = _nal_types(payload)
            if discontinuity:
                independent = 5 in kinds and {7, 8}.issubset(kinds[:kinds.index(5)])
                # A complete independent AU can replace the old image atomically.
                # Its decode must not create a blank UI poll. Keep ONLY the old
                # frame's existing deadline; any error/stop still clears it.
                self._reset(preserve_frame=independent)
            if self._waiting:
                if 5 not in kinds or not {7, 8}.issubset(kinds[:kinds.index(5)]):
                    return None
                self._backend = self._factory()
                self._waiting = False
            if self._stop.is_set() or (valid_until is not None and self._monotonic() >= valid_until):
                self._reset()
                return None
            frame = self._backend.decode(payload)
            elapsed = self._monotonic() - started
            fresh = 0 <= (self._now() - captured_at).total_seconds() <= MAX_AGE_SECONDS
            if (self._stop.is_set() or not fresh or not 0 <= elapsed <= MAX_AGE_SECONDS - age
                    or (valid_until is not None and self._monotonic() >= valid_until)):
                self._reset()
                return None
            if frame is not None and (not isinstance(frame, RGBFrame)
                    or not 1 <= frame.width <= MAX_WIDTH or not 1 <= frame.height <= MAX_HEIGHT
                    or not frame.width * 3 <= frame.stride <= MAX_WIDTH * 3 + 256
                    or not isinstance(frame.pixels, bytes) or len(frame.pixels) != frame.stride * frame.height):
                raise CameraAPIError('invalid_response')
            if frame is not None:
                self.frames.put(frame, valid_until=valid_until)
        except CameraAPIError as error:
            self._reset()
            if error.code != 'invalid_response':
                raise
            return None
        except BaseException:
            self._reset()
            raise

    def close(self):
        self._require_worker()
        self.request_stop()
        self._reset()
