import os
import unittest
from unittest.mock import patch


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("HYDROBOX_MODE", "development")
os.environ.setdefault("HYDROBOX_CAMERA_ENABLED", "0")

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
)

import views.user_management_view as user_management_module
from views.actuator_info_dialog import ActuatorInfoDialog
from views.actuator_management_dialog import ActuatorManagementDialog
from views.automation_view import AutomationDialog, AutomationView
from views.crop_management_view import format_range_value
from views.history_view import HistoryView
from views.sensor_info_dialog import SensorInfoDialog
from views.theme import APP_STYLESHEET, ThemeFilter, palette_colors
from views.title_bar import TitleBar
from views.display import (
    available_screen_size,
    responsive_form_columns,
    responsive_form_dialog_size,
)
from views.ui_components import (
    HydroBoxMessageDialog,
    configure_modal_window,
)
from views.user_management_view import RegistrationDialog, UserManagementView


class EmptyAutomationService:
    def list_automations(self):
        return []


class EmptyCatalog:
    def list_actuators(self, active_only=True):
        return []

    def list_nutrients(self, active_only=True):
        return []


class EmptyUsers:
    def list_users(self, active_only=True):
        return []


class DesktopUxRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_modal_title_bar_only_exposes_close_by_default(self):
        dialog = QDialog()
        bar = TitleBar(dialog)
        self.addCleanup(dialog.deleteLater)

        self.assertEqual(len(bar.findChildren(QPushButton)), 1)
        close_button = bar.findChild(QPushButton, "TitleBarWindowButton")
        self.assertEqual(bar.height(), 40)
        self.assertEqual(close_button.height(), 32)
        self.assertEqual(close_button.width(), 32)
        self.assertEqual(close_button.iconSize().height(), 18)
        bar.resize(420, 40)
        bar.layout().activate()
        self.assertLessEqual(
            abs(close_button.geometry().center().y() - bar.rect().center().y()),
            1,
        )

        full_bar = TitleBar(
            dialog,
            allow_minimize=True,
            allow_maximize=True,
        )
        self.assertEqual(len(full_bar.findChildren(QPushButton)), 3)

    def test_standard_modal_removes_help_and_minimize_controls(self):
        dialog = configure_modal_window(QDialog())
        self.addCleanup(dialog.deleteLater)
        flags = dialog.windowFlags()

        self.assertTrue(flags & Qt.FramelessWindowHint)
        self.assertFalse(flags & Qt.WindowMinimizeButtonHint)
        self.assertFalse(flags & Qt.WindowContextHelpButtonHint)
        self.assertEqual(dialog.windowModality(), Qt.WindowModal)
        self.assertIn("border-radius: 0", dialog.styleSheet())

    def test_hydrobox_alert_is_icon_free_centered_and_has_no_native_help(self):
        dialog = HydroBoxMessageDialog(
            None,
            "Confirmación",
            "El mensaje se presenta sin iconos ambiguos.",
            icon=QMessageBox.Question,
            buttons=QMessageBox.Yes | QMessageBox.No,
            default_button=QMessageBox.No,
        )
        self.addCleanup(dialog.deleteLater)

        flags = dialog.windowFlags()
        self.assertTrue(flags & Qt.FramelessWindowHint)
        self.assertFalse(flags & Qt.WindowContextHelpButtonHint)
        self.assertFalse(flags & Qt.WindowMinimizeButtonHint)
        self.assertEqual(dialog.title_label.alignment(), Qt.AlignCenter)
        self.assertEqual(dialog.message_label.alignment(), Qt.AlignCenter)
        self.assertEqual(dialog.action_buttons[QMessageBox.No].property("variant"), "outline")
        primary = dialog.action_buttons[QMessageBox.Yes]
        self.assertEqual(primary.objectName(), "HydroBoxAlertPrimaryButton")
        self.assertIn("color: white", primary.styleSheet())
        self.assertIn("background-color: #237A6B", primary.styleSheet())
        self.assertFalse(
            any(frame.property("uiCard") for frame in dialog.findChildren(QFrame))
        )

    def test_long_desktop_forms_are_static_spaced_and_fully_sized(self):
        # The application-wide filter may already be installed by another suite.
        # Declare this test's palette without replacing QApplication preferences
        # or depending on whether a field has received its Polish event yet.
        preferences = {"palette": "hydrobox", "font_percent": 100, "contrast": False}
        with patch("views.theme.ui_preferences", return_value=preferences):
            form_theme = ThemeFilter(self.app)
        self.addCleanup(form_theme.deleteLater)
        with (
            patch(
                "views.actuator_info_dialog.ActuatorRepository.get_by_key",
                return_value=None,
            ),
            patch("views.sensor_info_dialog.get_sensor_info", return_value=None),
            patch(
                "views.actuator_management_dialog.DosingService.get_nutrient_for_actuator",
                return_value=None,
            ),
        ):
            actuator = ActuatorInfoDialog(None, "fan")
            sensor = SensorInfoDialog(None, "ph")
            dose = ActuatorManagementDialog(None, "flora_grow_pump")
        registration = RegistrationDialog()
        for dialog in (actuator, sensor, dose, registration):
            self.addCleanup(dialog.deleteLater)

        self.assertEqual(actuator.findChildren(QScrollArea), [])
        self.assertEqual(sensor.findChildren(QScrollArea), [])
        self.assertEqual(registration.findChildren(QScrollArea), [])
        available = available_screen_size(actuator)
        for dialog in (actuator, sensor, registration):
            self.assertLessEqual(dialog.width(), available.width() - 48)
            self.assertLessEqual(dialog.height(), available.height() - 48)
        self.assertGreaterEqual(actuator.form_columns, 1)
        self.assertGreaterEqual(sensor.form_columns, 1)
        self.assertEqual(
            registration.form_columns,
            registration.registration_view.form_columns,
        )
        self.assertEqual(actuator.form_layout.spacing(), 14)
        self.assertEqual(sensor.form_layout.spacing(), 14)
        self.assertEqual(registration.registration_view.form_layout.spacing(), 10)
        self.assertEqual(
            registration.registration_view.first_name_input.height(), 76
        )
        self.assertEqual(actuator.name_input.height(), 76)
        self.assertEqual(sensor.name_input.height(), 76)
        self.assertEqual(actuator.name_input.label.height(), 20)
        self.assertEqual(sensor.name_input.label.height(), 20)
        self.assertEqual(
            registration.registration_view.first_name_input.label.height(), 20
        )
        self.assertEqual(
            registration.registration_view.first_name_input.input_field.height(),
            48,
        )
        self.assertEqual(actuator.name_input.input_field.height(), 48)
        self.assertEqual(sensor.name_input.input_field.height(), 48)
        for dialog in (actuator, sensor, registration):
            dialog.layout().activate()
        for layout in (
            actuator.form_layout,
            sensor.form_layout,
            registration.registration_view.form_layout,
        ):
            layout.activate()

        for layout in (
            actuator.form_layout,
            sensor.form_layout,
            registration.registration_view.form_layout,
        ):
            if layout.rowCount() < 2:
                continue
            first = layout.itemAtPosition(0, 0).widget()
            second = layout.itemAtPosition(1, 0).widget()
            actual_gap = second.y() - (first.y() + first.height())
            self.assertGreater(actual_gap, 0)

        for field in (
            actuator.name_input.input_field,
            sensor.name_input.input_field,
            registration.registration_view.first_name_input.input_field,
        ):
            form_theme.style_widget(field, force=True)
            self.assertIn(
                f"border: 2px solid {palette_colors(preferences)['primary']}",
                field.styleSheet(),
            )
            self.assertEqual(field.height(), 48)
        self.assertGreaterEqual(dose.dose_input.minimumHeight(), 82)
        self.assertEqual((dose.width(), dose.height()), (500, 320))

    def test_static_form_profiles_fit_supported_logical_viewports(self):
        profiles = (
            QSize(1366, 768),
            QSize(960, 540),
            QSize(683, 384),
            QSize(1920, 1080),
            QSize(2560, 1440),
            QSize(3840, 2160),
        )
        for size in profiles:
            with self.subTest(width=size.width(), height=size.height()):
                columns = responsive_form_columns(7, size)
                dialog = responsive_form_dialog_size(7, columns, size)
                self.assertGreaterEqual(columns, 1)
                self.assertLessEqual(dialog.width(), size.width() - 48)
                self.assertLessEqual(dialog.height(), size.height() - 48)

    def test_combobox_theme_keeps_a_visible_drop_down_arrow(self):
        self.assertIn("QComboBox::down-arrow", APP_STYLESHEET)
        self.assertIn("assets/icons/arrow-down.svg", APP_STYLESHEET)

    def test_range_values_are_limited_to_two_decimals(self):
        self.assertEqual(format_range_value(6.123456), "6.12")
        self.assertEqual(format_range_value("8.0000"), "8")
        self.assertEqual(format_range_value(None), "0")

    @patch("views.history_view.get_all_measurements", return_value=[])
    @patch("views.history_view.get_measurements_by_month", return_value=[])
    @patch("views.history_view.get_measurements_by_quarter", return_value=[])
    @patch("views.history_view.get_measurements_by_semester", return_value=[])
    @patch("views.history_view.get_measurements_by_year", return_value=[])
    def test_empty_history_hides_graphs_table_and_pdf(self, *_mocks):
        view = HistoryView(None)
        self.addCleanup(view.deleteLater)

        self.assertTrue(view.graphics_container.isHidden())
        self.assertFalse(view.graphics_empty_state.isHidden())
        self.assertTrue(view.table.isHidden())
        self.assertFalse(view.empty_table_state.isHidden())
        self.assertFalse(any(label.text() == "Registro de datos" for label in view.findChildren(QLabel)))
        self.assertEqual(
            view.empty_table_state.sizePolicy().verticalPolicy(),
            QSizePolicy.Expanding,
        )
        self.assertGreaterEqual(view.empty_table_state.minimumHeight(), 180)
        self.assertFalse(view.pdf_button.isEnabled())

    def test_automation_content_is_wrapped_and_refresh_is_a_button(self):
        view = AutomationView(
            None,
            embed=True,
            service=EmptyAutomationService(),
            actuator_repository=EmptyCatalog(),
            nutrient_repository=EmptyCatalog(),
        )
        self.addCleanup(view.deleteLater)

        self.assertTrue(view.page_card.property("uiCard"))
        self.assertIn("#28243C", view.page_card.styleSheet())
        title_icon = view.findChild(QLabel, "AutomationTitleIcon")
        self.assertIsNotNone(title_icon)
        self.assertIsNotNone(title_icon.pixmap())
        self.assertFalse(title_icon.pixmap().isNull())
        self.assertFalse(view.rules_container.autoFillBackground())
        self.assertEqual(view.refresh_button.text(), "Actualizar")
        self.assertIsNone(view.refresh_button.property("variant"))

        dialog = AutomationDialog(None, [], [])
        self.addCleanup(dialog.deleteLater)
        cancel = dialog.findChild(QPushButton, "AutomationCancelButton")
        self.assertIsNotNone(cancel)
        self.assertEqual(cancel.property("variant"), "outline")

        card = view._rule_card(
            {
                "name": "Ventilación",
                "is_enabled": True,
                "action_key": "set_state",
                "target_state": 1,
                "actuator_key": "fan",
                "actuator_name": "Ventilador",
                "nutrient_key": None,
                "nutrient_name": None,
                "duration_seconds": None,
                "amount_ml": None,
                "schedule_type": "daily",
                "time_of_day": None,
                "once_at_utc": None,
                "weekdays": [],
                "next_run_at": None,
            }
        )
        self.addCleanup(card.deleteLater)
        action_buttons = {
            button.text(): button for button in card.findChildren(QPushButton)
        }
        self.assertEqual(action_buttons["Historial"].property("variant"), "outline")
        self.assertEqual(action_buttons["Duplicar"].property("variant"), "outline")
        self.assertEqual(action_buttons["Pausar"].objectName(), "AutomationToggleButton")
        self.assertTrue(
            all(
                button.property("automationAction")
                for button in action_buttons.values()
            )
        )
        self.assertIn(
            'QPushButton[automationAction="true"]:hover', APP_STYLESHEET
        )
        self.assertIn("#AutomationToggleButton", APP_STYLESHEET)

    def test_modal_title_bar_inherits_the_dialog_surface(self):
        dialog = QDialog()
        self.addCleanup(dialog.deleteLater)
        title_bar = TitleBar(dialog)
        self.addCleanup(title_bar.deleteLater)

        self.assertIn("background-color: transparent", title_bar.styleSheet())
        title = title_bar.findChild(QLabel)
        self.assertIsNotNone(title)
        self.assertIn("background: transparent", title.styleSheet())

    def test_cancelled_registration_does_not_reload_or_accumulate_empty_cards(self):
        with patch.object(user_management_module, "USER_REPOSITORY", EmptyUsers()):
            view = UserManagementView(None)
            self.addCleanup(view.deleteLater)

            self.assertEqual(view.scroll_layout.count(), 1)
            view.load_data()
            self.assertEqual(view.scroll_layout.count(), 1)

            with (
                patch.object(
                    user_management_module.RegistrationDialog,
                    "exec_",
                    return_value=QDialog.Rejected,
                ),
                patch.object(view, "refresh_data") as refresh,
            ):
                view.open_registration_dialog()
            refresh.assert_not_called()


if __name__ == "__main__":
    unittest.main()
