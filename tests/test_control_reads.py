"""Pure READ projection; synthetic repository only, no DB configuration."""
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import Mock
from uuid import uuid4

from services.control_executor import SAFE_OFF_KEYS
from services.control_reads import read_control_state


def rows():
    return [dict(actuator_key=key, desired_state=0, reported_state=None,
                 availability_key="unknown", error_message="private SQL") for key in SAFE_OFF_KEYS]


class ControlReadTests(unittest.TestCase):
    def setUp(self):
        self.repository = Mock()
        self.repository.list_actuators.return_value = rows()
        self.repository.list_latest_commands_by_actuator.return_value = {}
        self.factory = Mock(return_value=self.repository)

    def test_six_rows_are_frozen_canonical_and_do_not_expose_private_fields(self):
        result = read_control_state(self.factory)
        self.assertEqual(result.code, "")
        self.assertEqual(tuple(row.actuator_key for row in result.actuators), SAFE_OFF_KEYS)
        self.assertNotIn("private", repr(result))
        self.assertTrue(all(row.reported_state is None and row.command.key == "unknown" for row in result.actuators))
        with self.assertRaises(FrozenInstanceError):
            result.actuators[0].desired_state = 1
        self.repository.list_actuators.assert_called_once_with(active_only=False)

    def test_real_projection_preserves_sent_not_ack_and_zero_and_utc(self):
        row = self.repository.list_actuators.return_value[0]
        row.update(desired_state=1, reported_state=0, availability_key="online",
                   reported_at=datetime(2020, 1, 1, 5, tzinfo=timezone(timedelta(hours=-6))))
        command_uuid = str(uuid4())
        self.repository.list_latest_commands_by_actuator.return_value = {
            row["actuator_key"]: dict(command_uuid=command_uuid, status_key="sent",
                                      error_message="private", requested_by_user_id=99),
        }
        result = read_control_state(self.factory)
        projected = result.actuators[0]
        self.assertEqual((projected.desired_state, projected.reported_state, projected.command.key), (1, 0, "sent"))
        self.assertEqual(projected.reported_at, datetime(2020, 1, 1, 11, tzinfo=timezone.utc))
        self.assertEqual(projected.command_uuid, command_uuid)
        self.assertNotIn("private", repr(result))

    def test_missing_duplicate_and_invalid_rows_fail_whole_read_not_partial_success(self):
        invalid = [rows()[:-1], rows() + [rows()[0]], None]
        for field, value in (("desired_state", True), ("reported_state", "1"),
                             ("availability_key", "private"), ("reported_at", "private")):
            values = rows()
            values[0][field] = value
            invalid.append(values)
        for values in invalid:
            with self.subTest(values=type(values).__name__):
                self.repository.list_actuators.return_value = values
                result = read_control_state(self.factory)
                self.assertEqual(result.code, "READ_UNCONFIRMED")
                self.assertEqual(result.actuators, ())

    def test_invalid_command_identity_or_time_never_crosses_boundary(self):
        for values in (dict(command_uuid="private"), dict(command_uuid=str(uuid4()), sent_at=object())):
            self.repository.list_latest_commands_by_actuator.return_value = {SAFE_OFF_KEYS[0]: values}
            self.assertEqual(read_control_state(self.factory).code, "READ_UNCONFIRMED")

    def test_private_factory_or_query_error_is_only_constant_code_without_retry(self):
        for target in (self.factory, self.repository.list_actuators,
                       self.repository.list_latest_commands_by_actuator):
            with self.subTest(target=target):
                target.side_effect = RuntimeError("private password SELECT")
                before = target.call_count
                result = read_control_state(self.factory)
                self.assertEqual(result.code, "READ_UNCONFIRMED")
                self.assertEqual(target.call_count, before + 1)
                self.assertNotIn("private", repr(result))
                target.side_effect = None

    def test_unknown_command_status_is_constant_unknown_not_free_text(self):
        self.repository.list_latest_commands_by_actuator.return_value = {
            SAFE_OFF_KEYS[0]: dict(command_uuid=str(uuid4()), status_key="private"),
        }
        result = read_control_state(self.factory)
        self.assertEqual(result.code, "")
        self.assertEqual(result.actuators[0].command.key, "unknown")
        self.assertNotIn("private", repr(result))


if __name__ == "__main__":
    unittest.main()
