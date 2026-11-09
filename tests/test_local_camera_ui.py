"""Shared recovery session, automatic playback, expiry and cleanup without hardware."""
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QCoreApplication, QEvent
from PyQt5.QtGui import QPixmap
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from config.local_read import LocalReadConfig
from controllers.local_read_controller import LocalReadController, create_local_client
from services.camera_media import LatestFrame, RGBFrame
from services.local_read_client import CAMERA_SCOPE, SCOPES, LocalPrincipal, LocalReadError, LocalCameraTicket, _snapshot
from tests.test_local_read_client import PASSWORD, PRINCIPAL, snapshot
from views.local_read_dialog import LocalReadDialog


CONFIG = LocalReadConfig('/run/hydrobox/read.sock', 1000, '/run/hydrobox/camera/preview.sock', 1001)
TICKET = LocalCameraTicket('lcam-ticket-1.'+'a'*64, 'university-lab', 'edge_main')
RGB = RGBFrame(2, 2, 6, b'x'*12)


class Client:
    def __init__(self):
        self.calls, self.threads = [], []
        self.ticket_gate, self.ticket_started = Event(), Event()
        self.ticket_gate.set()
        self.closed = False
        self.scopes = (*SCOPES, CAMERA_SCOPE)
        self.ticket_error = None

    def login(self, password):
        self.calls.append('login')
        return LocalPrincipal(PRINCIPAL, self.scopes)

    def snapshot(self):
        self.calls.append('snapshot')
        if self.closed:
            raise LocalReadError('cancelled')
        return _snapshot(snapshot())

    def camera_ticket(self):
        self.calls.append('ticket')
        self.threads.append(get_ident())
        self.ticket_started.set()
        if not self.ticket_gate.wait(4):
            raise AssertionError('test ticket gate was not released')
        if self.ticket_error is not None:
            raise self.ticket_error
        return TICKET  # deliberately may arrive after close, delivery must reject it

    def close(self):
        self.closed = True


class Receiver:
    def __init__(self, clock):
        self.frames = LatestFrame(monotonic=clock, expiry_margin=.1)
        self.alive = False
        self.cleanup_gate, self.cleanup_started = Event(), Event()
        self.cleanup_gate.set()
        self.join_threads = []

    def start(self):
        self.alive = True

    def stop(self):
        self.frames.finish()
        self.alive = False

    def wait_stopped(self):
        self.join_threads.append(get_ident())
        self.cleanup_started.set()
        if not self.cleanup_gate.wait(4):
            raise AssertionError('test cleanup gate was not released')


class LocalCameraConfigTests(unittest.TestCase):
    def test_explicit_pair_selects_v3_without_connecting_and_default_stays_v2(self):
        values = {'HYDROBOX_LOCAL_READ_SOCKET': CONFIG.socket_path, 'HYDROBOX_LOCAL_READ_SERVER_UID': '1000',
                  'HYDROBOX_LOCAL_CAMERA_SOCKET': CONFIG.camera_socket_path, 'HYDROBOX_LOCAL_CAMERA_SERVER_UID': '1001'}
        self.assertEqual(LocalReadConfig.from_environment(values), CONFIG)
        self.assertEqual(create_local_client(CONFIG).VERSION, 3)
        self.assertEqual(create_local_client(LocalReadConfig(CONFIG.socket_path, 1000)).VERSION, 2)

    def test_partial_untrusted_or_shared_role_config_fails_without_discovery(self):
        for path, uid in ((CONFIG.camera_socket_path, None), (None, 1001), ('relative', 1001),
                          (CONFIG.socket_path, 1001), (CONFIG.camera_socket_path, 1000),
                          (CONFIG.camera_socket_path, True), ('/'+'a'*108, 1001)):
            with self.subTest(path=path, uid=uid), self.assertRaises(ValueError):
                LocalReadConfig(CONFIG.socket_path, 1000, path, uid)
        with self.assertRaises(ValueError):
            LocalReadConfig.from_environment({'HYDROBOX_LOCAL_CAMERA_SOCKET': CONFIG.camera_socket_path,
                                              'HYDROBOX_LOCAL_CAMERA_SERVER_UID': '1001'})


class LocalCameraUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.now = 10.
        self.client = Client()
        self.receivers = []
        self.fail_factory = False
        self.controller = LocalReadController(CONFIG, client_factory=lambda _: self.client,
                                              receiver_factory=self.receiver_factory)
        self.camera = self.controller.camera
        self.camera._now = lambda: self.now
        self.dialog = LocalReadDialog(self.controller)
        self.dialog.show()

    def receiver_factory(self, ticket, path, uid):
        self.assertEqual((ticket, path, uid), (TICKET, CONFIG.camera_socket_path, 1001))
        if self.fail_factory:
            raise RuntimeError('synthetic private diagnostic must not reach UI')
        receiver = Receiver(lambda: self.now)
        self.receivers.append(receiver)
        return receiver

    def wait(self, predicate):
        deadline = monotonic()+3
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def login(self):
        self.dialog.password.setText(PASSWORD)
        self.dialog.submit.click()
        self.wait(lambda: self.controller.snapshot is not None)

    def image(self):
        self.wait(lambda: self.camera.receiver is not None)
        self.camera.receiver.frames.put(RGB, valid_until=self.now+1)
        self.camera.poll()
        self.assertIsNotNone(self.dialog._camera_pixmap)

    def tearDown(self):
        self.client.ticket_gate.set()
        for receiver in self.receivers:
            receiver.cleanup_gate.set()
        self.dialog.reject()
        self.wait(lambda: not self.controller.busy)
        self.dialog.deleteLater()
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()

    def test_visible_camera_uses_one_login_original_client_and_background_ticket(self):
        self.assertEqual(self.client.calls, [])
        self.login()
        self.image()
        self.assertEqual(self.client.calls.count('login'), 1)
        self.assertEqual(self.client.calls.count('ticket'), 1)
        self.assertTrue(all(t != get_ident() for t in self.client.threads))
        self.assertEqual(self.dialog.password.text(), '')
        self.assertTrue(self.dialog.camera_area.isVisible())
        self.assertEqual(self.dialog.readings.rowCount(), 12)

    def test_rgb_retires_early_with_no_new_frame_and_same_stream_can_resume(self):
        self.login()
        self.image()
        receiver = self.camera.receiver
        self.now = 10.901
        self.camera.poll()
        self.assertIsNone(self.dialog._camera_pixmap)
        self.assertTrue(self.dialog.camera_label.pixmap() is None or self.dialog.camera_label.pixmap().isNull())
        self.assertIs(self.camera.receiver, receiver)
        receiver.frames.put(RGB, valid_until=self.now+1)
        self.camera.poll()
        self.assertIsNotNone(self.dialog._camera_pixmap)
        self.assertEqual(self.client.calls.count('ticket'), 1)

    def test_deadline_crossed_during_qt_image_work_cannot_paint_a_late_copy(self):
        self.login()
        self.wait(lambda: self.camera.receiver is not None)
        self.camera.receiver.frames.put(RGB, valid_until=self.now+1)
        scaled = QPixmap(2, 2)
        def late_scale(*_args):
            self.now += 1
            return scaled
        with patch('views.local_read_dialog.QPixmap') as pixmap:
            pixmap.fromImage.return_value.scaled.side_effect = late_scale
            self.camera.poll()
        self.assertIsNone(self.dialog._camera_pixmap)
        self.assertTrue(self.dialog.camera_label.pixmap() is None or self.dialog.camera_label.pixmap().isNull())

    def test_failed_stream_reconnects_automatically_with_fresh_ticket_and_no_new_login(self):
        self.login()
        self.image()
        first = self.camera.receiver
        first.alive = False
        first.frames.finish('unavailable')
        self.camera.poll()
        self.assertIsNone(self.dialog._camera_pixmap)
        self.wait(lambda: not self.camera.busy)
        self.now += 1.01
        self.camera.poll()
        self.wait(lambda: len(self.receivers) == 2)
        self.assertIsNot(self.camera.receiver, first)
        self.assertEqual(self.client.calls.count('login'), 1)
        self.assertEqual(self.client.calls.count('ticket'), 2)

    def test_busy_authority_preserves_human_session_and_retries_without_refresh(self):
        self.client.ticket_error = LocalReadError('busy')
        self.login()
        self.wait(lambda: not self.controller.operation_busy)
        self.assertEqual(self.controller.phase, 'active')
        self.assertFalse(self.client.closed)
        self.assertEqual(self.receivers, [])
        self.client.ticket_error = None
        self.now += 1.01
        self.camera.poll()
        self.wait(lambda: self.camera.receiver is not None)
        self.assertEqual(self.client.calls.count('login'), 1)

    def test_revoked_ticket_closes_only_this_local_session_and_clears_image(self):
        self.login()
        self.image()
        self.controller._failed(LocalReadError('denied'))
        self.assertIsNone(self.camera.receiver)
        self.assertIsNone(self.dialog._camera_pixmap)
        self.assertEqual(self.controller.phase, 'error')
        self.assertTrue(self.client.closed)

    def test_close_waits_for_native_cleanup_off_qt_and_does_not_admit_new_receiver(self):
        self.login()
        self.image()
        receiver = self.camera.receiver
        receiver.cleanup_gate.clear()
        self.dialog.reject()
        self.assertIsNone(self.dialog._camera_pixmap)
        self.assertTrue(self.controller.busy)
        self.wait(receiver.cleanup_started.is_set)
        self.assertTrue(all(t != get_ident() for t in receiver.join_threads))
        self.now += 10
        self.camera.poll()
        self.assertEqual(len(self.receivers), 1)
        receiver.cleanup_gate.set()
        self.wait(lambda: not self.controller.busy)

    def test_ticket_arriving_after_close_cannot_start_a_receiver(self):
        self.client.ticket_gate.clear()
        self.dialog.password.setText(PASSWORD)
        self.dialog.submit.click()
        self.wait(self.client.ticket_started.is_set)
        self.dialog.reject()
        self.assertTrue(self.controller.busy)
        self.client.ticket_gate.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.receivers, [])

    def test_camera_scope_missing_does_not_downgrade_or_request_ticket(self):
        self.client.scopes = SCOPES
        self.login()
        self.camera.poll()
        self.assertEqual(self.client.calls.count('ticket'), 0)
        self.assertEqual(self.receivers, [])
        self.assertIsNone(self.dialog._camera_pixmap)

    def test_factory_failure_is_isolated_and_original_reading_session_remains_active(self):
        self.fail_factory = True
        self.login()
        self.assertEqual(self.controller.phase, 'active')
        self.assertFalse(self.client.closed)
        self.assertNotIn('private', self.dialog.camera_label.text())
        self.fail_factory = False
        self.now += 1.01
        self.camera.poll()
        self.wait(lambda: self.camera.receiver is not None)
        self.assertEqual(self.client.calls.count('login'), 1)

    def test_camera_cleanup_does_not_block_sensor_reads_in_shared_slot(self):
        self.login()
        self.image()
        receiver = self.camera.receiver
        receiver.cleanup_gate.clear()
        receiver.alive = False
        self.camera.poll()
        self.assertTrue(self.controller.busy)
        count = self.client.calls.count('snapshot')
        self.assertTrue(self.controller.refresh())
        self.wait(lambda: self.client.calls.count('snapshot') > count and not self.controller.operation_busy)
        self.assertTrue(self.camera.busy)
        self.assertEqual(self.controller.phase, 'active')

    def test_main_waits_for_local_camera_cleanup_before_retiring_dialog_or_exiting(self):
        from views.api_application import APIAuthenticationWindow
        root = APIAuthenticationWindow(None, local_config=CONFIG, local_client_factory=lambda _: self.client)
        with patch.object(QApplication, 'quit'):
            try:
                root.show()
                self.wait(lambda: root.phase == 'local_available')
                root.open_local_recovery()
                controller = root.local_controller
                controller.camera._factory = self.receiver_factory
                root.local_dialog.password.setText(PASSWORD)
                root.local_dialog.submit.click()
                self.wait(lambda: controller.camera.receiver is not None)
                receiver = controller.camera.receiver
                receiver.cleanup_gate.clear()
                root.request_exit()
                self.assertFalse(root.closed)
                self.wait(receiver.cleanup_started.is_set)
                self.assertIs(root.local_controller, controller)
                self.assertTrue(controller.busy)
                receiver.cleanup_gate.set()
                self.wait(lambda: root.closed)
            finally:
                for receiver in self.receivers:
                    receiver.cleanup_gate.set()
                root.request_exit()
                self.wait(lambda: root.closed)
                root.deleteLater()
