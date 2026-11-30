"""Palette regressions reported in the 2026-10-15 Desktop review."""
import os
from datetime import datetime
import unittest
from time import monotonic
from unittest.mock import Mock, patch
from matplotlib.colors import to_hex

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtCore import QCoreApplication, QEvent, QSize, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QLineEdit, QPushButton, QVBoxLayout

from tests.test_visual_review import build_home, wait_for_home_reads
from models.database import create_bar_graph, create_line_graph
from views.actuator_info_dialog import ActuatorInfoDialog
from views.actuator_management_dialog import ActuatorManagementDialog
from views.admin_login_view import AdminLoginView
from views.registration_view import RegistrationView
from views.sensor_info_dialog import SensorInfoDialog
from views.theme import PALETTES, apply_application_theme, palette_colors
from views.user_selection_view import UserSelectionView
from views.worker_login_view import WorkerLoginView


class ThemeCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.widgets = []
        self.theme("hydrobox")

    def tearDown(self):
        for widget in reversed(self.widgets):
            widget.close()
            widget.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()
        self.theme("hydrobox")

    def theme(self, key):
        prefs = {"font_percent": 100, "contrast": False, "palette": key}
        with patch("views.theme.ui_preferences", return_value=prefs):
            apply_application_theme(self.app)
        return palette_colors(prefs)

    def show(self, widget):
        self.widgets.append(widget)
        widget.show()
        self.app.processEvents()
        return widget

    def wait_enabled(self, widget):
        # A page can queue its deferred READ from Show/resize after the fixture
        # first drains workers. Sample idle paint, not its valid loading state.
        deadline = monotonic() + 3
        while not widget.isEnabled() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(widget.isEnabled(), widget.text())

    def assert_border(self, widget, color, x=1):
        image = widget.grab().toImage()
        actual = image.pixelColor(x, image.height() // 2).name()
        self.assertEqual(actual.lower(), color.lower(), widget.objectName())

    def test_summary_charts_keep_the_selected_palette_during_theme_changes(self):
        row = dict(ph=6.14, orp=350, water_temperature=22, water_level=17,
                   air_temperature=24, air_humidity=57, captured_at=datetime(2026, 10, 26, 8))
        bar = self.show(create_bar_graph(averages=row))
        line = self.show(create_line_graph(rows=[row]))
        for key in PALETTES:
            colors = self.theme(key)
            for chart in (bar, line):
                self.assertEqual(to_hex(chart.figure.get_facecolor()), colors['surface'].lower())
                self.assertEqual(to_hex(chart.figure.axes[0].get_facecolor()), colors['surface'].lower())
            legend = line.figure.axes[0].get_legend()
            self.assertEqual(to_hex(legend.get_frame().get_facecolor()), colors['surface_alt'].lower())

    def test_dose_metadata_and_registration_fields_retheme_existing_and_new_dialogs(self):
        # No DB, device, command or dosing operation is used to inspect fields.
        for initial in PALETTES:
            self.theme(initial)
            dose = ActuatorManagementDialog(None, defer_load=True, can_control=False)
            dose.dosing_service = Mock()
            dose.dosing_service.get_nutrient_for_actuator.return_value = None
            widgets = [self.show(dose),
                       self.show(ActuatorInfoDialog(None)), self.show(SensorInfoDialog(None)),
                       self.show(RegistrationView(Mock(), form_columns=2))]
            for key in (initial, "oceano", "grafito", "hydrobox", initial):
                colors = self.theme(key)
                for widget in widgets:
                    for field in widget.findChildren(QLineEdit):
                        self.assert_border(field, colors["primary"])
                        self.assertNotIn("#30EACE", field.styleSheet())
                self.assert_border(widgets[-1].role_combo, colors["primary"])

    def test_refresh_buttons_and_user_filter_follow_palette_for_both_roles(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                pages = [(2, home.sensor_widget, "refresh_button"),
                         (3, home.history_widget, "history_refresh_button")]
                if admin:
                    pages += [(4, home.user_management_widget, "refresh_button"),
                              (5, home.crop_management_widget, "refresh_button")]
                for index, page, name in pages:
                    home.change_view(index)
                    wait_for_home_reads(home)
                    button = getattr(page, name)
                    for key in PALETTES:
                        colors = self.theme(key)
                        self.app.processEvents()
                        self.wait_enabled(button)
                        self.assertEqual(button.property("variant"), "outline")
                        self.assertIn("background-color: transparent", button.styleSheet())
                        self.assert_border(button, colors["primary"], x=0)
                        image = button.grab().toImage()
                        # Away from the text/corners, transparent fill reveals the page.
                        self.assertNotEqual(image.pixelColor(image.width() // 2, 5).name(), colors["primary"].lower())
                        if admin and index == 4:
                            self.assert_border(page.role_filter_combo, colors["primary"])

    def test_registration_actions_are_compact_right_aligned_in_both_column_layouts(self):
        for columns in (1, 2):
            view = self.show(RegistrationView(Mock(), form_columns=columns))
            view.resize(680, view.sizeHint().height())
            self.app.processEvents()
            accept = next(b for b in view.findChildren(QPushButton) if b.text() == "Aceptar")
            cancel = next(b for b in view.findChildren(QPushButton) if b.text() == "Cancelar")
            self.assertGreater(cancel.x(), 28)
            self.assertLess(cancel.x(), accept.x())
            self.assertLessEqual(abs(accept.geometry().right() - (view.width() - 29)), 2)
            for key in PALETTES:
                colors = self.theme(key)
                self.assert_border(cancel, colors["primary"], x=0)
                self.assertIn("background-color: " + colors["primary"], accept.styleSheet())

    def test_selected_crop_marker_is_compact_outlined_and_not_an_action_button(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(5)
            wait_for_home_reads(home)
            crops = home.crop_management_widget
            cards = [crops.crops_layout.itemAt(i).widget() for i in range(crops.crops_layout.count())
                     if hasattr(crops.crops_layout.itemAt(i).widget(), "crop_id")]
            for key in PALETTES:
                colors = self.theme(key)
                for selected in (1, 2):
                    crops.update_ui_for_selection(selected)
                    self.app.processEvents()
                    badge = next(card.selection_badge for card in cards if card.crop_id == selected)
                    self.assertTrue(badge.isVisible())
                    self.assertLessEqual(badge.height(), badge.sizeHint().height())
                    self.assertIn("background: transparent", badge.styleSheet())
                    self.assertIn(colors["primary"], badge.styleSheet())

    def test_selection_access_code_and_both_logins_use_current_palette(self):
        selection = self.show(UserSelectionView(Mock(), Mock()))
        logins = [self.show(AdminLoginView()), self.show(WorkerLoginView())]
        # Creation after a preference change and live changes must both work.
        for key in PALETTES:
            colors = self.theme(key)
            selection.prompt_admin_access_code()
            access = next(dialog for dialog in self.app.topLevelWidgets()
                          if isinstance(dialog, QDialog) and dialog.isVisible())
            self.widgets.append(access)
            self.app.processEvents()
            for button in selection.findChildren(QPushButton) + access.findChildren(QPushButton):
                if button.objectName() != "TitleBarWindowButton":
                    self.assertIn(colors["primary"], button.styleSheet())
                    self.assertNotIn("background-color: blue;", button.styleSheet().split("QPushButton#")[-1])
            for login in logins:
                for field in (login.email_input, login.password_input):
                    self.assert_border(field, colors["primary"])
                for button in login.findChildren(QPushButton):
                    self.assert_border(button, colors["primary"], x=0)
            # The access gate keeps the global focus token and password mode.
            field = access.findChild(QLineEdit)
            self.assertEqual(field.echoMode(), QLineEdit.Password)
            field.setFocus(Qt.OtherFocusReason)
            self.app.processEvents()
            self.assert_border(field, colors["primary"], x=0)
            access.close()

    def test_persisted_palette_loads_before_authentication_widgets(self):
        # Fake QSettings only: never change the reviewer's stored preferences.
        for key in PALETTES:
            with patch("views.theme.QSettings") as settings:
                settings.return_value.value.side_effect = [100, key, False]
                apply_application_theme(self.app)
            view = self.show(WorkerLoginView())
            colors = palette_colors({"palette": key})
            self.assert_border(view.email_input, colors["primary"])


if __name__ == "__main__":
    unittest.main()
