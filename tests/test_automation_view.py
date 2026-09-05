import os
import unittest
from datetime import timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

from views.automation_view import AutomationDialog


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
        self.assertTrue(dialog.enabled.isChecked())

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


if __name__ == "__main__":
    unittest.main()
