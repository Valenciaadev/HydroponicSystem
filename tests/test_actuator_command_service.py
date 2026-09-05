import unittest

from services.actuator_command_service import ActuatorCommandService
from services.dispatch_error import DispatchError


class FakeActuatorRepository:
    def __init__(self):
        self.status = "pending"
        self.restored_state = None

    def get_by_key(self, actuator_key):
        return {
            "actuator_id": 6,
            "actuator_key": actuator_key,
            "desired_state": 0,
        }

    def _command(self, command_key):
        return {
            "actuator_command_id": 41,
            "command_uuid": "command-41",
            "command_key": command_key,
            "status_key": self.status,
        }

    def create_set_state_command(self, *args, **kwargs):
        return self._command("set_state")

    def create_run_for_command(self, *args, **kwargs):
        return self._command("run_for")

    def mark_sent(self, command_uuid):
        self.status = "sent"
        return self._command("set_state")

    def mark_failed(self, command_uuid, message, **kwargs):
        self.status = "failed"
        self.restored_state = kwargs.get("restore_desired_state_to")
        return self._command("set_state")


class FakeHardware:
    def __init__(self, accepted=True):
        self.accepted = accepted
        self.calls = []

    def isRunning(self):
        return True

    def set_actuator_state(self, actuator_key, state):
        self.calls.append(("set_state", actuator_key, state))
        return self.accepted

    def run_actuator_for(self, actuator_key, duration_ms):
        self.calls.append(("run_for", actuator_key, duration_ms))
        return self.accepted


class ActuatorCommandServiceTests(unittest.TestCase):
    def test_set_state_persists_then_marks_sent(self):
        repository = FakeActuatorRepository()
        hardware = FakeHardware()
        service = ActuatorCommandService(repository)

        result = service.request_set_state("fan", 1, hardware)

        self.assertTrue(result["accepted"])
        self.assertEqual(result["actuator_command_id"], 41)
        self.assertEqual(repository.status, "sent")
        self.assertEqual(hardware.calls, [("set_state", "fan", 1)])

    def test_run_for_converts_seconds_to_milliseconds(self):
        repository = FakeActuatorRepository()
        hardware = FakeHardware()
        service = ActuatorCommandService(repository)

        service.request_run_for("fan", 12, hardware)

        self.assertEqual(hardware.calls, [("run_for", "fan", 12000)])

    def test_rejection_marks_failed_and_preserves_command_identity(self):
        repository = FakeActuatorRepository()
        service = ActuatorCommandService(repository)

        with self.assertRaises(DispatchError) as context:
            service.request_set_state("fan", 1, FakeHardware(False))

        self.assertEqual(context.exception.actuator_command_id, 41)
        self.assertEqual(repository.status, "failed")
        self.assertEqual(repository.restored_state, 0)


if __name__ == "__main__":
    unittest.main()
