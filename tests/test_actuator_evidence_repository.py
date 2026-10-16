import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from models.db_connection import connect_v2_db
from models.repositories.actuator_repository import ActuatorRepository


class ActuatorEvidenceRepositoryIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.repository = ActuatorRepository()
        self.original = self.repository.get_by_key("fan")
        self.command_uuids = []

    def tearDown(self):
        connection = connect_v2_db()
        cursor = connection.cursor()
        try:
            connection.start_transaction()
            for command_uuid in self.command_uuids:
                cursor.execute(
                    "DELETE FROM actuator_commands WHERE command_uuid = %s",
                    (command_uuid,),
                )
            cursor.execute(
                """
                UPDATE actuator_states
                SET desired_state = %s,
                    reported_state = %s,
                    availability_key = %s,
                    desired_changed_at = %s,
                    reported_at = %s,
                    last_seen_at = %s
                WHERE actuator_id = %s
                """,
                (
                    self.original["desired_state"],
                    self.original["reported_state"],
                    self.original["availability_key"],
                    self.original["desired_changed_at"],
                    self.original["reported_at"],
                    self.original["last_seen_at"],
                    self.original["actuator_id"],
                ),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def _set_state_command(self):
        command = self.repository.create_set_state_command(
            "fan", 1 - int(self.original["desired_state"])
        )
        self.command_uuids.append(command["command_uuid"])
        return command

    def _state_at(self, state, at):
        with patch.object(self.repository, "_utc_now_naive", return_value=at):
            command = self.repository.create_set_state_command("fan", state)
        self.command_uuids.append(command["command_uuid"])
        return command

    def test_failed_older_off_cannot_restore_over_newer_off_with_distinct_timestamp(self):
        # Same target is the important case: desired_state alone cannot protect
        # the later OFF. Exercise the real repository's timestamp condition.
        base = datetime(2026, 9, 4, 12)
        self._state_at(1, base)
        old = self._state_at(0, base + timedelta(microseconds=1))
        newer = self._state_at(0, base + timedelta(microseconds=2))
        before = self.repository.get_by_key("fan")
        failed = self.repository.mark_failed(
            old["command_uuid"], "synthetic rejection", restore_desired_state_to=1,
        )
        after = self.repository.get_by_key("fan")
        self.assertEqual(failed["status_key"], "failed")
        self.assertEqual(after["desired_state"], 0)
        self.assertEqual(after["desired_changed_at"], newer["requested_at"])
        self.assertEqual(after["reported_state"], before["reported_state"])
        self.assertEqual(after["reported_at"], before["reported_at"])
        self.assertEqual(self.repository.get_command_by_uuid(newer["command_uuid"])["status_key"], "pending")

    def test_failed_current_off_can_restore_previous_intent_without_reported_evidence(self):
        base = datetime(2026, 9, 4, 13)
        self._state_at(1, base)
        command = self._state_at(0, base + timedelta(microseconds=1))
        before = self.repository.get_by_key("fan")
        failed_at = base + timedelta(microseconds=2)
        with patch.object(self.repository, "_utc_now_naive", return_value=failed_at):
            self.repository.mark_failed(
                command["command_uuid"], "synthetic rejection", restore_desired_state_to=1,
            )
        after = self.repository.get_by_key("fan")
        self.assertEqual(after["desired_state"], 1)
        self.assertEqual(after["desired_changed_at"], failed_at)
        self.assertEqual(after["reported_state"], before["reported_state"])
        self.assertEqual(after["reported_at"], before["reported_at"])

    def test_failed_system_off_without_restore_keeps_off_intent_and_no_physical_claim(self):
        base = datetime(2026, 9, 4, 14)
        self._state_at(1, base)
        command = self._state_at(0, base + timedelta(microseconds=1))
        before = self.repository.get_by_key("fan")
        self.repository.mark_failed(command["command_uuid"], "synthetic rejection")
        after = self.repository.get_by_key("fan")
        self.assertEqual(after["desired_state"], 0)
        self.assertEqual(after["desired_changed_at"], command["requested_at"])
        self.assertEqual(after["reported_state"], before["reported_state"])
        self.assertEqual(after["reported_at"], before["reported_at"])

    def test_completed_ack_does_not_infer_reported_state(self):
        command = self._set_state_command()
        before = self.repository.get_by_key("fan")
        self.repository.mark_sent(command["command_uuid"])
        completed = self.repository.mark_acknowledged(command["command_uuid"])
        after_ack = self.repository.get_by_key("fan")

        self.assertEqual(completed["status_key"], "acknowledged")
        self.assertEqual(after_ack["reported_state"], before["reported_state"])
        self.assertEqual(after_ack["reported_at"], before["reported_at"])

        evidence_at = datetime.now(timezone.utc)
        projected = self.repository.record_reported_state(
            "fan",
            command["target_state"],
            evidence_at=evidence_at,
            command_uuid=command["command_uuid"],
        )
        self.assertEqual(projected["reported_state"], command["target_state"])
        self.assertEqual(projected["availability_key"], "online")

    def test_state_projection_is_idempotent_and_rejects_regression(self):
        command = self._set_state_command()
        latest = datetime.now(timezone.utc)
        initial = self.repository.record_reported_state(
            "fan", 1, evidence_at=latest, command_uuid=command["command_uuid"]
        )
        duplicate = self.repository.record_reported_state(
            "fan", 1, evidence_at=latest, command_uuid=command["command_uuid"]
        )
        stale = self.repository.record_reported_state(
            "fan",
            0,
            evidence_at=latest - timedelta(seconds=1),
            command_uuid=command["command_uuid"],
        )

        self.assertEqual(duplicate["reported_state"], initial["reported_state"])
        self.assertEqual(stale["reported_state"], initial["reported_state"])
        with self.assertRaisesRegex(ValueError, "conflictiva"):
            self.repository.record_reported_state(
                "fan", 0, evidence_at=latest, command_uuid=command["command_uuid"]
            )

    def test_expired_is_terminal_and_idempotent(self):
        command = self.repository.create_run_for_command("fan", 1000)
        self.command_uuids.append(command["command_uuid"])
        self.repository.mark_sent(command["command_uuid"])
        first = self.repository.mark_expired(
            command["command_uuid"], "Edge/Arduino: COMMAND_EXPIRED"
        )
        second = self.repository.mark_expired(command["command_uuid"])

        self.assertEqual(first["status_key"], "expired")
        self.assertEqual(second["status_key"], "expired")

        with self.assertRaisesRegex(ValueError, "pending/sent"):
            self.repository.mark_acknowledged(command["command_uuid"])

    def test_late_completed_ack_can_finish_a_sent_command(self):
        command = self._set_state_command()
        self.repository.mark_sent(command["command_uuid"])
        evidence_at = datetime.now(timezone.utc) + timedelta(milliseconds=1)
        completed = self.repository.mark_acknowledged(
            command["command_uuid"],
            acknowledged_at=evidence_at,
        )

        self.assertEqual(completed["status_key"], "acknowledged")
        self.assertEqual(
            completed["acknowledged_at"],
            evidence_at.replace(tzinfo=None),
        )


if __name__ == "__main__":
    unittest.main()
