import unittest
from decimal import Decimal

from models.repositories.smart_rule_repository import SmartRuleRepository
from services.smart_rule_service import SmartRuleService


class FakeSmartRuleRepository:
    def __init__(self):
        self.created = None
        self.updated = None

    def create_rule(self, definition):
        self.created = definition
        return {"rule_uuid": "generated", **definition, "version": 1}

    def update_rule(self, rule_uuid, definition, *, expected_version):
        self.updated = (rule_uuid, definition, expected_version)
        return {"rule_uuid": rule_uuid, **definition, "version": expected_version + 1}

    def set_enabled(self, rule_uuid, enabled, *, expected_version):
        return {
            "rule_uuid": rule_uuid,
            "is_enabled": enabled,
            "version": expected_version + 1,
        }

    def soft_delete(self, rule_uuid, *, expected_version):
        return {"rule_uuid": rule_uuid, "version": expected_version + 1}

    def get_rule(self, rule_uuid):
        return {"rule_uuid": rule_uuid}

    def list_rules(self, *, enabled_only=False):
        return [{"enabled_only": enabled_only}]


class FakeSensorRepository:
    def get_sensor_by_key(self, sensor_key, *, active_only=False):
        if sensor_key == "air_temperature" and active_only:
            return {"sensor_id": 4, "sensor_key": sensor_key}
        return None


class FakeActuatorRepository:
    def get_by_key(self, actuator_key, *, active_only=True):
        actuators = {
            "fan": {"actuator_id": 6, "actuator_type": "fan"},
            "flora_grow_pump": {
                "actuator_id": 1,
                "actuator_type": "dosing_pump",
            },
        }
        return actuators.get(actuator_key) if active_only else None


class SmartRuleServiceTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeSmartRuleRepository()
        self.service = SmartRuleService(
            smart_rule_repository=self.repository,
            sensor_repository=FakeSensorRepository(),
            actuator_repository=FakeActuatorRepository(),
        )

    def _definition(self, **overrides):
        result = {
            "name": "Ventilar por temperatura",
            "sensor_key": "air_temperature",
            "direction_key": "above",
            "threshold_value": "28.12345",
            "hysteresis": "1.5",
            "debounce_seconds": 30,
            "cooldown_seconds": 120,
            "freshness_seconds": 60,
            "priority": 80,
            "actuator_key": "fan",
            "active_state": 1,
            "inactive_state": 0,
            "is_enabled": True,
        }
        result.update(overrides)
        return result

    def test_create_resolves_keys_and_normalizes_values(self):
        result = self.service.create_rule(**self._definition())

        self.assertEqual(self.repository.created["sensor_id"], 4)
        self.assertEqual(self.repository.created["actuator_id"], 6)
        self.assertEqual(self.repository.created["actuator_type"], "fan")
        self.assertEqual(
            self.repository.created["threshold_value"],
            Decimal("28.1235"),
        )
        self.assertEqual(result["version"], 1)

    def test_dosing_actuator_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "dosificadoras"):
            self.service.create_rule(
                **self._definition(actuator_key="flora_grow_pump")
            )

    def test_states_must_be_distinct(self):
        with self.assertRaisesRegex(ValueError, "distintos"):
            self.service.create_rule(
                **self._definition(active_state=1, inactive_state=1)
            )

    def test_invalid_bounds_and_non_finite_values_are_rejected(self):
        for field, value in (
            ("debounce_seconds", 3601),
            ("freshness_seconds", 0),
            ("priority", 101),
            ("priority", 50.5),
            ("threshold_value", "NaN"),
            ("hysteresis", "-0.1"),
            ("active_state", 0.5),
        ):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    self.service.create_rule(**self._definition(**{field: value}))

    def test_update_forwards_optimistic_version(self):
        result = self.service.update_rule(
            "70000000-0000-4000-8000-000000000010",
            expected_version=3,
            **self._definition(),
        )

        self.assertEqual(self.repository.updated[2], 3)
        self.assertEqual(result["version"], 4)

    def test_boolean_strings_are_not_silently_accepted(self):
        with self.assertRaisesRegex(ValueError, "booleano"):
            self.service.create_rule(**self._definition(is_enabled="false"))

    def test_fractional_expected_version_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "entero positivo"):
            SmartRuleRepository._expected_version(1.5)


if __name__ == "__main__":
    unittest.main()
