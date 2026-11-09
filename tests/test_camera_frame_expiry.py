"""Per-RGB monotonic permission; no socket, device, codec or GUI needed."""
import unittest
from unittest.mock import Mock

from services.camera_api import CameraAPIError
from services.camera_media import LatestFrame, RGBFrame


RGB = RGBFrame(2, 2, 6, b'x'*12)


class CameraFrameExpiryTests(unittest.TestCase):
    def setUp(self):
        self.now = 10.
        self.frames = LatestFrame(monotonic=lambda: self.now)

    def test_copied_frame_expires_even_after_take_and_without_any_new_worker_call(self):
        self.frames.put(RGB, valid_until=11.)
        self.assertEqual(self.frames.take(), (RGB, 'live'))
        self.now = 10.999
        self.assertEqual(self.frames.state, 'live')
        self.now = 11.
        self.assertEqual(self.frames.state, 'expired')
        self.assertEqual(self.frames.take(), (None, 'expired'))

    def test_optional_display_margin_retires_early_and_cannot_extend_the_original_deadline(self):
        frames = LatestFrame(monotonic=lambda: self.now, expiry_margin=.1)
        frames.put(RGB, valid_until=11.)
        self.assertEqual(frames.take(), (RGB, 'live'))
        self.now = 10.901
        self.assertEqual(frames.take(), (None, 'expired'))
        for margin in (True, -.1, .101, float('inf'), float('nan'), '0'):
            with self.subTest(margin=margin), self.assertRaises(CameraAPIError):
                LatestFrame(expiry_margin=margin)

    def test_late_native_put_cannot_rejuvenate_an_expired_frame(self):
        self.now = 11.
        self.frames.put(RGB, valid_until=11.)
        self.assertEqual(self.frames.take(), (None, 'expired'))

    def test_only_a_new_rgb_can_replace_the_old_frame_deadline(self):
        self.frames.put(RGB, valid_until=11.)
        self.frames.take()
        self.now = 11.
        self.assertEqual(self.frames.state, 'expired')
        self.frames.put(RGB, valid_until=11.5)
        self.assertEqual(self.frames.take(), (RGB, 'live'))
        self.now = 11.5
        self.assertEqual(self.frames.state, 'expired')

    def test_decoder_invalidation_does_not_erase_an_expired_permission(self):
        self.frames.put(RGB, valid_until=11.)
        self.now = 11.
        self.frames.invalidate()
        self.assertEqual(self.frames.take(), (None, 'expired'))

    def test_monotonic_regression_cannot_restore_the_previous_rgb(self):
        self.frames.put(RGB, valid_until=11.)
        self.now = 10.5
        self.assertEqual(self.frames.state, 'live')
        self.now = 10.4
        self.assertEqual(self.frames.take(), (None, 'expired'))
        self.now = 10.6
        self.assertEqual(self.frames.state, 'expired')

    def test_remote_frames_without_local_deadline_keep_original_behavior(self):
        clock = Mock(side_effect=AssertionError('must not use local expiry for WHEP'))
        frames = LatestFrame(monotonic=clock)
        frames.put(RGB)
        self.assertEqual(frames.take(), (RGB, 'live'))
        self.assertEqual(frames.state, 'live')
        clock.assert_not_called()

    def test_invalid_deadline_types_are_rejected_and_close_blocks_late_rgb(self):
        for value in (True, '11', 0, -1, float('inf'), float('nan')):
            with self.subTest(deadline=value), self.assertRaises(CameraAPIError):
                self.frames.put(RGB, valid_until=value)
        self.frames.finish()
        self.frames.put(RGB, valid_until=11.)
        self.assertEqual(self.frames.take(), (None, 'closed'))
