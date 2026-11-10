"""Synthetic access units/frames only; no camera, relay, credentials or Qt."""

from datetime import datetime, timedelta, timezone
from fractions import Fraction
import ast
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from threading import Event, Thread
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from services.camera_api import CameraAPIError
from services.camera_local_decoder import LocalH264Decoder, MAX_AU_BYTES, _nal_types
from services.camera_media import RGBFrame


NOW = datetime(2026, 11, 8, tzinfo=timezone.utc)
SPS = b'\x00\x00\x00\x01\x67synthetic'
PPS = b'\x00\x00\x01\x68synthetic'
IDR = SPS + PPS + b'\x00\x00\x01\x65synthetic'
P_FRAME = b'\x00\x00\x01\x41synthetic'
RGB = RGBFrame(2, 2, 6, b'x' * 12)


class LocalDecoderTests(unittest.TestCase):
    def setUp(self):
        self.time = SimpleNamespace(utc=NOW, monotonic=0)
        self.backend = SimpleNamespace(decode=Mock(return_value=RGB))
        self.factory = Mock(return_value=self.backend)
        self.decoder = LocalH264Decoder(backend_factory=self.factory,
            now_utc=lambda: self.time.utc, monotonic=lambda: self.time.monotonic)
        self.addCleanup(self.decoder.request_stop)

    def feed(self, sequence=0, payload=IDR, captured_at=NOW):
        return self.decoder.feed(sequence, captured_at, payload)

    def test_construction_and_delta_frames_do_not_load_codec_or_claim_live(self):
        self.factory.assert_not_called()
        self.feed(payload=P_FRAME)
        self.feed(1, payload=SPS + P_FRAME)
        self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))
        self.assertTrue(self.decoder.waiting_for_keyframe)
        self.factory.assert_not_called()

    def test_expired_local_permission_never_loads_codec_or_claims_live(self):
        self.time.monotonic = 1
        self.decoder.feed(0, NOW, IDR, valid_until=1)
        self.factory.assert_not_called()
        self.assertNotEqual(self.decoder.frames.state, 'live')

    def test_codec_factory_cannot_consume_permission_then_start_native_decode(self):
        def factory():
            self.time.monotonic = 1
            return self.backend
        self.factory.side_effect = factory
        self.decoder.feed(0, NOW, IDR, valid_until=1)
        self.backend.decode.assert_not_called()
        self.assertIsNone(self.decoder.frames.take()[0])

    def test_decode_crossing_permission_deadline_cannot_deliver_rgb(self):
        def decode(_):
            self.time.monotonic = 1
            return RGB
        self.backend.decode.side_effect = decode
        self.decoder.feed(0, NOW, IDR, valid_until=1)
        self.assertIsNone(self.decoder.frames.take()[0])

    def test_local_permission_longer_than_one_second_is_invalid(self):
        with self.assertRaises(CameraAPIError):
            self.decoder.feed(0, NOW, IDR, valid_until=1.001)
        self.factory.assert_not_called()

    def test_displayed_rgb_expires_while_next_native_decode_is_still_blocked(self):
        entered, release, errors = Event(), Event(), []
        def decode(_):
            if self.backend.decode.call_count == 2:
                entered.set()
                if not release.wait(3):
                    raise RuntimeError('fixture did not release decoder')
            return RGB
        self.backend.decode.side_effect = decode
        def run():
            try:
                self.decoder.feed(0, NOW, IDR, valid_until=1)
                self.decoder.feed(1, NOW, P_FRAME, valid_until=1)
            except BaseException as error:
                errors.append(error)
            finally:
                self.decoder.close()
        worker = Thread(target=run)
        worker.start()
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(self.decoder.frames.take(), (RGB, 'live'))
            self.time.monotonic = 1
            self.assertEqual(self.decoder.frames.take(), (None, 'expired'))
            self.assertTrue(worker.is_alive())  # expiry needs no progress from native code
        finally:
            release.set()
            worker.join(3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors, [])
        self.assertIsNone(self.decoder.frames.take()[0])

    def test_complete_idr_then_delta_overwrite_the_existing_latest_frame(self):
        self.assertIsNone(self.feed())
        next_frame = RGBFrame(2, 2, 6, b'y' * 12)
        self.backend.decode.return_value = next_frame
        self.feed(1, P_FRAME)
        self.assertEqual(self.decoder.frames.take(), (next_frame, 'live'))
        self.assertFalse(self.decoder.waiting_for_keyframe)
        self.assertEqual(self.factory.call_count, 1)

    def test_sequence_gap_discards_reference_chain_and_waits_for_sps_pps_idr(self):
        self.feed()
        self.feed(2, P_FRAME)
        self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))
        self.assertTrue(self.decoder.waiting_for_keyframe)
        self.assertEqual(self.backend.decode.call_count, 1)
        self.feed(3, IDR)
        self.assertEqual(self.factory.call_count, 2)
        self.assertEqual(self.decoder.frames.take(), (RGB, 'live'))

    def test_independent_gap_replacement_preserves_only_old_rgb_deadline_during_decode(self):
        self.decoder.feed(0, NOW, IDR, valid_until=.7)
        def decode(_payload):
            self.assertEqual(self.decoder.frames.state, 'live')
            self.assertEqual(self.decoder.frames._valid_until, .7)
            return RGB
        self.backend.decode.side_effect = decode
        self.time.monotonic = .1
        self.time.utc = NOW+timedelta(milliseconds=100)
        self.decoder.feed(3, NOW+timedelta(milliseconds=100), IDR, valid_until=.9)
        self.assertEqual(self.decoder.frames.take(), (RGB, 'live'))
        self.assertEqual(self.decoder.frames._valid_until, .9)

    def test_preserved_rgb_expires_at_old_deadline_and_bad_idr_clears_it(self):
        self.decoder.feed(0, NOW, IDR, valid_until=.7)
        def decode(_payload):
            self.time.monotonic = .71
            self.assertEqual(self.decoder.frames.take(), (None, 'expired'))
            raise CameraAPIError('invalid_response')
        self.backend.decode.side_effect = decode
        self.time.monotonic = .1
        self.time.utc = NOW+timedelta(milliseconds=100)
        self.decoder.feed(3, NOW+timedelta(milliseconds=100), IDR, valid_until=.9)
        self.assertIsNone(self.decoder.frames.take()[0])
        self.assertTrue(self.decoder.waiting_for_keyframe)

    def test_duplicates_and_older_packets_cannot_feed_or_rewind_context(self):
        self.feed(10)
        self.feed(10, P_FRAME)
        self.feed(0, IDR)
        self.assertEqual(self.backend.decode.call_count, 1)
        self.feed(11, P_FRAME)
        self.assertEqual(self.factory.call_count, 1)
        self.assertEqual(self.backend.decode.call_count, 2)

    def test_capture_drop_before_sequence_assignment_also_invalidates_references(self):
        self.feed()
        self.time.utc += timedelta(milliseconds=100)
        self.feed(1, P_FRAME, self.time.utc)
        self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))
        self.assertEqual(self.backend.decode.call_count, 1)
        self.time.utc += timedelta(milliseconds=33)
        self.feed(2, IDR, self.time.utc)
        self.assertEqual(self.decoder.frames.take(), (RGB, 'live'))
        self.assertEqual(self.factory.call_count, 2)

    def test_missing_codec_is_optional_until_accepted_keyframe_and_sanitized(self):
        with patch.dict(sys.modules, {'av': None}):
            decoder = LocalH264Decoder(now_utc=lambda: NOW)
            decoder.feed(0, NOW, P_FRAME)
            with self.assertRaises(CameraAPIError) as raised:
                decoder.feed(1, NOW, IDR)
            self.assertEqual(raised.exception.code, 'unavailable')
            self.assertEqual(decoder.frames.take(), (None, 'connecting'))
            decoder.close()

    def test_invalid_metadata_never_reaches_codec_and_invalidates_old_image(self):
        self.feed()
        invalid = ((True, NOW, IDR), (-1, NOW, IDR), ('1', NOW, IDR),
            (1, NOW.replace(tzinfo=None), IDR), (1, None, IDR),
            (1, NOW, b''), (1, NOW, bytearray(IDR)), (1, NOW, b'x' * (MAX_AU_BYTES + 1)))
        for sequence, stamp, data in invalid:
            with self.subTest(sequence=sequence, stamp=stamp, length=len(data)), self.assertRaises(CameraAPIError):
                self.decoder.feed(sequence, stamp, data)
        self.assertEqual(self.backend.decode.call_count, 1)
        self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))

    def test_annex_b_header_validation_is_bounded_and_rejects_multiple_access_unit_delimiters(self):
        self.assertEqual(_nal_types(IDR), (7, 8, 5))
        for value in (b'private text' + IDR, b'\x00\x00\x01\xe5bad',
            b'\x00\x00\x01\x65', b'\x00\x00\x01\x02bad', SPS + PPS,
            b'\x00\x00\x01\x09aud' * 2 + IDR, P_FRAME * 65):
            with self.subTest(length=len(value)), self.assertRaises(CameraAPIError):
                _nal_types(value)
        self.feed()
        self.feed(1, b'private text' + IDR)
        self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))

    def test_stale_and_future_frames_do_not_decode_or_reuse_reference_chain(self):
        self.feed()
        for stamp in (NOW - timedelta(seconds=2.001), NOW + timedelta(seconds=.001)):
            self.feed(1, P_FRAME, stamp)
        self.assertEqual(self.backend.decode.call_count, 1)
        self.assertTrue(self.decoder.waiting_for_keyframe)
        self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))

    def test_clock_rollback_during_decode_cannot_rejuvenate_an_expired_frame(self):
        def decode(data):
            self.time.monotonic += .2
            self.time.utc -= timedelta(seconds=1)
            return RGB
        self.backend.decode.side_effect = decode
        self.feed(captured_at=NOW - timedelta(seconds=1.9))
        self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))
        self.assertTrue(self.decoder.waiting_for_keyframe)

    def test_slow_codec_creation_is_included_in_monotonic_age_budget(self):
        def factory():
            self.time.monotonic = 3
            return self.backend
        self.factory.side_effect = factory
        self.feed()
        self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))

    def test_corruption_and_invalid_rgb_reset_without_returning_raw_codec_details(self):
        self.backend.decode.side_effect = CameraAPIError('invalid_response')
        self.feed()
        self.assertTrue(self.decoder.waiting_for_keyframe)
        self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))
        self.backend.decode.side_effect = None
        for frame in (RGBFrame(1281, 1, 3843, b''), RGBFrame(1, 721, 3, b''),
                      RGBFrame(2, 2, 5, b'x' * 10), RGBFrame(2, 2, 6, bytearray(12)), object()):
            self.backend.decode.return_value = frame
            self.feed(self.decoder._last_sequence + 1)
            self.assertTrue(self.decoder.waiting_for_keyframe)
            self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))

    def test_no_decoded_frame_is_not_live_and_local_bug_is_not_hidden_as_packet_loss(self):
        self.backend.decode.return_value = None
        self.feed()
        self.assertEqual(self.decoder.frames.take(), (None, 'connecting'))
        self.backend.decode.side_effect = RuntimeError('synthetic adapter bug')
        with self.assertRaises(RuntimeError):
            self.feed(1, P_FRAME)
        self.assertTrue(self.decoder.waiting_for_keyframe)

    def test_stop_and_close_do_not_flush_decoder_or_allow_reuse(self):
        self.feed()
        self.decoder.request_stop()
        self.assertEqual(self.decoder.frames.take(), (None, 'closed'))
        self.feed(1, IDR)
        self.decoder.close()
        self.decoder.close()
        self.assertEqual(self.backend.decode.call_count, 1)
        self.assertEqual(self.decoder.frames.take(), (None, 'closed'))

    def test_nonblocking_stop_prevents_publication_after_a_native_call_finishes(self):
        entered, release = Event(), Event()
        errors = []
        def decode(data):
            entered.set()
            release.wait(2)
            return RGB
        self.backend.decode.side_effect = decode
        def work():
            try:
                self.feed()
                self.decoder.close()
            except BaseException as error:
                errors.append(error)
        worker = Thread(target=work)
        worker.start()
        try:
            self.assertTrue(entered.wait(1))
            with self.assertRaises(CameraAPIError) as raised:
                self.feed(1, IDR)
            self.assertEqual(raised.exception.code, 'conflict')
            self.decoder.request_stop()
            self.assertEqual(self.decoder.frames.take(), (None, 'closed'))
            self.assertTrue(worker.is_alive())
        finally:
            release.set()
            worker.join(3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(self.decoder.frames.take(), (None, 'closed'))

    def test_invalidation_never_reopens_a_stopped_mailbox_and_import_has_no_codec_side_effect(self):
        self.feed()
        self.decoder.request_stop()
        self.decoder.frames.invalidate()
        self.assertEqual(self.decoder.frames.take(), (None, 'closed'))
        result = subprocess.run([sys.executable, '-c',
            'import sys, threading; import services.camera_media; '
            'before={m for m in sys.modules if m.startswith("PyQt5")}; '
            'threads=threading.active_count(); import services.camera_local_decoder; '
            'assert "av" not in sys.modules; '
            'assert {m for m in sys.modules if m.startswith("PyQt5")} == before; '
            'assert threading.active_count() == threads'], cwd=Path(__file__).parents[1],
            capture_output=True, timeout=5, check=False)
        self.assertEqual(result.returncode, 0, result.stderr.decode('utf-8', errors='replace'))


@unittest.skipUnless(importlib.util.find_spec('av'), 'Optional PyAV media runtime not installed')
class NativeLocalDecoderTests(unittest.TestCase):
    def test_actual_gstreamer_120_fixture_has_independent_frames_after_source_or_viewer_loss(self):
        root = Path(__file__).parents[1]
        fixture = json.loads((root / 'tests/fixtures/camera_local_h264.json').read_text(encoding='ascii'))
        self.assertEqual(fixture['schema'], 'hydrobox.test.h264/1')
        self.assertEqual(fixture['gst_version'][:2], [1, 20])
        tree = ast.parse((root / 'edge/src/hydrobox_edge/camera/gstreamer_capture.py').read_text())
        pipeline = next(ast.literal_eval(item.value) for item in tree.body if isinstance(item, ast.Assign)
                        and any(isinstance(target, ast.Name) and target.id == 'PIPELINE' for target in item.targets))
        self.assertEqual(fixture['pipeline_sha256'], hashlib.sha256(pipeline.encode('ascii')).hexdigest())
        for source_loss in (False, True):
            current = [NOW]
            decoder = LocalH264Decoder(now_utc=lambda: current[0])
            accepted = 0
            try:
                for item in fixture['frames']:
                    if item['sequence'] % 5 in (2, 3):
                        continue  # Bounded appsink or viewer overwrites two AUs.
                    captured = NOW + timedelta(microseconds=item['offset_ns'] / 1000)
                    current[0] = captured
                    sequence = accepted if source_loss else item['sequence']
                    payload = base64.b64decode(item['payload'], validate=True)
                    kinds = _nal_types(payload)
                    with self.subTest(source_loss=source_loss, sequence=sequence):
                        self.assertIn(5, kinds)
                        self.assertTrue({7, 8}.issubset(kinds[:kinds.index(5)]))
                        decoder.feed(sequence, captured, payload)
                        frame, state = decoder.frames.take()
                        self.assertEqual(state, 'live')
                        self.assertIsNotNone(frame)
                        self.assertEqual((frame.width, frame.height), (1280, 720))
                    accepted += 1
                self.assertGreater(accepted, 10)
            finally:
                decoder.close()

    def encode(self, width=1280, height=720, count=5):
        import av
        encoder = av.CodecContext.create('libx264', 'w')
        encoder.width, encoder.height, encoder.pix_fmt = width, height, 'yuv420p'
        encoder.time_base, encoder.framerate = Fraction(1, 30), Fraction(30)
        encoder.options = {'preset': 'ultrafast', 'tune': 'zerolatency', 'profile': 'baseline',
            'x264-params': 'keyint=3:min-keyint=3:scenecut=0:repeat-headers=1:annexb=1:aud=1'}
        packets = []
        for index in range(count):
            frame = av.VideoFrame(width, height, 'yuv420p')
            for plane in frame.planes:
                plane.update(bytes([64 + index]) * plane.buffer_size)
            frame.pts = index
            packets.extend(bytes(packet) for packet in encoder.encode(frame))
        packets.extend(bytes(packet) for packet in encoder.encode(None))
        self.assertEqual(len(packets), count)
        return packets

    def test_actual_720p_annex_b_decoder_yields_rgb_with_padded_stride(self):
        decoder = LocalH264Decoder(now_utc=lambda: NOW)
        try:
            for index, packet in enumerate(self.encode()):
                decoder.feed(index, NOW, packet)
                frame, status = decoder.frames.take()
                self.assertEqual(status, 'live')
                self.assertEqual((frame.width, frame.height), (1280, 720))
                self.assertEqual(len(frame.pixels), frame.stride * 720)
                self.assertGreaterEqual(frame.stride, 3840)
        finally:
            decoder.close()

    def test_actual_gap_and_corruption_need_new_idr_and_closing_preserves_no_image(self):
        packets = self.encode(count=7)
        decoder = LocalH264Decoder(now_utc=lambda: NOW)
        try:
            decoder.feed(0, NOW, packets[0])
            self.assertIsNotNone(decoder.frames.take()[0])
            decoder.feed(2, NOW, packets[2])
            self.assertEqual(decoder.frames.take(), (None, 'connecting'))
            decoder.feed(3, NOW, packets[3])
            self.assertIsNotNone(decoder.frames.take()[0])
            decoder.feed(4, NOW, SPS + PPS + b'\x00\x00\x01\x65corrupt')
            self.assertEqual(decoder.frames.take(), (None, 'connecting'))
            decoder.feed(5, NOW, packets[5])
            self.assertEqual(decoder.frames.take(), (None, 'connecting'))
            decoder.feed(6, NOW, packets[6])
            self.assertEqual(decoder.frames.take()[1], 'live')
        finally:
            decoder.close()
        self.assertEqual(decoder.frames.take(), (None, 'closed'))

    def test_native_pixel_limit_rejects_input_larger_than_local_profile_without_scaling(self):
        decoder = LocalH264Decoder(now_utc=lambda: NOW)
        try:
            decoder.feed(0, NOW, self.encode(1920, 1080, 1)[0])
            self.assertEqual(decoder.frames.take(), (None, 'connecting'))
            self.assertTrue(decoder.waiting_for_keyframe)
        finally:
            decoder.close()
