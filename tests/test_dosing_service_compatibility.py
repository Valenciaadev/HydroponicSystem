import unittest
from unittest.mock import Mock

from services.dosing_service import DosingService


class FakeNutrientRepository:
    def get_by_actuator_key(self, actuator_key):
        return {
            "nutrient_id": 1,
            "nutrient_key": "flora_grow",
            "name": "FloraGro",
            "actuator_key": actuator_key,
            "actuator_type": "dosing_pump",
        }


class FakeActuatorRepository:
    def __init__(self):
        self.command = None

    def create_run_for_command(self, actuator_key, duration_ms, **kwargs):
        self.command = {
            "actuator_command_id": 9,
            "command_uuid": "22222222-2222-4222-8222-222222222222",
            "actuator_key": actuator_key,
            "command_key": "run_for",
            "target_state": None,
            "duration_ms": duration_ms,
            "status_key": "pending",
        }
        return dict(self.command)

    def mark_sent(self, command_uuid):
        self.command["status_key"] = "sent"
        return dict(self.command)

    def mark_failed(self, command_uuid, message):
        self.command["status_key"] = "failed"


class FakeGateway:
    def __init__(self):
        self.commands = []

    def is_available(self):
        return True

    def submit_command(self, command):
        self.commands.append(dict(command))
        return True


class DosingServiceCompatibilityTests(unittest.TestCase):
    def test_manual_entry_point_delegates_to_general_request(self):
        service = DosingService(
            nutrient_repository=Mock(),
            actuator_repository=Mock(),
        )
        expected = {"accepted": True}
        service.request_dose = Mock(return_value=expected)

        result = service.request_manual_dose(
            "flora_grow_pump",
            "2.5",
            object(),
            requested_by_user_id=7,
        )

        self.assertIs(result, expected)
        service.request_dose.assert_called_once_with(
            "flora_grow_pump",
            "2.5",
            unittest.mock.ANY,
            requested_by_user_id=7,
        )

    def test_dose_uses_service_calibration_and_preserves_command_uuid(self):
        repository = FakeActuatorRepository()
        gateway = FakeGateway()
        service = DosingService(
            nutrient_repository=FakeNutrientRepository(),
            actuator_repository=repository,
        )

        result = service.request_manual_dose(
            "flora_grow_pump",
            "8.3",
            gateway,
            requested_by_user_id=7,
        )

        self.assertEqual(result["command"]["status_key"], "sent")
        self.assertEqual(gateway.commands[0]["duration_ms"], 3452)
        self.assertEqual(
            gateway.commands[0]["command_uuid"],
            "22222222-2222-4222-8222-222222222222",
        )


if __name__ == "__main__":
    unittest.main()
