"""No physical media: synthetic SDP/frames and optional local peer codec tests."""
import asyncio
from email.message import Message
import importlib.util
import io
from pathlib import Path
import time
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch

from services.camera_api import CameraAPIError, CameraGrant
from services.camera_media import (CameraReceiver, LatestFrame, RGBFrame,
                                   WHEPAnswer, WHEPTransport, aiortc_runtime)


RELAY = "https://relay.example.invalid"
SDP = "v=0\r\nm=video 9 UDP/TLS/RTP/SAVPF 96\r\n"


def grant():
    return CameraGrant("11111111-2222-4333-8444-555555555555", "university-lab",
                       RELAY + "/whep/sites/university-lab/11111111-2222-4333-8444-555555555555",
                       "synthetic-media-token", time.time() + 60, "requested")


class Response(io.BytesIO):
    def __init__(self, body=SDP.encode(), status=201, location="/whep/resource/1", content="application/sdp"):
        super().__init__(body)
        self.status = status
        self.headers = {"Location": location, "Content-Type": content}

    def getheader(self, name, default=None):
        return self.headers.get(name, default)


class WHEPTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.factory = Mock(return_value=self.connection)
        self.connection.getresponse.return_value = Response()
        self.transport = WHEPTransport(RELAY, self.factory)

    def test_post_has_separate_media_bearer_and_confined_cleanup(self):
        answer = self.transport.exchange(grant(), SDP, Event())
        self.assertEqual(answer.resource_url, RELAY + "/whep/resource/1")
        call = self.connection.request.call_args
        self.assertEqual(call.args[0], "POST")
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer synthetic-media-token")
        self.assertNotIn("synthetic", call.args[1])
        self.assertNotIn("synthetic", repr(answer))
        self.connection.getresponse.return_value = Response(b"", 204)
        self.assertTrue(self.transport.close(answer.resource_url, grant().access_token))
        self.assertEqual(self.connection.request.call_args.args[0], "DELETE")
        self.assertEqual(self.connection.close.call_count, 2)

    def test_relative_location_resolves_to_relay_and_default_https_port(self):
        self.connection.getresponse.return_value = Response(location="resource/1")
        answer = self.transport.exchange(grant(), SDP, Event())
        self.assertTrue(answer.resource_url.startswith(RELAY + "/whep/sites/university-lab/"))
        self.assertTrue(self.factory.call_args.kwargs["context"].check_hostname)

    def test_adversarial_location_never_receives_a_delete_bearer(self):
        for location in ("http://relay.example.invalid/whep/1", "https://evil.invalid/session",
                         "//evil.invalid/session", "https://u:p@relay.example.invalid/a",
                         "/session?token=x", "/session#x", "\\evil.invalid\\a", "\n/evil", ""):
            with self.subTest(location=location), self.assertRaises(CameraAPIError):
                self.connection.getresponse.return_value = Response(location=location)
                self.transport.exchange(grant(), SDP, Event())
        self.assertTrue(all(c.args[0] == "POST" for c in self.connection.request.call_args_list))

    def test_delete_to_other_origin_is_blocked_before_any_request(self):
        self.assertFalse(self.transport.close("https://evil.invalid/a", "synthetic"))
        self.factory.assert_not_called()

    def test_redirect_status_is_never_followed(self):
        for status in (301, 302, 307, 308):
            with self.subTest(status=status), self.assertRaises(CameraAPIError):
                self.connection.getresponse.return_value = Response(status=status)
                self.transport.exchange(grant(), SDP, Event())
        self.assertEqual(self.factory.call_count, 4)

    def test_invalid_content_and_bounded_sdp_fail_closed(self):
        for response in (Response(content="text/html"), Response(body=b"bad SDP"),
                         Response(body=b"x" * 65537), Response(location=None)):
            with self.subTest(response=response), self.assertRaises(CameraAPIError):
                self.connection.getresponse.return_value = response
                self.transport.exchange(grant(), SDP, Event())

    def test_stop_before_post_and_expired_grant_send_nothing(self):
        stop = Event()
        stop.set()
        with self.assertRaises(CameraAPIError):
            self.transport.exchange(grant(), SDP, stop)
        with patch("services.camera_media.time.time", return_value=time.time() + 200):
            expired = grant()
        with patch("services.camera_media.time.time", return_value=expired.expires_at + 1):
            with self.assertRaises(CameraAPIError):
                self.transport.exchange(expired, SDP, Event())
        self.factory.assert_not_called()

    def test_stop_during_post_deletes_only_the_valid_late_resource(self):
        stop = Event()
        def response():
            if self.connection.request.call_args.args[0] == "POST":
                stop.set()
                return Response()
            return Response(b"", 204)
        self.connection.getresponse.side_effect = response
        with self.assertRaises(CameraAPIError):
            self.transport.exchange(grant(), SDP, stop)
        self.assertEqual([c.args[0] for c in self.connection.request.call_args_list], ["POST", "DELETE"])

    def test_malformed_sdp_closes_a_confined_resource_before_reporting_error(self):
        self.connection.getresponse.side_effect = [Response(b"invalid"), Response(b"", 204)]
        with self.assertRaises(CameraAPIError):
            self.transport.exchange(grant(), SDP, Event())
        self.assertEqual([c.args[0] for c in self.connection.request.call_args_list], ["POST", "DELETE"])

    def test_cleanup_failure_is_not_claimed_success_and_diagnostics_are_safe(self):
        self.connection.request.side_effect = RuntimeError("private url bearer sql")
        self.assertFalse(self.transport.close(RELAY + "/resource", "synthetic"))
        with self.assertRaises(CameraAPIError) as caught:
            self.transport.exchange(grant(), SDP, Event())
        self.assertNotIn("private", str(caught.exception))
        self.connection.close.assert_called()


class FrameTests(unittest.TestCase):
    def test_single_latest_frame_overwrites_and_drops_after_stop(self):
        mailbox = LatestFrame()
        for value in range(20):
            mailbox.put(RGBFrame(2, 2, 6, bytes([value]) * 12))
        frame, state = mailbox.take()
        self.assertEqual(state, "live")
        self.assertEqual(frame.pixels, bytes([19]) * 12)
        self.assertIsNone(mailbox.take()[0])
        mailbox.finish()
        mailbox.put(RGBFrame(2, 2, 6, b"x" * 12))
        self.assertEqual(mailbox.take(), (None, "closed"))

    def test_invalid_dimensions_stride_or_size_cannot_reach_qt(self):
        for frame in (RGBFrame(0, 2, 6, b""), RGBFrame(2000, 2, 6000, b""),
                      RGBFrame(2, 2, 5, b"x" * 10), RGBFrame(2, 2, 6, b"x" * 11)):
            with self.subTest(frame=frame), self.assertRaises(CameraAPIError):
                LatestFrame().put(frame)

    def test_successful_http_negotiation_without_frames_is_not_live(self):
        self.assertEqual(LatestFrame().state, "connecting")
        mailbox = LatestFrame()
        mailbox.finish("unavailable")
        self.assertEqual(mailbox.take(), (None, "unavailable"))

    def test_missing_runtime_is_an_explicit_unavailable_state(self):
        def fail():
            raise ImportError("missing codec private path")
        receiver = CameraReceiver(grant(), RELAY, runtime=fail)
        receiver.start()
        receiver._thread.join(3)
        self.assertFalse(receiver._thread.is_alive())
        self.assertEqual(receiver.frames.state, "unavailable")
        self.assertIsNone(receiver._grant)

    def test_worker_barrier_waits_for_receiver_cleanup_after_nonblocking_stop(self):
        entered, release, done = Event(), Event(), Event()
        def delayed_runtime():
            entered.set()
            if not release.wait(3):
                raise TimeoutError('synthetic worker gate')
            raise ImportError('synthetic missing codec')
        receiver = CameraReceiver(grant(), RELAY, runtime=delayed_runtime)
        receiver.start()
        waiter = Thread(target=lambda: (receiver.wait_stopped(), done.set()))
        try:
            self.assertTrue(entered.wait(2))
            receiver.stop()
            waiter.start()
            self.assertFalse(done.wait(0.05))
            self.assertEqual(receiver.frames.take(), (None, 'closed'))
        finally:
            release.set()
            receiver._thread.join(4)
            if waiter.ident is not None:
                waiter.join(4)
        self.assertTrue(done.is_set())
        self.assertIsNone(receiver._grant)

    def test_media_and_view_sources_never_open_local_capture_or_record_video(self):
        root = Path(__file__).resolve().parents[1]
        for relative in ("services/camera_media.py", "views/camera_controller.py"):
            source = (root / relative).read_text(encoding="utf-8")
            for forbidden in ("VideoCapture", "Picamera2", "MediaPlayer", "MediaRecorder", "/dev/video"):
                # A comment mentioning the absence is not an import/call.
                self.assertNotIn(forbidden + "(", source)
        self.assertNotIn("stun:", (root / "services/camera_media.py").read_text())


@unittest.skipUnless(importlib.util.find_spec("aiortc"), "Optional media runtime not installed")
class NativeCodecTests(unittest.TestCase):
    def _exercise(self, mime):
        from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription, RTCRtpReceiver, VideoStreamTrack
        from av import VideoFrame
        context = {}
        class SyntheticVideo(VideoStreamTrack):
            async def recv(self):
                pts, base = await self.next_timestamp()
                frame = VideoFrame(64, 48, "yuv420p")
                for plane in frame.planes:
                    plane.update(bytes([128]) * plane.buffer_size)
                frame.pts, frame.time_base = pts, base
                return frame
        def runtime():
            loop = asyncio.get_running_loop()
            context["loop"] = loop
            def factory():
                return RTCPeerConnection(RTCConfiguration(iceServers=[]))
            return factory, RTCSessionDescription
        async def answer(sdp):
            server = context["server"] = RTCPeerConnection(RTCConfiguration(iceServers=[]))
            server.addTrack(SyntheticVideo())
            await server.setRemoteDescription(RTCSessionDescription(sdp=sdp, type="offer"))
            codecs = [c for c in RTCRtpReceiver.getCapabilities("video").codecs if c.mimeType == mime]
            server.getTransceivers()[0].setCodecPreferences(codecs)
            await server.setLocalDescription(await server.createAnswer())
            return WHEPAnswer(RELAY + "/synthetic/resource", server.localDescription.sdp)
        class LocalTransport:
            def exchange(self, grant, sdp, stopped):
                return asyncio.run_coroutine_threadsafe(answer(sdp), context["loop"]).result(10)
            def close(self, *args):
                asyncio.run_coroutine_threadsafe(context["server"].close(), context["loop"]).result(5)
                return True
        receiver = CameraReceiver(grant(), RELAY, transport=LocalTransport(), runtime=runtime)
        # Force only loopback in the fixture: no LAN discovery, external STUN,
        # or dependence on container network interfaces. Production is untouched.
        addresses = patch("aioice.ice.get_host_addresses", return_value=["127.0.0.1"])
        addresses.start()
        receiver.start()
        frame = None
        try:
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                frame, state = receiver.frames.take()
                if frame is not None or state == "unavailable":
                    break
                time.sleep(0.05)
            self.assertIsNotNone(frame, "No synthetic decoded frame for " + mime + ": "
                                 + str(receiver.failure_phase) + "/" + str(receiver.failure_type))
            self.assertEqual((frame.width, frame.height), (64, 48))
            self.assertEqual(state, "live")
        finally:
            receiver.stop()
            receiver._thread.join(8)
            addresses.stop()
        self.assertFalse(receiver._thread.is_alive())
        self.assertIsNone(receiver._grant)
        self.assertEqual(receiver.frames.take(), (None, "closed"))

    def test_real_vp8_decoder_receives_only_synthetic_local_video(self):
        self._exercise("video/VP8")

    def test_real_h264_decoder_receives_only_synthetic_local_video(self):
        self._exercise("video/H264")


if __name__ == "__main__":
    unittest.main()
