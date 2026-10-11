import os
import unittest
from datetime import timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

from views.automation_view import AutomationDialog, AutomationView
from views.ui_components import EmptyStateCard


class FakeCatalogRepository:
    def __init__(self, rows):
        self.rows = rows

    def list_actuators(self, active_only=True):
        return self.rows

    def list_nutrients(self, active_only=True):
        return self.rows


class FakeAutomationService:
    def __init__(self, rules=None, error=None):
        self.rules = rules or []
        self.error = error

    def list_automations(self):
        if self.error:
            raise self.error
        return self.rules


class AutomationDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.actuators = [
            {
                "name": "Ventilador",
                "actuator_key": "fan",
                "actuator_type": "fan",
            },
            {
                "name": "Bomba Grow",
                "actuator_key": "flora_grow_pump",
                "actuator_type": "dosing_pump",
            },
        ]
        self.nutrients = [
            {
                "name": "Flora Grow",
                "nutrient_key": "flora_grow",
            }
        ]

    def test_dialog_excludes_dosing_pumps_from_generic_actuators(self):
        dialog = AutomationDialog(
            None,
            self.actuators,
            self.nutrients,
        )
        self.assertEqual(dialog.actuator.count(), 1)
        self.assertEqual(dialog.actuator.currentData(), "fan")

    def test_nutrient_definition_uses_domain_payload(self):
        dialog = AutomationDialog(
            None,
            self.actuators,
            self.nutrients,
        )
        dialog.name.setText("Dosis Grow")
        dialog.action.setCurrentIndex(
            dialog.action.findData("nutrient_dose")
        )
        dialog.schedule_type.setCurrentIndex(
            dialog.schedule_type.findData("weekdays")
        )
        dialog.weekday_checks[1].setChecked(True)
        dialog.weekday_checks[5].setChecked(True)
        dialog.amount.setValue(2.5)

        definition = dialog.definition(7)

        self.assertIsNone(definition["actuator_key"])
        self.assertEqual(definition["nutrient_key"], "flora_grow")
        self.assertEqual(definition["weekdays"], [1, 5])
        self.assertEqual(definition["misfire_grace_seconds"], 30)
        self.assertEqual(definition["created_by_user_id"], 7)

    def test_existing_mariadb_time_can_be_loaded(self):
        rule = {
            "name": "Ventilación",
            "action_key": "set_state",
            "actuator_key": "fan",
            "nutrient_key": None,
            "target_state": 1,
            "duration_seconds": None,
            "amount_ml": None,
            "schedule_type": "daily",
            "once_at_utc": None,
            "time_of_day": timedelta(hours=8, minutes=30),
            "timezone_name": "UTC",
            "weekdays": [],
            "misfire_grace_seconds": 300,
            "is_enabled": True,
        }
        dialog = AutomationDialog(
            None,
            self.actuators,
            self.nutrients,
            rule,
        )
        self.assertEqual(dialog.time_of_day.time().toString(), "08:30:00")
        definition = dialog.definition(7)
        self.assertTrue(definition["enabled"])
        self.assertEqual(definition["timezone_name"], "UTC")
        self.assertEqual(definition["misfire_grace_seconds"], 300)

    def test_engine_fields_are_not_exposed_as_editable_controls(self):
        dialog = AutomationDialog(None, self.actuators, self.nutrients)

        self.assertFalse(hasattr(dialog, "timezone_name"))
        self.assertFalse(hasattr(dialog, "misfire"))
        self.assertFalse(hasattr(dialog, "enabled"))

        definition = dialog.definition(7)
        self.assertEqual(definition["timezone_name"], None)
        self.assertEqual(definition["misfire_grace_seconds"], 300)
        self.assertFalse(definition["enabled"])

    def test_dialog_only_shows_fields_for_selected_action_and_schedule(self):
        dialog = AutomationDialog(None, self.actuators, self.nutrients)

        self.assertFalse(dialog.target_state.isHidden())
        self.assertTrue(dialog.duration.isHidden())
        self.assertTrue(dialog.amount.isHidden())
        self.assertFalse(dialog.once_at.isHidden())
        self.assertTrue(dialog.time_of_day.isHidden())

        dialog.action.setCurrentIndex(dialog.action.findData("nutrient_dose"))
        dialog.schedule_type.setCurrentIndex(
            dialog.schedule_type.findData("weekdays")
        )

        self.assertTrue(dialog.target_state.isHidden())
        self.assertFalse(dialog.amount.isHidden())
        self.assertFalse(dialog.time_of_day.isHidden())

    def test_switching_from_weekdays_to_daily_drops_hidden_days(self):
        dialog = AutomationDialog(
            None,
            self.actuators,
            self.nutrients,
        )
        dialog.schedule_type.setCurrentIndex(
            dialog.schedule_type.findData("weekdays")
        )
        dialog.weekday_checks[3].setChecked(True)
        dialog.schedule_type.setCurrentIndex(
            dialog.schedule_type.findData("daily")
        )

        definition = dialog.definition(7)

        self.assertEqual(definition["schedule_type"], "daily")
        self.assertEqual(definition["weekdays"], [])


class AutomationViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _view(self, service):
        return AutomationView(
            None,
            embed=True,
            service=service,
            actuator_repository=FakeCatalogRepository([]),
            nutrient_repository=FakeCatalogRepository([]),
        )

    def test_empty_rules_render_a_non_modal_empty_state(self):
        view = self._view(FakeAutomationService())
        self.addCleanup(view.deleteLater)

        self.assertEqual(view.total_stat.value_label.text(), "0")
        self.assertEqual(len(view.findChildren(EmptyStateCard)), 1)
        self.assertTrue(view.notice.isHidden())

    def test_load_error_is_inline_and_keeps_page_available(self):
        view = self._view(
            FakeAutomationService(error=RuntimeError("DB unavailable"))
        )
        self.addCleanup(view.deleteLater)

        self.assertFalse(view.notice.isHidden())
        self.assertIn("No fue posible cargar", view.notice.text())
        self.assertNotIn("DB unavailable", view.notice.text())
        self.assertEqual(view.total_stat.value_label.text(), "—")
        self.assertEqual(len(view.findChildren(EmptyStateCard)), 1)


if __name__ == "__main__":
    unittest.main()
