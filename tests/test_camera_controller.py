"""Qt lifecycle with synthetic accounts/grants/frames; no API or physical media."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from threading import Event, get_ident
import time
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QSize, Qt, QThreadPool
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


if __name__ == "__main__":
    unittest.main()
