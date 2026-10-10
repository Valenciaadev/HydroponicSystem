"""Both-role regressions from the second visual review and responsiveness tests."""
import os
import threading
import unittest
from time import monotonic
from unittest.mock import patch, Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtCore import QSize, Qt, QThreadPool, QCoreApplication, QEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QWidget
from views.background import BackgroundCall
from views.settings_dialog import SettingsDialog
from views.theme import apply_application_theme
from tests.test_visual_review import build_home


class VisualFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        with patch("views.theme.ui_preferences", return_value={"font_percent": 100, "contrast": False}):
            apply_application_theme(cls.app)

    def wait_until(self, predicate, timeout=3):
        end = monotonic() + timeout
        while not predicate() and monotonic() < end:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def test_notifications_reopen_after_every_font_preference_for_both_roles(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                for size in (90, 100, 110, 120):
                    preferences = {"font_percent": size, "contrast": False}
                    with patch("views.theme.ui_preferences", return_value=preferences), patch("views.home_view.ui_preferences", return_value=preferences):
                        apply_application_theme(self.app)
                        home._apply_sidebar_size()
                        self.app.processEvents()
                        def inspect(dialog):
                            dialog.show()
                            self.app.processEvents()
                            self.assertFalse(home.alert_widget.isHidden())
                            self.assertTrue(home.alert_widget.isVisibleTo(dialog))
                            self.assertEqual(dialog.layout().count(), 2)
                            self.wait_until(lambda: not home.alert_widget._reader.running)
                            QTest.qWait(10)
                            self.assertTrue(home.alert_widget.cards_layout.itemAt(0).widget().isVisibleTo(dialog))
                            dialog.close()
                            return QDialog.Rejected
                        with patch.object(QDialog, "exec_", new=inspect):
                            home.open_notifications()
                            home.open_notifications()
                # Reset the test theme without writing any real preference.
                with patch("views.theme.ui_preferences", return_value={"font_percent": 100, "contrast": False}):
                    apply_application_theme(self.app)

    def test_background_read_does_not_block_and_delivers_on_ui_thread(self):
        owner = QWidget()
        reader = BackgroundCall(owner)
        gate = threading.Event()
        result = []
        main_thread = threading.get_ident()
        def slow_read():
            gate.wait(2)
            return threading.get_ident()
        before = monotonic()
        reader.start(slow_read, lambda value: result.append((value, threading.get_ident())), lambda error: self.fail(str(error)))
        self.assertLess(monotonic() - before, 0.2)
        self.assertFalse(reader.start(slow_read, lambda value: None, lambda error: None))
        # A visible click is processed while the read remains outstanding.
        button = QPushButton("Acción", owner)
        clicked = []
        button.clicked.connect(lambda: clicked.append(True))
        button.click()
        self.assertEqual(clicked, [True])
        gate.set()
        self.wait_until(lambda: not reader.running)
        self.assertNotEqual(result[0][0], main_thread)
        self.assertEqual(result[0][1], main_thread)
        owner.deleteLater()

    def test_camera_expands_and_returns_for_both_roles(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                view = home.summary_widget
                def inspect(dialog):
                    self.assertTrue(dialog.isFullScreen())
                    back = next(button for button in dialog.findChildren(QPushButton) if "Volver al inicio" in button.text())
                    back.click()
                    return dialog.result()
                with patch.object(QDialog, "exec_", new=inspect):
                    view.camera_frame.click()
                self.assertIsNone(view._camera_fullscreen)
                self.assertTrue(home.isVisible())

    def test_background_result_is_discarded_after_view_destruction(self):
        owner = QWidget()
        reader = BackgroundCall(owner)
        gate = threading.Event()
        delivered = []
        reader.start(lambda: gate.wait(2), delivered.append, delivered.append)
        owner.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        gate.set()
        self.assertTrue(QThreadPool.globalInstance().waitForDone(3000))
        QTest.qWait(10)
        self.assertEqual(delivered, [])

    def test_background_failure_releases_the_slot_and_reports_error(self):
        owner = QWidget()
        reader = BackgroundCall(owner)
        errors = []
        def fail():
            raise RuntimeError("Fallo de prueba")
        reader.start(fail, lambda value: self.fail("Se esperaba error"), errors.append)
        self.wait_until(lambda: not reader.running)
        self.assertIsInstance(errors[0], RuntimeError)
        owner.deleteLater()

    def test_dose_and_authentication_windows_have_scoped_white_borders(self):
        from views.actuator_management_dialog import ActuatorManagementDialog
        from main import AuthenticationWindow
        with patch("views.actuator_management_dialog.DosingService.get_nutrient_for_actuator", return_value=None):
            dose = ActuatorManagementDialog(None, "flora_grow_pump")
        engine = Mock()
        engine.recover_abandoned.return_value = 0
        engine.tick.return_value = {}
        alerts = Mock()
        alerts.repository.is_schema_ready.return_value = False
        with patch("main.AutomationEngine", return_value=engine):
            window = AuthenticationWindow(edge_gateway=Mock(), edge_telemetry_service=Mock(), alert_service=alerts)
        for dialog in (dose, window):
            dialog.show()
            self.app.processEvents()
            self.assertIn(f"QDialog#{dialog.objectName()}", dialog.styleSheet())
            self.assertIn("border: 1px solid white", dialog.styleSheet())
            if dialog is window:
                for view in (window.user_selection_view, window.admin_login_view, window.worker_login_view):
                    window.stack.setCurrentWidget(view)
                    self.app.processEvents()
                    self.assertIn("border: 1px solid white", window.styleSheet())
                window.automation_timer.stop()
                window.alert_timer.stop()
            dialog.close()
            dialog.deleteLater()

    def test_settings_shows_busy_state_before_applying_and_centers_dialog(self):
        dialog = SettingsDialog(None)
        dialog.move(0, 0)
        dialog.show()
        self.app.processEvents()
        expected = dialog.screen().availableGeometry().center()
        self.assertLessEqual(abs(dialog.frameGeometry().center().x() - expected.x()), 2)
        self.assertLessEqual(abs(dialog.frameGeometry().center().y() - expected.y()), 2)
        with patch("views.settings_dialog.QSettings"), patch("views.settings_dialog.apply_application_theme") as apply:
            dialog.save_button.click()
            self.assertEqual(dialog.save_button.text(), "Aplicando cambios…")
            self.assertFalse(dialog.save_button.isEnabled())
            apply.assert_not_called()
            self.wait_until(lambda: apply.called)
        dialog.deleteLater()


if __name__ == "__main__":
    unittest.main()
