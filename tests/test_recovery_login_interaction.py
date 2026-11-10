"""Actual Qt key/mouse events through the API → local lifecycle, no real login."""
from unittest.mock import Mock, patch
import unittest

from PyQt5 import sip
from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QPushButton

from config.api import APIConfig
from services.api_session import APIHumanSession
from services.local_read_client import LocalReadError
from tests import test_local_read_ui as local_ui
from tests.test_local_read_ui import PASSWORD
from views.theme import apply_application_theme
from views.title_bar import TitleBar


class RecoveryLoginInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.fixture = local_ui.LocalReadUITests()
        self.fixture.app = self.app
        self.fixture.setUp()
        prefs = patch('views.theme.ui_preferences', return_value={
            'palette': 'hydrobox', 'font_percent': 100, 'contrast': False})
        prefs.start()
        self.addCleanup(prefs.stop)
        apply_application_theme(self.app)

    def tearDown(self):
        self.fixture.tearDown()

    def root(self):
        api = Mock()
        api.config = APIConfig('https://api.example.invalid/api/v1', 'lab')
        session = APIHumanSession(api)
        root = self.fixture.root(config=api.config, session_factory=lambda _: session)
        self.fixture.wait(lambda: root.phase == 'login')
        return root, api

    def local_dialog(self, root):
        QTest.mouseClick(root.login_dialog.local_button, Qt.LeftButton)
        self.fixture.wait(lambda: root.local_dialog is not None and root.local_dialog.isVisible())
        return root.local_dialog

    def test_return_and_mouse_submit_keep_local_session_visible_and_reading(self):
        for trigger in ('return', 'mouse'):
            with self.subTest(trigger=trigger):
                root, api = self.root()
                dialog = self.local_dialog(root)
                dialog.password.setText(PASSWORD)
                dialog.password.setFocus()
                if trigger == 'return':
                    QTest.keyClick(dialog.password, Qt.Key_Return)
                else:
                    QTest.mouseClick(dialog.submit, Qt.LeftButton)
                self.fixture.wait(lambda: root.local_controller is not None
                    and root.local_controller.snapshot is not None and not root.local_controller.busy)
                self.assertFalse(sip.isdeleted(dialog))
                self.assertTrue(dialog.isVisible())
                self.assertEqual(root.phase, 'local_read')
                self.assertEqual(root.local_controller.phase, 'active')
                self.assertFalse(dialog._retired)
                self.assertEqual(self.fixture.clients[-1].calls.count('login'), 1)
                self.assertEqual(dialog.password.text(), '')
                QTest.keyClick(dialog.readings, Qt.Key_Return)
                self.assertTrue(dialog.isVisible())
                self.assertEqual(root.phase, 'local_read')
                api.issue.assert_not_called()
                api.logout.assert_not_called()

    def test_invalid_entry_stays_in_local_form_and_does_not_close_or_use_api(self):
        root, api = self.root()
        dialog = self.local_dialog(root)
        dialog.password.setText('short')
        QTest.keyClick(dialog.password, Qt.Key_Return)
        self.app.processEvents()
        self.assertTrue(dialog.isVisible())
        self.assertFalse(dialog._retired)
        self.assertEqual(root.phase, 'local_read')
        self.assertTrue(dialog.feedback.text())
        self.assertEqual(self.fixture.clients, [])
        api.issue.assert_not_called()

    def test_service_error_is_visible_in_local_form_without_returning_to_api(self):
        root, api = self.root()
        dialog = self.local_dialog(root)
        dialog.password.setText(PASSWORD)
        QTest.mouseClick(dialog.submit, Qt.LeftButton)
        self.fixture.wait(lambda: root.local_controller.snapshot is not None and not root.local_controller.busy)
        self.fixture.clients[-1].error = LocalReadError('unavailable')
        self.assertTrue(root.local_controller.refresh())
        self.fixture.wait(lambda: not root.local_controller.busy)
        self.assertTrue(dialog.isVisible())
        self.assertFalse(dialog._retired)
        self.assertTrue(dialog.login_area.isVisible())
        self.assertTrue(dialog.feedback.text())
        self.assertEqual(root.phase, 'local_read')
        api.issue.assert_not_called()

    def test_only_the_current_login_form_is_visible_and_back_restores_a_fresh_prompt(self):
        root, api = self.root()
        self.assertTrue(root.login_dialog.isVisible())
        self.assertFalse(root.isVisible())
        self.assertEqual(root.login_dialog.local_button.text(), 'Recuperación local')
        self.assertEqual(root.local_button.text(), 'Recuperación local')
        dialog = self.local_dialog(root)
        self.assertFalse(root.isVisible())
        self.assertLess(dialog.width(), 600)
        self.assertFalse(dialog.feedback.isVisible())
        labels = ' '.join(label.text() for label in dialog.findChildren(QLabel))
        self.assertNotIn('administrador Web', labels)
        self.assertNotIn('Cerrar esta pantalla', labels)
        self.assertEqual(dialog.title.text(), 'Recuperación local')
        QTest.mouseClick(dialog.back, Qt.LeftButton)
        self.fixture.wait(lambda: root.phase == 'login')
        self.assertFalse(root.isVisible())
        self.assertTrue(root.login_dialog.isVisible())
        self.assertNotIn('cancelado', root.login_dialog.feedback.text())
        api.issue.assert_not_called()
        api.logout.assert_not_called()

    def test_login_and_recovery_bars_support_native_and_fallback_drag_without_default_close(self):
        root, _api = self.root()
        def exercise(form):
            bar = form.findChild(TitleBar)
            self.assertTrue(bar.findChild(QLabel).testAttribute(Qt.WA_TransparentForMouseEvents))
            for button in bar.findChildren(QPushButton):
                self.assertFalse(button.autoDefault())
                self.assertFalse(button.isDefault())
            handle = Mock()
            for native in (False, True):
                handle.startSystemMove.return_value = native
                with patch.object(form, 'windowHandle', return_value=handle), patch.object(form, 'move') as move:
                    press = QMouseEvent(QEvent.MouseButtonPress, QPointF(12, 12), QPointF(120, 120),
                                        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
                    bar.mousePressEvent(press)
                    motion = QMouseEvent(QEvent.MouseMove, QPointF(32, 24), QPointF(140, 132),
                                         Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
                    bar.mouseMoveEvent(motion)
                    if native:
                        move.assert_not_called()
                    else:
                        move.assert_called_once()
                    bar.mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease, QPointF(32, 24),
                        QPointF(140, 132), Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
                    self.assertIsNone(bar.drag_position)
        exercise(root.login_dialog)
        exercise(self.local_dialog(root))
