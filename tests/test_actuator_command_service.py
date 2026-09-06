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

    def _command(
        self,
        command_key,
        *,
        actuator_key="fan",
        target_state=None,
        duration_ms=None,
    ):
        return {
            "actuator_command_id": 41,
            "command_uuid": "command-41",
            "actuator_key": actuator_key,
            "command_key": command_key,
            "target_state": target_state,
            "duration_ms": duration_ms,
            "status_key": self.status,
        }

    def create_set_state_command(self, actuator_key, target_state, **kwargs):
        return self._command(
            "set_state",
            actuator_key=actuator_key,
            target_state=target_state,
        )

    def create_run_for_command(self, actuator_key, duration_ms, **kwargs):
        return self._command(
            "run_for",
            actuator_key=actuator_key,
            duration_ms=duration_ms,
        )

    def mark_sent(self, command_uuid):
        self.status = "sent"
        return self._command("set_state")

    def mark_failed(self, command_uuid, message, **kwargs):
        self.status = "failed"
        self.restored_state = kwargs.get("restore_desired_state_to")
        return self._command("set_state")


class FakeEdgeGateway:
    def __init__(self, accepted=True):
        self.accepted = accepted
        self.calls = []

    def is_available(self):
        return True

    def submit_command(self, command):
        self.calls.append(dict(command))
        return self.accepted


class ActuatorCommandServiceTests(unittest.TestCase):
    def test_set_state_persists_then_marks_sent(self):
        repository = FakeActuatorRepository()
        gateway = FakeEdgeGateway()
        service = ActuatorCommandService(repository)

        result = service.request_set_state("fan", 1, gateway)

        self.assertTrue(result["accepted"])
        self.assertEqual(result["actuator_command_id"], 41)
        self.assertEqual(repository.status, "sent")
        self.assertEqual(gateway.calls[0]["command_uuid"], "command-41")
        self.assertEqual(gateway.calls[0]["command_key"], "set_state")

    def test_run_for_converts_seconds_to_milliseconds(self):
        repository = FakeActuatorRepository()
        gateway = FakeEdgeGateway()
        service = ActuatorCommandService(repository)

        service.request_run_for("fan", 12, gateway)

        self.assertEqual(gateway.calls[0]["duration_ms"], 12000)

    def test_rejection_marks_failed_and_preserves_command_identity(self):
        repository = FakeActuatorRepository()
        service = ActuatorCommandService(repository)

        with self.assertRaises(DispatchError) as context:
            service.request_set_state("fan", 1, FakeEdgeGateway(False))

        self.assertEqual(context.exception.actuator_command_id, 41)
        self.assertEqual(repository.status, "failed")
        self.assertEqual(repository.restored_state, 0)

    def test_safety_rejection_does_not_restore_previous_desired_state(self):
        repository = FakeActuatorRepository()
        service = ActuatorCommandService(repository)

        with self.assertRaises(DispatchError):
            service.request_set_state(
                "fan",
                0,
                FakeEdgeGateway(False),
                restore_desired_state_on_failure=False,
            )

        self.assertIsNone(repository.restored_state)


if __name__ == "__main__":
    unittest.main()
