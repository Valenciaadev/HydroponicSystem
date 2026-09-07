import os
import unittest
from unittest.mock import patch


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("HYDROBOX_MODE", "development")
os.environ.setdefault("HYDROBOX_CAMERA_ENABLED", "0")

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QDialog, QPushButton

import views.user_management_view as user_management_module
from views.automation_view import AutomationView
from views.crop_management_view import format_range_value
from views.history_view import HistoryView
from views.theme import APP_STYLESHEET
from views.title_bar import TitleBar
from views.ui_components import configure_modal_window
from views.user_management_view import UserManagementView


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

        self.assertTrue(flags & Qt.WindowCloseButtonHint)
        self.assertFalse(flags & Qt.WindowMinimizeButtonHint)
        self.assertFalse(flags & Qt.WindowContextHelpButtonHint)
        self.assertEqual(dialog.windowModality(), Qt.WindowModal)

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
        self.assertEqual(view.refresh_button.text(), "Actualizar")
        self.assertIsNone(view.refresh_button.property("variant"))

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
