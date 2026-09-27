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


class StubCropView(StubView):
    crop_changed = pyqtSignal()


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
            "UserManagementView": StubView,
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

        self.assertEqual(home.stacked_layout.count(), 9)
        self.assertIs(home.stacked_layout.widget(6), home.automation_widget)
        self.assertTrue(home.content_scroll.widgetResizable())
        self.assertTrue(home.sidebar_scroll.widgetResizable())
        self.assertEqual(
            home.sidebar_scroll.horizontalScrollBarPolicy(),
            Qt.ScrollBarAlwaysOff,
        )

        home.change_view(6)

        self.assertEqual(home.stacked_layout.currentIndex(), 6)
        self.assertTrue(home.btn_automation.isChecked())
        self.assertTrue(home.automation_widget.refreshed)

        home.change_view(7)
        self.assertTrue(home.btn_smart_rules.isChecked())
        self.assertTrue(home.smart_rule_widget.refreshed)

        home.change_view(8)
        self.assertTrue(home.btn_alerts.isChecked())
        self.assertTrue(home.alert_widget.refreshed)

    def test_worker_home_keeps_only_operational_views(self):
        home = self._build_home(is_admin=False)
        self.addCleanup(home.deleteLater)

        self.assertEqual(home.stacked_layout.count(), 5)
        self.assertFalse(hasattr(home, "btn_automation"))

        home.change_view(4)
        self.assertTrue(home.btn_alerts.isChecked())
        self.assertTrue(home.alert_widget.refreshed)


if __name__ == "__main__":
    unittest.main()
