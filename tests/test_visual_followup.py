"""Both-role regressions from the second visual review and responsiveness tests."""
import os
import threading
import unittest
from time import monotonic
from unittest.mock import patch, Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtCore import QSize, Qt, QThreadPool, QCoreApplication, QEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QWidget, QFrame, QVBoxLayout, QScrollArea
from views.background import BackgroundCall
from views.settings_dialog import SettingsDialog
from views.theme import PALETTES, palette_colors, apply_application_theme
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

    def test_crop_range_content_is_centered_on_each_card(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(5)
            crops = home.crop_management_widget
            crops.toggle_details(1)
            QTest.qWait(20)
            names = crops.details_frames[1].findChildren(QLabel, "sensor_name")
            self.assertEqual(len(names), 6)
            for name in names:
                card = name.parentWidget()
                labels = [name, card.findChild(QLabel, "range_label"), card.findChild(QLabel, "range_values")]
                top, bottom = labels[0].y(), labels[-1].y() + labels[-1].height()
                self.assertLessEqual(abs((top + bottom) / 2 - card.height() / 2), 2)
                for label in labels:
                    self.assertLessEqual(abs(label.x() + label.width()/2 - card.width()/2), 2)
                    self.assertEqual(label.alignment(), Qt.AlignCenter)

    def test_current_crop_badge_and_background_follow_selection_in_all_palettes(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(5)
            crops = home.crop_management_widget
            cards = [crops.crops_layout.itemAt(i).widget() for i in range(crops.crops_layout.count())
                     if hasattr(crops.crops_layout.itemAt(i).widget(), "crop_id")]
            for key in PALETTES:
                prefs = {"font_percent": 100, "contrast": False, "palette": key}
                with patch("views.theme.ui_preferences", return_value=prefs):
                    apply_application_theme(self.app)
                    for selected_id in (1, 2):
                        crops.update_ui_for_selection(selected_id)
                        QTest.qWait(20)
                        self.assertEqual([card.crop_id for card in cards if card.selection_badge.isVisible()], [selected_id])
                        for card in cards:
                            header = card.header_frame
                            selected = card.crop_id == selected_id
                            self.assertEqual(header.property("selected"), "true" if selected else "false")
                            capture = header.grab().toImage()
                            color = capture.pixelColor(capture.width()//2, capture.height()//2).name().lower()
                            expected = palette_colors(prefs)["selection" if selected else "surface_alt"]
                            self.assertEqual(color, expected.lower())
                # The active crop is not the expanded crop.
                crops.toggle_details(3)
                self.assertTrue(next(card for card in cards if card.crop_id == 2).selection_badge.isVisible())
            with patch("views.theme.ui_preferences", return_value={"font_percent": 100, "contrast": False}):
                apply_application_theme(self.app)

    def test_sidebar_and_logo_are_horizontally_centered_for_both_roles(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                for font in (100, 120):
                    prefs = {"font_percent": font, "contrast": False, "palette": "grafito"}
                    with patch("views.theme.ui_preferences", return_value=prefs), patch("views.home_view.ui_preferences", return_value=prefs):
                        apply_application_theme(self.app)
                        home._apply_sidebar_size()
                        QTest.qWait(20)
                        main_card = home.summary_widget.layout().itemAt(0).widget()
                        visible_space = main_card.mapTo(home, main_card.rect().topLeft()).x()
                        for widget in (home.sidebar_widget, home.logo_label):
                            center = widget.mapTo(home, widget.rect().center()).x()
                            self.assertLessEqual(abs(center - visible_space/2), 1)
                        self.assertEqual(home.stacked_layout.contentsMargins().left(), 0)
                        self.assertEqual(home.sidebar_scroll.horizontalScrollBar().maximum(), 0)
            with patch("views.theme.ui_preferences", return_value={"font_percent": 100, "contrast": False}):
                apply_application_theme(self.app)

    def test_sidebar_balances_actual_page_gutter_not_a_platform_constant(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                for gutter in (9, 11, 15):
                    with self.subTest(admin=admin, gutter=gutter):
                        home.summary_widget.layout().setContentsMargins(gutter, 0, gutter, 0)
                        home._apply_sidebar_size()
                        QTest.qWait(20)
                        card = home.summary_widget.layout().itemAt(0).widget()
                        visible_space = card.mapTo(home, card.rect().topLeft()).x()
                        for widget in (home.sidebar_widget, home.logo_label):
                            center = widget.mapTo(home, widget.rect().center()).x()
                            self.assertLessEqual(abs(center - visible_space / 2), 1)
                        self.assertEqual(home.left_column.layout().contentsMargins().left(), gutter)
                        self.assertEqual(home.sidebar_scroll.horizontalScrollBar().maximum(), 0)

    def test_dashboard_has_graphs_left_camera_right_and_six_individual_gauge_cards(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                view = home.summary_widget
                self.assertEqual(view.dashboard_layout.getItemPosition(0)[1], 0)
                self.assertEqual(view.dashboard_layout.getItemPosition(1)[1], 1)
                self.assertLess(view.graphs_panel.x(), view.monitor_panel.x())
                self.assertGreaterEqual(view.camera_frame.width(), 520)
                self.assertEqual(view.camera_frame.width(), view.monitor_panel.width())
                for sensor_card in view.cards.values():
                    self.assertGreaterEqual(sensor_card.height(), sensor_card.minimumSizeHint().height())
                self.assertEqual(len(view.gauge_cards), 6)
                self.assertEqual(len(set(view.gauge_cards.values())), 6)
                for title, card in view.gauge_cards.items():
                    self.assertGreaterEqual(card.height(), view.gauges[title].height() + 12)
                    self.assertIs(view.gauges[title].parentWidget(), card)
                    self.assertFalse(view.gauges[title].valid)
                    top = card.mapTo(view, card.rect().topLeft()).y()
                    bottom = view.camera_frame.mapTo(view, view.camera_frame.rect().bottomLeft()).y()
                    self.assertGreater(top, bottom)
                self.assertIn("border: 1px solid white", view.camera_frame.styleSheet())
                self.assertFalse(any("Abrir en pantalla" in label.text() for label in view.findChildren(QLabel)))
                self.assertEqual(view.findChildren(QScrollArea), [])
                self.assertLessEqual(view.height(), home.height())

    def test_utilities_are_outside_navigation_and_anchored_bottom_left_for_both_roles(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                for button in (home.btn_alerts, home.btn_settings):
                    self.assertFalse(home.sidebar_widget.isAncestorOf(button))
                    self.assertTrue(home.utility_bar.isAncestorOf(button))
                    self.assertFalse(button.isCheckable())
                    self.assertEqual(button.property("variant"), "outline")
                    self.assertGreaterEqual(button.width(), button.sizeHint().width())
                    self.assertIn(":hover", button.styleSheet())
                bottom = home.utility_bar.mapTo(home, home.utility_bar.rect().bottomLeft()).y()
                self.assertLess(home.height() - bottom, 20)

    def test_frame_gradient_does_not_paint_label_background_and_scroll_surfaces_are_transparent(self):
        border = QFrame()
        border.setStyleSheet("QFrame { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #60D4B8,stop:1 #29253D); }")
        layout = QVBoxLayout(border)
        inner = QFrame()
        inner.setStyleSheet("background: #29253D;")
        inside = QVBoxLayout(inner)
        label = QLabel("Texto")
        inside.addWidget(label)
        layout.addWidget(inner)
        border.resize(300, 100)
        border.show()
        self.app.processEvents()
        sample = label.mapTo(border, label.rect().topLeft()) + label.rect().topLeft()
        self.assertEqual(border.grab().toImage().pixelColor(sample).name().lower(), "#29253d")
        self.assertNotIn("QFrame {", border.styleSheet())
        border.close()
        border.deleteLater()
        with build_home(QSize(1536, 864)) as home:
            home.change_view(5)
            crops = home.crop_management_widget
            crops.toggle_details(1)
            self.app.processEvents()
            self.assertIn("background: transparent", crops.details_frames[1].styleSheet())
            for scroll in crops.findChildren(QScrollArea):
                for surface in (scroll.widget(), scroll.viewport()):
                    self.assertFalse(surface.autoFillBackground())
                    self.assertTrue(surface.property("scrollSurface"))
            for page in (home.actuator_widget, home.sensor_widget, home.history_widget):
                for frame in page.findChildren(QFrame):
                    self.assertNotIn("QFrame {", frame.styleSheet())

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
        from tests.test_application_control import RuntimeFixture
        fixture = RuntimeFixture()
        window = AuthenticationWindow(control_ports_factory=fixture.ports_factory,
                                      control_repository_factory=fixture.repository_factory, alert_service_factory=Mock)
        window.alert_controller.stop_scheduler()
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
                window.alert_controller.stop_scheduler()
                window.control_controller.request_exit()
                deadline = monotonic() + 3
                while not window.control_controller.state.closed and monotonic() < deadline:
                    QTest.qWait(5)
                self.assertTrue(window.control_controller.state.closed)
            else:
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
