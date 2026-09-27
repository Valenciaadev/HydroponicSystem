import unittest
from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from models.repositories.actuator_repository import ActuatorRepository
from models.repositories.sensor_repository import SensorRepository
from models.repositories.smart_rule_repository import (
    SmartRuleConflictError,
    SmartRuleRepository,
)


class SmartRuleRepositoryIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.repository = SmartRuleRepository()
        self.sensor = SensorRepository().get_sensor_by_key(
            "air_temperature",
            active_only=True,
        )
        self.actuator = ActuatorRepository().get_by_key("fan")
        self.assertIsNotNone(self.sensor)
        self.assertIsNotNone(self.actuator)

    def _definition(self, **overrides):
        result = {
            "rule_uuid": str(uuid4()),
            "name": f"Smart Rule test {uuid4()}",
            "sensor_id": self.sensor["sensor_id"],
            "direction_key": "above",
            "threshold_value": Decimal("28.0000"),
            "hysteresis": Decimal("1.5000"),
            "debounce_seconds": 30,
            "cooldown_seconds": 120,
            "freshness_seconds": 60,
            "priority": 80,
            "actuator_id": self.actuator["actuator_id"],
            "actuator_type": self.actuator["actuator_type"],
            "active_state": 1,
            "inactive_state": 0,
            "created_by_user_id": None,
            "is_enabled": False,
        }
        result.update(overrides)
        return result

    def test_crud_enable_conflict_and_soft_delete(self):
        definition = self._definition()
        created = self.repository.create_rule(definition)
        self.assertEqual(created["version"], 1)
        self.assertEqual(created["sensor_key"], "air_temperature")
        self.assertEqual(created["actuator_key"], "fan")

        updated_definition = dict(definition)
        updated_definition.update(
            name="Ventilacion actualizada",
            threshold_value=Decimal("29.0000"),
        )
        updated = self.repository.update_rule(
            created["rule_uuid"],
            updated_definition,
            expected_version=1,
        )
        self.assertEqual(updated["version"], 2)
        self.assertEqual(updated["threshold_value"], Decimal("29.0000"))

        with self.assertRaises(SmartRuleConflictError):
            self.repository.set_enabled(
                created["rule_uuid"],
                True,
                expected_version=1,
            )

        enabled = self.repository.set_enabled(
            created["rule_uuid"],
            True,
            expected_version=2,
        )
        self.assertTrue(enabled["is_enabled"])
        self.assertEqual(enabled["version"], 3)
        self.assertIn(
            created["rule_uuid"],
            [rule["rule_uuid"] for rule in self.repository.list_rules(enabled_only=True)],
        )

        deleted = self.repository.soft_delete(
            created["rule_uuid"],
            expected_version=3,
            deleted_at=datetime(2026, 9, 26, 12, 0),
        )
        self.assertFalse(deleted["is_enabled"])
        self.assertEqual(deleted["version"], 4)
        self.assertIsNone(self.repository.get_rule(created["rule_uuid"]))

    def test_schema_version_is_ready(self):
        self.assertTrue(self.repository.is_schema_ready())


if __name__ == "__main__":
    unittest.main()
