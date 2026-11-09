"""Recvonly WHEP: a single worker and one latest frame, never Qt or capture.

The optional aiortc runtime is imported only upon explicit playback. HTTP
signalling trusts only the configured HTTPS relay; no redirect/proxy fallback.
"""
import asyncio
from dataclasses import dataclass, field
from http.client import HTTPSConnection
import logging
import math
import ssl
from threading import Event, Lock, Thread
import time
from urllib.parse import urljoin, urlsplit

from config.camera_api import https_origin
from services.camera_api import CameraAPIError, _secret


@dataclass(frozen=True)
class RGBFrame:
    width: int
    height: int
    stride: int
    pixels: bytes = field(repr=False)


class LatestFrame:
    """Overwrite, never queue. Closing also blocks late writes/status events."""
    def __init__(self, *, monotonic=None, expiry_margin=0):
        if (type(expiry_margin) not in (float, int) or not math.isfinite(expiry_margin)
                or not 0 <= expiry_margin <= .1):
            raise CameraAPIError('invalid_response')
        self._lock = Lock()
        self._frame = None
        self._state = "connecting"
        self._closed = False
        self._monotonic = monotonic or time.monotonic
        self._valid_until = self._last_mono = None
        self._expiry_margin = expiry_margin

    def _expire_if_due(self):
        # Retain this deadline after take(): Qt may still display its copied RGB.
        if self._valid_until is None or self._closed:
            return
        now = self._monotonic()
        if (type(now) not in (float, int) or not math.isfinite(now)
                or now < 0 or (self._last_mono is not None and now < self._last_mono)
                or now >= self._valid_until - self._expiry_margin):
            self._frame = None
            self._state = 'expired'
        if type(now) in (float, int) and math.isfinite(now):
            self._last_mono = now

    def put(self, frame, *, valid_until=None):
        if (frame.width < 1 or frame.height < 1 or frame.width > 1920 or frame.height > 1080
                or frame.stride < frame.width * 3 or frame.stride > 1920 * 3 + 256
                or len(frame.pixels) != frame.stride * frame.height):
            raise CameraAPIError("invalid_response")
        if valid_until is not None and (type(valid_until) not in (float, int)
                or not math.isfinite(valid_until) or valid_until <= 0):
            raise CameraAPIError('invalid_response')
        with self._lock:
            if not self._closed:
                self._frame = frame
                self._state = "live"
                self._valid_until = valid_until
                self._last_mono = None
                self._expire_if_due()

    def take(self):
        with self._lock:
            self._expire_if_due()
            frame, self._frame = self._frame, None
            return frame, self._state

    @property
    def state(self):
        with self._lock:
            self._expire_if_due()
            return self._state

    def invalidate(self):
        """Discard a broken decoder chain without reopening a stopped mailbox."""
        with self._lock:
            if not self._closed:
                self._expire_if_due()
                self._frame = None
                if self._state != 'expired':
                    self._state = 'connecting'

    def finish(self, state="closed"):
        with self._lock:
            self._closed = True
            self._frame = None
            self._valid_until = self._last_mono = None
            self._state = state


@dataclass(frozen=True)
class WHEPAnswer:
    resource_url: str = field(repr=False)
    sdp: str = field(repr=False)


class WHEPTransport:
    MAX_BYTES = 65536

    def __init__(self, relay_origin, connection_factory=HTTPSConnection):
        self.origin = https_origin(relay_origin)
        self._connection_factory = connection_factory
        self._context = ssl.create_default_context()

    def _request(self, method, url, token, body=None):
        connection = None
        resource = None
        try:
            if https_origin(url) != self.origin:
                raise CameraAPIError("invalid_response")
            parsed = urlsplit(url)
            connection = self._connection_factory(parsed.hostname, parsed.port or 443,
                                                  timeout=5, context=self._context)
            headers = {"Authorization": "Bearer " + _secret(token),
                       "Accept": "application/sdp", "Cache-Control": "no-store"}
            if body is not None:
                headers["Content-Type"] = "application/sdp"
            connection.request(method, parsed.path or "/", body=body, headers=headers)
            response = connection.getresponse()
            # http.client does not follow redirects; every 3xx fails closed.
            if response.status != (201 if method == "POST" else 204):
                raise CameraAPIError("unavailable")
            if method == "POST":
                location = response.getheader("Location")
                if not isinstance(location, str) or not location or len(location) > 2048:
                    raise CameraAPIError("invalid_response")
                # urljoin strips leading controls, so validate the literal first.
                if "\\" in location or any(ord(c) <= 32 or ord(c) == 127 for c in location):
                    raise CameraAPIError("invalid_response")
                candidate = urljoin(url, location)
                if https_origin(candidate) != self.origin:
                    raise CameraAPIError("invalid_response")
                resource = candidate
                if response.getheader("Content-Type", "").split(";")[0].strip().lower() != "application/sdp":
                    raise CameraAPIError("invalid_response")
            chunks, size, deadline = [], 0, time.monotonic() + 10
            while True:
                if time.monotonic() >= deadline:
                    raise CameraAPIError("unavailable")
                chunk = response.read1(min(4096, self.MAX_BYTES + 1 - size))
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
                if size > self.MAX_BYTES:
                    raise CameraAPIError("invalid_response")
            raw = b"".join(chunks)
            if method == "DELETE":
                if raw:
                    raise CameraAPIError("invalid_response")
                return None
            sdp = raw.decode("utf-8")
            if not sdp.startswith("v=0") or "m=video " not in sdp:
                raise CameraAPIError("invalid_response")
            return WHEPAnswer(resource, sdp)
        except CameraAPIError:
            if method == "POST" and resource is not None:
                connection.close()
                connection = None
                self.close(resource, token)
            raise
        except Exception:
            if method == "POST" and resource is not None:
                connection.close()
                connection = None
                self.close(resource, token)
            raise CameraAPIError("unavailable") from None
        finally:
            if connection is not None:
                connection.close()

    def exchange(self, grant, sdp, stopped):
        if stopped.is_set() or grant.expires_at <= time.time():
            raise CameraAPIError("cancelled")
        if not isinstance(sdp, str) or len(sdp.encode("utf-8")) > self.MAX_BYTES:
            raise CameraAPIError("invalid_response")
        answer = self._request("POST", grant.playback_url, grant.access_token, sdp.encode("utf-8"))
        if stopped.is_set() or grant.expires_at <= time.time():
            self.close(answer.resource_url, grant.access_token)
            raise CameraAPIError("cancelled")
        return answer

    def close(self, resource_url, token):
        try:
            self._request("DELETE", resource_url, token)
            return True
        except CameraAPIError:
            return False


def aiortc_runtime():
    """No imports of devices/MediaPlayer; no third-party SDP/ICE diagnostic logs."""
    for name in ("aiortc", "aioice"):
        logging.getLogger(name).setLevel(logging.CRITICAL)
    try:
        from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription
        return (lambda: RTCPeerConnection(RTCConfiguration(iceServers=[])),
                RTCSessionDescription)
    except ImportError:
        raise CameraAPIError("unavailable") from None


class CameraReceiver:
    def __init__(self, grant, relay_origin, transport=None, runtime=None):
        self._grant = grant
        self._transport = transport or WHEPTransport(relay_origin)
        self._runtime = runtime or aiortc_runtime
        self._stop = Event()
        self._thread = None
        self.frames = LatestFrame()
        self.failure_type = None
        self.failure_phase = None
        self._deadline = time.monotonic() + max(0, grant.expires_at - time.time())

    def start(self):
        if self._thread is not None:
            raise CameraAPIError("conflict")
        self._thread = Thread(target=self._run, name="hydrobox-camera-receiver", daemon=True)
        self._thread.start()

    def stop(self):
        self.frames.finish()
        self._stop.set()

    def wait_stopped(self):
        """Worker-only barrier; stopping the UI never joins on the Qt thread."""
        if self._thread is not None:
            self._thread.join()

    def _run(self):
        try:
            asyncio.run(self._receive())
        except Exception as error:
            self.failure_type = type(error).__name__
            self.failure_phase = "worker"
            self.frames.finish("closed" if self._stop.is_set() else "unavailable")
        finally:
            self._grant = None

    async def _receive(self):
        peer, resource, tracks = None, None, []
        terminal = "closed"
        grant = self._grant
        phase = "runtime"
        try:
            factory, description = self._runtime()
            peer = factory()
            peer.addTransceiver("video", direction="recvonly")
            failed = Event()

            async def consume(track):
                if track.kind != "video":
                    failed.set()
                    return
                try:
                    while not self._stop.is_set():
                        frame = await asyncio.wait_for(track.recv(), timeout=8)
                        if frame.width > 3840 or frame.height > 2160 or frame.width < 1 or frame.height < 1:
                            raise CameraAPIError("invalid_response")
                        # Bound Qt copies to 1080p; decode runs entirely off UI.
                        ratio = min(1, 1920 / frame.width, 1080 / frame.height)
                        rgb = frame.reformat(width=max(1, int(frame.width * ratio)),
                                             height=max(1, int(frame.height * ratio)), format="rgb24")
                        plane = rgb.planes[0]
                        self.frames.put(RGBFrame(rgb.width, rgb.height, plane.line_size, bytes(plane)))
                except Exception as error:
                    self.failure_type = type(error).__name__
                    self.failure_phase = "frame"
                    failed.set()

            @peer.on("track")
            def on_track(track):
                tracks.append(asyncio.create_task(consume(track)))

            phase = "offer"
            offer = await asyncio.wait_for(peer.createOffer(), 5)
            phase = "local_description"
            await asyncio.wait_for(peer.setLocalDescription(offer), 8)
            if self._stop.is_set():
                return
            # Do not cancel a POST executor future and lose its cleanup URL.
            # exchange() closes a valid late resource itself if stop/expiry wins.
            phase = "signaling"
            answer = await asyncio.to_thread(self._transport.exchange, grant,
                                             peer.localDescription.sdp, self._stop)
            resource = answer.resource_url
            if self._stop.is_set():
                return
            phase = "remote_description"
            await asyncio.wait_for(peer.setRemoteDescription(description(sdp=answer.sdp, type="answer")), 5)
            first_frame_deadline = time.monotonic() + 15
            while not self._stop.is_set():
                if time.monotonic() >= self._deadline:
                    terminal = "expired"
                    break
                if failed.is_set() or peer.connectionState in ("failed", "closed"):
                    terminal = "unavailable"
                    break
                # Track activity is read without consuming the UI mailbox.
                live = self.frames.state == "live"
                if not live and time.monotonic() >= first_frame_deadline:
                    terminal = "unavailable"
                    break
                await asyncio.sleep(0.05)
        except Exception as error:
            self.failure_type = type(error).__name__
            self.failure_phase = phase
            terminal = "closed" if self._stop.is_set() else "unavailable"
        finally:
            self.frames.finish(terminal)
            for task in tracks:
                task.cancel()
            if tracks:
                await asyncio.gather(*tracks, return_exceptions=True)
            if peer is not None:
                try:
                    await asyncio.wait_for(peer.close(), 3)
                except Exception:
                    pass
            if resource is not None:
                await asyncio.to_thread(self._transport.close, resource, grant.access_token)
