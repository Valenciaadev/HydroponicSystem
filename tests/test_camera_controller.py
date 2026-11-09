"""Qt lifecycle with synthetic accounts/grants/frames; no API or physical media."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from threading import Event, get_ident
import time
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QSize, Qt, QThreadPool, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from config.camera_api import CameraAPIConfig
from services.camera_api import CameraAPIError, CameraGrant, CameraPrincipal, TokenPair
from services.camera_media import LatestFrame, RGBFrame
from services.camera_session import CameraSession
from views.camera_controller import CameraController, CameraLoginDialog


CONFIG = CameraAPIConfig("https://api.example.invalid/api/v1", "university-lab",
                         "https://relay.example.invalid")


class Receiver:
    def __init__(self, *args):
        self.frames = LatestFrame()
        self.started = self.stopped = False

    def start(self):
        self.started = True

    def stop(self):
        self.stopped = True
        self.frames.finish()


class CameraControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.summary = QWidget()
        self.summary.camera_label = QLabel("Cámara remota\n\nSin sesión segura activa.")
        self.summary.camera_label.setSizePolicy(13, 13)
        layout = QVBoxLayout(self.summary)
        layout.addWidget(self.summary.camera_label)
        self.summary.resize(420, 280)
        self.summary.show()
        self.api = Mock()
        self.api.issue.return_value = TokenPair("synthetic-access", 1900, "synthetic-refresh", 10000)
        self.api.principal.return_value = CameraPrincipal("aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
            "Different API User", "api@example.invalid", "operator", ("university-lab",),
            ("profile:read", "camera:read"))
        self.api.create.return_value = CameraGrant("11111111-2222-4333-8444-555555555555",
            "university-lab", "https://relay.example.invalid/whep/synthetic", "synthetic-media", 1300, "requested")
        self.now = 1000
        self.session = CameraSession(self.api, clock=lambda: self.now)
        self.controller = CameraController(self.summary, CONFIG, self.session, Receiver)

    def tearDown(self):
        self.controller.stop()
        self.wait(lambda: not self.controller.busy)
        self.summary.close()
        self.summary.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def wait(self, predicate, seconds=3):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertTrue(predicate())

    def login(self):
        dialog = CameraLoginDialog(self.controller, self.summary)
        dialog.email.setText("api@example.invalid")
        dialog.password.setText("synthetic-password")
        self.controller.submit_login(dialog)
        self.assertEqual(dialog.password.text(), "")
        self.wait(lambda: not self.controller._reader.running)
        return dialog

    def test_successful_login_shows_separate_identity_but_not_fake_live(self):
        main_thread, construction = get_ident(), []
        def factory(*args):
            construction.append(get_ident())
            return Receiver(*args)
        self.controller._receiver_factory = factory
        dialog = self.login()
        self.assertNotEqual(construction[0], main_thread)
        self.assertEqual(dialog.result(), dialog.Accepted)
        self.assertIn("api@example.invalid", self.controller.identity_text)
        self.assertIn("Esperando vídeo", self.summary.camera_label.text())
        self.assertTrue(self.controller.receiver.started)
        self.assertIsNone(self.summary.camera_label.pixmap())
        dialog.deleteLater()

    def test_one_receiver_paints_preview_and_fullscreen_without_layout_growth(self):
        dialog = self.login()
        fullscreen = QLabel()
        fullscreen.resize(800, 500)
        self.controller.attach_preview(fullscreen)
        size = self.summary.size()
        self.controller.receiver.frames.put(RGBFrame(2, 2, 6, b"\xff" * 12))
        self.controller.poll()
        self.assertFalse(self.summary.camera_label.pixmap().isNull())
        self.assertFalse(fullscreen.pixmap().isNull())
        self.app.processEvents()
        self.assertEqual(self.summary.size(), size)
        receiver = self.controller.receiver
        self.controller.detach_preview()
        self.assertIs(self.controller.receiver, receiver)
        dialog.deleteLater()
        fullscreen.deleteLater()

    def test_expiry_removes_frame_and_tokens_before_background_cleanup(self):
        dialog = self.login()
        receiver = self.controller.receiver
        receiver.frames.put(RGBFrame(2, 2, 6, b"\xff" * 12))
        self.controller.poll()
        self.now = 1300
        self.controller.poll()
        self.assertTrue(receiver.stopped)
        self.assertIsNone(self.controller.receiver)
        self.assertIsNone(self.session.principal)
        self.assertIn("expiró", self.controller.message)
        pixmap = self.summary.camera_label.pixmap()
        self.assertTrue(pixmap is None or pixmap.isNull())
        dialog.deleteLater()

    def test_stop_drops_queued_frames_and_prevents_late_login_delivery(self):
        entered, release = Event(), Event()
        original = self.api.issue.return_value
        def issue(*args):
            entered.set()
            release.wait(2)
            return original
        self.api.issue.side_effect = issue
        dialog = CameraLoginDialog(self.controller, self.summary)
        dialog.email.setText("api@example.invalid")
        dialog.password.setText("synthetic-password")
        self.controller.submit_login(dialog)
        self.assertTrue(entered.wait(1))
        self.controller.stop()
        release.set()
        self.wait(lambda: not self.controller._reader.running)
        self.assertIsNone(self.controller.receiver)
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_called_with("synthetic-access")
        dialog.deleteLater()

    def test_per_rgb_expiry_clears_both_qt_images_without_another_native_frame(self):
        dialog = self.login()
        local_time = [0.]
        self.controller.receiver.frames = LatestFrame(monotonic=lambda: local_time[0])
        fullscreen = QLabel(self.summary)
        fullscreen.resize(200, 150)
        self.controller.attach_preview(fullscreen)
        frames = self.controller.receiver.frames
        frames.put(RGBFrame(2, 2, 6, b'x'*12), valid_until=1.)
        self.controller.poll()
        self.assertFalse(self.summary.camera_label.pixmap().isNull())
        self.assertFalse(fullscreen.pixmap().isNull())
        local_time[0] = 1.
        self.controller.poll()
        self.assertIsNone(self.controller._pixmap)
        for label in (self.summary.camera_label, fullscreen):
            self.assertTrue(label.pixmap() is None or label.pixmap().isNull())
        frames.put(RGBFrame(2, 2, 6, b'y'*12), valid_until=1.)
        self.assertEqual(frames.take(), (None, 'closed'))
        self.wait(lambda: not self.controller.busy)
        dialog.deleteLater()

    def test_auth_failure_is_safe_and_the_form_can_retry(self):
        self.api.issue.side_effect = CameraAPIError("unauthorized")
        dialog = self.login()
        self.assertNotEqual(dialog.result(), dialog.Accepted)
        self.assertTrue(dialog.submit.isEnabled())
        self.assertNotIn("synthetic", dialog.feedback.text())
        self.assertIsNone(self.session.principal)
        dialog.deleteLater()

    def test_cancel_queued_job_before_start_cannot_restore_credentials(self):
        operations = []
        dialog = CameraLoginDialog(self.controller, self.summary)
        dialog.email.setText("api@example.invalid")
        dialog.password.setText("synthetic-password")
        with patch.object(self.controller._reader, "start", side_effect=lambda op, *callbacks: operations.append(op)):
            self.controller.submit_login(dialog)
        self.controller.stop()
        with self.assertRaises(CameraAPIError):
            operations[0]()
        self.api.issue.assert_not_called()
        self.assertIsNone(self.session.principal)
        dialog.deleteLater()

    def test_no_config_or_missing_runtime_does_not_collect_credentials(self):
        self.controller.config = None
        self.controller.open_login(self.summary)
        self.assertIn("Falta configurar", self.controller.message)
        self.api.issue.assert_not_called()
        self.controller.config = CONFIG
        with patch("views.camera_controller.importlib.util.find_spec", return_value=None):
            self.controller.open_login(self.summary)
        self.assertIn("receptor opcional", self.controller.message)
        self.api.issue.assert_not_called()

    def test_failed_remote_cleanup_is_visible_and_does_not_restore_session(self):
        dialog = self.login()
        self.api.logout.side_effect = CameraAPIError()
        self.controller.stop()
        self.wait(lambda: not self.controller._cleaner.running)
        self.assertIn("No se pudo confirmar", self.controller.message)
        self.assertIsNone(self.session.principal)
        self.assertIsNone(self.controller.receiver)
        dialog.deleteLater()

    def test_video_failure_clears_the_display_and_allows_reconnect_after_cleanup(self):
        dialog = self.login()
        self.controller.receiver.frames.finish("unavailable")
        self.controller.poll()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.receiver)
        self.assertIsNone(self.session.principal)
        self.assertIn("no está disponible", self.controller.message)
        dialog.deleteLater()

    def test_login_notice_and_identity_use_plain_text_not_untrusted_rich_text(self):
        dialog = CameraLoginDialog(self.controller, self.summary)
        self.assertTrue(all(label.textFormat() == Qt.PlainText for label in dialog.findChildren(QLabel)
                            if "API:" in label.text()))
        self.assertEqual(dialog.password.echoMode(), dialog.password.Password)
        dialog.deleteLater()


class SharedCameraControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from tests.test_camera_api import SharedPlaybackTests
        self.f = SharedPlaybackTests()
        self.f.setUp()
        self.summary = QWidget()
        self.summary.camera_label = QLabel('Cámara remota', self.summary)
        QVBoxLayout(self.summary).addWidget(self.summary.camera_label)
        self.summary.show()
        self.controller = CameraController(self.summary, receiver_factory=Receiver, playback=self.f.playback)
        self.releases = []

    def tearDown(self):
        from PyQt5 import sip
        for release in self.releases:
            release.set()
        self.controller.close_admission()
        self.wait(lambda: not self.controller.busy)
        if not sip.isdeleted(self.summary):
            self.summary.close()
            self.summary.deleteLater()
            QCoreApplication.sendPostedEvents(self.summary, QEvent.DeferredDelete)
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(self.controller, QEvent.DeferredDelete)
        self.app.processEvents()

    wait = CameraControllerTests.wait

    def connect(self):
        with patch('views.camera_controller.importlib.util.find_spec', return_value=object()):
            self.assertTrue(self.controller.connect_camera())
        self.wait(lambda: not self.controller.busy)
        self.assertIsNotNone(self.controller.receiver)

    def test_uses_existing_identity_without_extra_login_or_fake_live(self):
        threads = []
        def factory(*args):
            threads.append(get_ident())
            return Receiver(*args)
        self.controller._receiver_factory = factory
        with patch('views.camera_controller.CameraLoginDialog') as login, \
                patch('views.camera_controller.importlib.util.find_spec', return_value=object()):
            self.controller.open_login(self.summary)
            login.assert_not_called()
        self.wait(lambda: not self.controller.busy)
        self.assertNotEqual(threads, [get_ident()])
        self.assertIn('Esperando vídeo', self.controller.message)
        self.assertIn('api@example.invalid', self.controller.identity_text)
        self.controller.stop()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNotNone(self.f.human.principal)
        self.f.assert_no_logout()

    def test_media_expiry_and_failure_clear_video_but_keep_human_login(self):
        self.connect()
        receiver = self.controller.receiver
        receiver.frames.put(RGBFrame(2, 2, 6, b'\xff' * 12))
        self.controller.poll()
        self.f.now += 300
        self.controller.poll()
        self.wait(lambda: not self.controller.busy)
        self.assertTrue(receiver.stopped)
        self.assertIsNone(self.controller.receiver)
        self.assertIsNotNone(self.f.human.principal)
        self.assertIn('expiró', self.controller.message)
        self.f.grant['expires_at'] = '2030-01-01T00:10:00Z'
        self.connect()
        self.controller.receiver.frames.finish('unavailable')
        self.controller.poll()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNotNone(self.f.human.principal)
        self.f.assert_no_logout()

    def test_busy_waits_media_cleanup_off_qt_and_prevents_overlapping_connect(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        threads, ticks = [], []
        class SlowReceiver(Receiver):
            def wait_stopped(self):
                threads.append(get_ident())
                entered.set()
                if not release.wait(3):
                    raise TimeoutError('synthetic barrier')
        self.controller._receiver_factory = SlowReceiver
        self.connect()
        self.controller.stop()
        self.assertTrue(entered.wait(2))
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(get_ident()))
        timer.start(5)
        try:
            self.wait(lambda: len(ticks) >= 3)
            self.assertTrue(self.controller.busy)
            self.assertFalse(self.controller.connect_camera())
            self.assertNotEqual(threads, [get_ident()])
        finally:
            timer.stop()
            release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(set(ticks), {get_ident()})
        self.f.assert_no_logout()

    def test_stop_before_worker_start_prevents_api_or_credentials(self):
        operations = []
        with patch.object(self.controller._reader, 'start', side_effect=lambda op, *cb: operations.append(op) or True), \
                patch('views.camera_controller.importlib.util.find_spec', return_value=object()):
            self.controller.connect_camera()
        self.controller.stop()
        with self.assertRaises(CameraAPIError):
            operations[0]()
        self.f.transport.request.assert_not_called()
        with self.assertRaises(ValueError):
            CameraLoginDialog(self.controller, self.summary)

    def test_failed_viewer_cleanup_reports_uncertainty_without_human_logout(self):
        self.connect()
        def response(method, url, **kwargs):
            if method == 'DELETE':
                raise CameraAPIError('unavailable')
            return self.f.respond(method, url, **kwargs)
        self.f.transport.request.side_effect = response
        self.controller.stop()
        self.wait(lambda: not self.controller.busy)
        self.assertIn('No se pudo confirmar', self.controller.message)
        self.assertIsNone(self.controller.receiver)
        self.assertIsNotNone(self.f.human.principal)
        self.f.assert_no_logout()

    def test_deleted_view_cannot_revive_late_video_and_owner_survives_worker(self):
        from PyQt5 import sip
        entered, release = Event(), Event()
        self.releases.append(release)
        def response(method, url, **kwargs):
            if url.endswith('/camera-sessions'):
                entered.set()
                self.assertTrue(release.wait(3))
            return self.f.respond(method, url, **kwargs)
        self.f.transport.request.side_effect = response
        with patch('views.camera_controller.importlib.util.find_spec', return_value=object()):
            self.controller.connect_camera()
        self.assertTrue(entered.wait(2))
        self.assertIs(self.controller.parent(), self.app)
        self.summary.deleteLater()
        QCoreApplication.sendPostedEvents(self.summary, QEvent.DeferredDelete)
        self.assertTrue(sip.isdeleted(self.summary))
        self.assertTrue(self.controller.busy)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.receiver)
        self.assertIsNotNone(self.f.human.principal)
        self.f.assert_no_logout()

    def test_identity_change_clears_frame_without_borrowing_new_session(self):
        self.connect()
        self.controller.receiver.frames.put(RGBFrame(2, 2, 6, b'\xff' * 12))
        self.controller.poll()
        self.f.human.invalidate()
        self.f.human.sign_in('api@example.invalid', 'synthetic-password')
        self.f.transport.request.reset_mock()
        self.controller.poll()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.receiver)
        self.assertTrue(self.summary.camera_label.pixmap() is None or self.summary.camera_label.pixmap().isNull())
        self.f.transport.request.assert_not_called()
        self.assertIsNotNone(self.f.human.principal)

    def test_reentrant_stop_during_delivery_never_restarts_video(self):
        retired = []
        def stop():
            if self.controller.receiver is not None:
                retired.append(self.controller.receiver)
                self.controller.stop()
        self.controller.changed.connect(stop)
        with patch('views.camera_controller.importlib.util.find_spec', return_value=object()):
            self.controller.connect_camera()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(retired), 1)
        self.assertTrue(retired[0].stopped)
        self.assertIsNone(self.controller.receiver)
        self.assertIsNotNone(self.f.human.principal)


if __name__ == "__main__":
    unittest.main()
