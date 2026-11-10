"""Main/Home native playback, independent cleanup and explicit recovery choice."""
from threading import Event
from time import monotonic
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QCoreApplication, QEvent
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication

from services.camera_media import LatestFrame, RGBFrame
from services.api_local_camera import APILocalCameraPlayback
from tests import test_api_application as applications
from tests.test_api_local_camera import NATIVE, LOCAL
from tests.test_local_read_ui import Client
from views.api_local_camera import APILocalCameraController


class Receiver:
    def __init__(self, now, admission):
        self.admission = admission
        self.frames = LatestFrame(monotonic=now, expiry_margin=.1)
        self.alive = False
        self.gate = Event()
        self.gate.set()
        self.join_entered = Event()

    def start(self):
        self.alive = True

    def stop(self):
        self.alive = False
        self.frames.finish()

    def wait_stopped(self):
        self.join_entered.set()
        if not self.gate.wait(4):
            raise AssertionError('test did not release receiver cleanup')


class NativeHomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.now = 10.
        self.receivers = []
        self.helper = applications.APIApplicationTests()
        self.helper.app = self.app
        self.helper.setUp()
        def factory(admission, config):
            self.assertEqual(config, NATIVE)
            receiver = Receiver(lambda: self.now, admission)
            self.receivers.append(receiver)
            return receiver
        self.patch = patch('views.api_local_camera.create_native_receiver', side_effect=factory)
        self.patch.start()
        self._cleaned = False
        self.addCleanup(self.cleanup)
        self.local_client = Client()
        self.root = self.helper.root(local_config=LOCAL, local_camera_config=NATIVE,
            local_client_factory=lambda _: self.local_client)
        self.helper.login(self.root)
        self.controller = self.root.home.summary_widget.camera_controller
        self.controller._now = lambda: self.now
        self.helper.wait(lambda: self.controller.receiver is not None)

    def tearDown(self):
        self.cleanup()

    def cleanup(self):
        if self._cleaned:
            return
        self._cleaned = True
        for receiver in self.receivers:
            receiver.gate.set()
        try:
            self.helper.tearDown()
        finally:
            self.patch.stop()

    def paint(self):
        receiver = self.controller.receiver
        receiver.frames.put(RGBFrame(2, 2, 6, b'x'*12), valid_until=self.now+1)
        self.controller.poll()
        return receiver

    def test_home_selects_native_on_same_session_without_another_password_or_capture(self):
        self.assertIsInstance(self.root.ports.camera, APILocalCameraPlayback)
        self.assertIs(self.root.ports.camera.session, self.root.session)
        self.assertIsInstance(self.controller, APILocalCameraController)
        self.paint()
        self.assertIsNotNone(self.controller._pixmap)
        self.assertEqual(self.local_client.calls, [])
        calls = self.helper.transport.request.call_args_list
        self.assertEqual(sum(c.args[1].endswith('/auth/token') for c in calls), 1)

    def test_expired_rgb_is_cleared_without_a_new_frame_and_can_resume(self):
        receiver = self.paint()
        self.now += .901
        self.controller.poll()
        self.assertIsNone(self.controller._pixmap)
        self.assertIs(self.controller.receiver, receiver)
        receiver.frames.put(RGBFrame(2, 2, 6, b'y'*12), valid_until=self.now+1)
        self.controller.poll()
        self.assertIsNotNone(self.controller._pixmap)

    def test_expiry_during_scaling_cannot_paint_the_old_rgb(self):
        receiver = self.controller.receiver
        receiver.frames.put(RGBFrame(2, 2, 6, b'x'*12), valid_until=self.now+1)
        scaled = QPixmap(2, 2)
        def expire(*_):
            self.now += 1
            return scaled
        with patch('views.api_local_camera.QPixmap') as pixmap:
            pixmap.fromImage.return_value.scaled.side_effect = expire
            self.controller.poll()
        self.assertIsNone(self.controller._pixmap)
        label = self.root.home.summary_widget.camera_label
        self.assertTrue(label.pixmap() is None or label.pixmap().isNull())

    def test_api_failure_offers_recovery_but_never_changes_identity_automatically(self):
        self.paint().frames.finish('unavailable')
        self.controller.poll()
        self.helper.wait(lambda: not self.controller.busy)
        self.assertEqual(self.root.phase, 'active')
        self.assertIsNone(self.root.local_controller)
        self.assertTrue(self.controller.recovery_available)
        self.assertFalse(self.root.home.summary_widget.camera_recovery_button.isHidden())

    def test_new_stream_recovers_same_human_session_without_login_replay(self):
        previous = len(self.receivers)
        self.paint().frames.finish('unavailable')
        self.controller.poll()
        self.helper.wait(lambda: not self.controller.busy)
        self.now += 2.1
        self.controller.poll()
        self.helper.wait(lambda: len(self.receivers) == previous+1 and self.controller.receiver is self.receivers[-1])
        self.paint()
        self.assertEqual(self.root.phase, 'active')
        self.assertEqual(self.local_client.calls, [])

    def test_explicit_recovery_waits_native_cleanup_before_prompt_and_does_not_reuse_password(self):
        receiver = self.paint()
        receiver.gate.clear()
        self.assertTrue(self.root.request_local_recovery())
        self.helper.wait(receiver.join_entered.is_set)
        self.assertIsNone(self.root.local_controller)
        self.assertEqual(self.root.phase, 'draining')
        receiver.gate.set()
        self.helper.wait(lambda: self.root.phase == 'local_read')
        self.assertEqual(self.root.local_dialog.password.text(), '')
        self.assertEqual(self.local_client.calls, [])

    def test_logout_immediately_clears_its_view_and_waits_worker_without_safe_off(self):
        receiver = self.paint()
        receiver.gate.clear()
        self.root.request_logout()
        self.assertIsNone(self.controller._pixmap)
        self.helper.wait(receiver.join_entered.is_set)
        self.assertEqual(self.root.phase, 'draining')
        receiver.gate.set()
        self.helper.wait(lambda: self.root.phase == 'login')
        self.helper.safe_off.assert_not_called()
