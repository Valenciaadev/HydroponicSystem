import unittest

from hydrobox_edge.application.command_coordinator import CommandDispatch
from hydrobox_edge.application.desktop_command_ingress import (
    DesktopCommandIngress,
)
from hydrobox_edge.domain.commands import CommandOperation
from hydrobox_edge.domain.errors import ProtocolViolation


COMMAND_UUID = "22222222-2222-4222-8222-222222222222"


class FakeCoordinator:
    def __init__(self):
        self.calls = []

    async def submit(self, command, *, ttl_ms):
        self.calls.append((command, ttl_ms))
        return CommandDispatch(command.command_uuid, "received", True)


class DesktopCommandIngressTests(unittest.IsolatedAsyncioTestCase):
    async def test_maps_set_state_and_preserves_identity(self):
        coordinator = FakeCoordinator()
        ingress = DesktopCommandIngress(coordinator, ttl_ms=2_000)

        result = await ingress.submit(
            {
                "command_uuid": COMMAND_UUID,
                "actuator_key": "fan",
                "command_key": "set_state",
                "target_state": 0,
                "duration_ms": None,
            }
        )

        command, ttl_ms = coordinator.calls[0]
        self.assertEqual(result.command_uuid, COMMAND_UUID)
        self.assertEqual(command.operation, CommandOperation.SET_STATE)
        self.assertEqual(command.state, 0)
        self.assertEqual(ttl_ms, 2_000)

    async def test_maps_run_for_without_changing_duration(self):
        coordinator = FakeCoordinator()
        ingress = DesktopCommandIngress(coordinator)

        await ingress.submit(
            {
                "command_uuid": COMMAND_UUID,
                "actuator_key": "flora_micro_pump",
                "command_key": "run_for",
                "target_state": None,
                "duration_ms": 3452,
            }
        )

        command, _ = coordinator.calls[0]
        self.assertEqual(command.operation, CommandOperation.RUN_FOR)
        self.assertEqual(command.duration_ms, 3452)

    async def test_rejects_ambiguous_or_unsupported_shapes(self):
        ingress = DesktopCommandIngress(FakeCoordinator())
        invalid = (
            {
                "command_uuid": COMMAND_UUID,
                "actuator_key": "fan",
                "command_key": "set_state",
                "target_state": True,
                "duration_ms": None,
            },
            {
                "command_uuid": COMMAND_UUID,
                "actuator_key": "fan",
                "command_key": "run_for",
                "target_state": None,
                "duration_ms": 0,
            },
            {
                "command_uuid": COMMAND_UUID,
                "actuator_key": "fan",
                "command_key": "all_off",
            },
        )

        for payload in invalid:
            with self.subTest(payload=payload):
                with self.assertRaises(ProtocolViolation):
                    await ingress.submit(payload)


if __name__ == "__main__":
    unittest.main()
