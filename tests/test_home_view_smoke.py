import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QApplication, QWidget

import views.home_view as home_view_module
from views.home_view import HomeView


class StubView(QWidget):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.refreshed = False

    def on_crop_changed(self, *args):
        pass

    def refresh(self):
        self.refreshed = True

    def refresh_if_needed(self):
        self.refresh()

    def refresh_async(self):
        self.refresh()


class StubCropView(StubView):
    crop_changed = pyqtSignal()


class StubUserView(StubView):
    authentication_required = pyqtSignal()


class HomeViewSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _build_home(self, *, is_admin):
        replacements = {
            "SummaryView": StubView,
            "ActuatorView": StubView,
            "SensorView": StubView,
            "HistoryView": StubView,
            "UserManagementView": StubUserView,
            "CropManagementView": StubCropView,
            "AutomationView": StubView,
            "SmartRuleView": StubView,
            "AlertView": StubView,
        }
        with (
            patch.multiple(home_view_module, **replacements),
            patch.object(HomeView, "showFullScreen"),
        ):
            return HomeView(Mock(), is_admin=is_admin)

    def test_admin_home_builds_automation_navigation(self):
        home = self._build_home(is_admin=True)
        self.addCleanup(home.deleteLater)

        self.assertEqual(home.stacked_layout.count(), 8)
        self.assertIs(home.stacked_layout.widget(6), home.automation_widget)
        self.assertIs(home.stacked_layout.widget(0), home.summary_widget)
        self.assertTrue(home.sidebar_scroll.widgetResizable())
        self.assertEqual(
            home.sidebar_scroll.horizontalScrollBarPolicy(),
            Qt.ScrollBarAlwaysOff,
        )

        home.change_view(6)

        self.assertEqual(home.stacked_layout.currentIndex(), 6)
        self.assertTrue(home.btn_automation.isChecked())
        # Home only selects the page: real view.showEvent owns its lazy read.
        self.assertFalse(home.automation_widget.refreshed)

        home.change_view(7)
        self.assertTrue(home.btn_smart_rules.isChecked())
        self.assertFalse(home.smart_rule_widget.refreshed)

        self.assertFalse(home.btn_alerts.isCheckable())
        self.assertEqual(home.btn_settings.accessibleName(), "Configuración y mi cuenta")
        with patch.object(home, "log_out") as login:
            home.user_management_widget.authentication_required.emit()
        login.assert_called_once_with(sign_in=True)

    def test_worker_home_keeps_only_operational_views(self):
        home = self._build_home(is_admin=False)
        self.addCleanup(home.deleteLater)

        self.assertEqual(home.stacked_layout.count(), 4)
        self.assertFalse(hasattr(home, "btn_automation"))

        self.assertFalse(home.btn_alerts.isCheckable())


if __name__ == "__main__":
    unittest.main()
