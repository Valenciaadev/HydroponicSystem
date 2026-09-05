import unittest
from datetime import datetime

from services.automation_service import AutomationService


class FakeAutomationRepository:
    def __init__(self):
        self.created = None
        self.rules = {}

    def create_rule(self, rule, schedule, weekdays):
        self.created = (rule, schedule, weekdays)
        result = {
            **rule,
            **schedule,
            "weekdays": weekdays,
            "automation_rule_id": 1,
        }
        self.rules[result.get("rule_uuid", "generated")] = result
        return result

    def get_rule(self, rule_uuid):
        return self.rules.get(rule_uuid)

    def set_enabled(self, rule_uuid, enabled, *, next_run_at=None):
        return {
            "rule_uuid": rule_uuid,
            "is_enabled": enabled,
            "next_run_at": next_run_at,
        }

    def duplicate_rule(self, rule_uuid, new_name):
        return {"rule_uuid": "copy", "name": new_name, "is_enabled": False}


class FakeActuatorRepository:
    ACTUATORS = {
        "fan": {
            "actuator_id": 6,
            "actuator_key": "fan",
            "actuator_type": "fan",
        },
        "flora_grow_pump": {
            "actuator_id": 1,
            "actuator_key": "flora_grow_pump",
            "actuator_type": "dosing_pump",
        },
    }

    def get_by_key(self, actuator_key):
        return self.ACTUATORS.get(actuator_key)


class FakeNutrientRepository:
    def list_nutrients(self, active_only=True):
        return [
            {
                "nutrient_id": 1,
                "nutrient_key": "flora_grow",
                "dosing_actuator_id": 1,
                "actuator_key": "flora_grow_pump",
                "actuator_type": "dosing_pump",
            }
        ]


class AutomationServiceTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeAutomationRepository()
        self.service = AutomationService(
            automation_repository=self.repository,
            actuator_repository=FakeActuatorRepository(),
            nutrient_repository=FakeNutrientRepository(),
        )
        self.now = datetime(2026, 9, 4, 12, 0)

    def test_create_set_state_builds_typed_definition(self):
        result = self.service.create_automation(
            rule_uuid="rule-1",
            name="Ventilación",
            actuator_key="fan",
            action_key="set_state",
            target_state=True,
            schedule_type="daily",
            time_of_day="08:30",
            timezone_name="UTC",
            enabled=True,
            now=self.now,
        )

        rule, schedule, weekdays = self.repository.created
        self.assertEqual(rule["target_state"], 1)
        self.assertIsNone(rule["duration_seconds"])
        self.assertEqual(schedule["misfire_grace_seconds"], 300)
        self.assertEqual(schedule["next_run_at"], datetime(2026, 9, 5, 8, 30))
        self.assertEqual(weekdays, [])
        self.assertEqual(result["action_key"], "set_state")

    def test_nutrient_dose_derives_actuator_and_short_grace(self):
        self.service.create_automation(
            name="Dosis Grow",
            actuator_key="flora_grow_pump",
            nutrient_key="flora_grow",
            action_key="nutrient_dose",
            amount_ml="2.3456",
            schedule_type="weekdays",
            time_of_day="07:00",
            timezone_name="UTC",
            weekdays=[5, 1, 5],
            enabled=False,
            now=self.now,
        )

        rule, schedule, weekdays = self.repository.created
        self.assertEqual(rule["actuator_id"], 1)
        self.assertEqual(rule["nutrient_id"], 1)
        self.assertEqual(str(rule["amount_ml"]), "2.346")
        self.assertEqual(schedule["misfire_grace_seconds"], 30)
        self.assertIsNone(schedule["next_run_at"])
        self.assertEqual(weekdays, [1, 5])

    def test_dosing_pump_rejects_generic_action(self):
        with self.assertRaisesRegex(ValueError, "nutrient_dose"):
            self.service.create_automation(
                name="Incorrecta",
                actuator_key="flora_grow_pump",
                action_key="run_for",
                duration_seconds=10,
                schedule_type="daily",
                time_of_day="08:00",
                enabled=False,
                now=self.now,
            )

    def test_irrelevant_action_payload_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "solo admite"):
            self.service.create_automation(
                name="Payload incorrecto",
                actuator_key="fan",
                action_key="set_state",
                target_state=1,
                duration_seconds=10,
                schedule_type="daily",
                time_of_day="08:00",
                enabled=False,
                now=self.now,
            )

    def test_enabled_once_must_not_be_past(self):
        with self.assertRaisesRegex(ValueError, "futuro"):
            self.service.create_automation(
                name="Once vencida",
                actuator_key="fan",
                action_key="set_state",
                target_state=0,
                schedule_type="once",
                once_at_utc=datetime(2026, 9, 4, 11, 59),
                enabled=True,
                now=self.now,
            )

    def test_enable_recalculates_cursor(self):
        self.repository.rules["rule-enable"] = {
            "rule_uuid": "rule-enable",
            "schedule_type": "daily",
            "once_at_utc": None,
            "time_of_day": "13:00:00",
            "timezone_name": "UTC",
            "weekdays": [],
        }
        result = self.service.set_enabled(
            "rule-enable",
            True,
            now=self.now,
        )
        self.assertTrue(result["is_enabled"])
        self.assertEqual(result["next_run_at"], datetime(2026, 9, 4, 13, 0))


if __name__ == "__main__":
    unittest.main()
