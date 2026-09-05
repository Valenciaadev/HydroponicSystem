import unittest

from hydrobox_edge.domain.commands import CommandOperation, PhysicalCommand
from hydrobox_edge.domain.errors import ProtocolViolation
from hydrobox_edge.domain.telemetry import TelemetrySample, TelemetryStatus


COMMAND_UUID = "123e4567-e89b-42d3-a456-426614174000"


class DomainTests(unittest.TestCase):
    def test_command_shapes_are_mutually_exclusive(self) -> None:
        PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF).validate()
        PhysicalCommand(
            COMMAND_UUID, CommandOperation.RUN_FOR, actuator_key="water_pump", duration_ms=1000
        ).validate()
        PhysicalCommand(
            COMMAND_UUID, CommandOperation.SET_STATE, actuator_key="fan", state=0
        ).validate()
        with self.assertRaises(ProtocolViolation):
            PhysicalCommand(
                COMMAND_UUID, CommandOperation.ALL_OFF, actuator_key="fan"
            ).validate()
        with self.assertRaises(ProtocolViolation):
            PhysicalCommand(
                COMMAND_UUID, CommandOperation.RUN_FOR, actuator_key="fan", duration_ms=0
            ).validate()
        with self.assertRaises(ProtocolViolation):
            PhysicalCommand("00000000-0000-0000-0000-000000000000", CommandOperation.ALL_OFF).validate()

    def test_zero_is_valid_telemetry_but_missing_has_no_value(self) -> None:
        TelemetrySample("water_level", "cm", TelemetryStatus.OK, 10, value=0.0).validate()
        TelemetrySample(
            "water_level", "cm", TelemetryStatus.MISSING, 11, error_code="NO_ECHO"
        ).validate()
        with self.assertRaises(ProtocolViolation):
            TelemetrySample("water_level", "cm", TelemetryStatus.OK, 12).validate()
        with self.assertRaises(ProtocolViolation):
            TelemetrySample(
                "water_level", "cm", TelemetryStatus.MISSING, 13, value=0.0, error_code="NO_ECHO"
            ).validate()
        with self.assertRaises(ProtocolViolation):
            TelemetrySample("water_level", "percent", TelemetryStatus.OK, 14, value=0.0).validate()


if __name__ == "__main__":
    unittest.main()
