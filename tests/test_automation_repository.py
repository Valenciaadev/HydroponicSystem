import unittest
from datetime import datetime, timedelta
from uuid import uuid4

from models.repositories.actuator_repository import ActuatorRepository
from models.repositories.automation_repository import AutomationRepository


class AutomationRepositoryIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.repository = AutomationRepository()
        self.actuator_repository = ActuatorRepository()
        self.fan = self.actuator_repository.get_by_key("fan")
        self.assertIsNotNone(self.fan)

    def _uuid(self):
        return str(uuid4())

    def _rule(self, **overrides):
        rule = {
            "rule_uuid": self._uuid(),
            "name": f"Automation test {self._uuid()}",
            "actuator_id": self.fan["actuator_id"],
            "nutrient_id": None,
            "action_key": "set_state",
            "target_state": 1,
            "duration_seconds": None,
            "amount_ml": None,
            "created_by_user_id": None,
            "is_enabled": False,
        }
        rule.update(overrides)
        return rule

    @staticmethod
    def _daily_schedule(next_run_at=None, **overrides):
        schedule = {
            "schedule_type": "daily",
            "once_at_utc": None,
            "time_of_day": "08:30:00",
            "timezone_name": "America/Mexico_City",
            "next_run_at": next_run_at,
            "misfire_grace_seconds": 300,
        }
        schedule.update(overrides)
        return schedule

    def test_crud_duplicate_and_soft_delete(self):
        original_input = self._rule()
        original = self.repository.create_rule(
            original_input,
            self._daily_schedule(),
        )

        self.assertEqual(original["rule_uuid"], original_input["rule_uuid"])
        self.assertEqual(original["version"], 1)
        self.assertEqual(original["weekdays"], [])
        self.assertFalse(original["is_enabled"])

        next_run = datetime(2026, 9, 7, 14, 30)
        updated_rule = dict(original_input)
        updated_rule.update(
            {
                "name": "Automation weekdays updated",
                "action_key": "run_for",
                "target_state": None,
                "duration_seconds": 120,
                "is_enabled": True,
            }
        )
        updated_schedule = self._daily_schedule(
            next_run_at=next_run,
            schedule_type="weekdays",
        )
        updated = self.repository.update_rule(
            original["rule_uuid"],
            updated_rule,
            updated_schedule,
            weekdays=[5, 1, 3, 3],
        )

        self.assertEqual(updated["action_key"], "run_for")
        self.assertEqual(updated["duration_seconds"], 120)
        self.assertEqual(updated["weekdays"], [1, 3, 5])
        self.assertTrue(updated["is_enabled"])
        self.assertEqual(updated["version"], 2)

        copy_uuid = self._uuid()
        copied = self.repository.duplicate_rule(
            original["rule_uuid"],
            "Automation copied",
            new_rule_uuid=copy_uuid,
        )

        self.assertEqual(copied["rule_uuid"], copy_uuid)
        self.assertEqual(copied["version"], 1)
        self.assertFalse(copied["is_enabled"])
        self.assertIsNone(copied["next_run_at"])
        self.assertEqual(copied["weekdays"], [1, 3, 5])

        deleted = self.repository.soft_delete(original["rule_uuid"])
        self.assertFalse(deleted["is_enabled"])
        self.assertIsNotNone(deleted["deleted_at"])
        self.assertIsNone(deleted["next_run_at"])
        self.assertEqual(deleted["version"], 3)
        self.assertIsNone(self.repository.get_rule(original["rule_uuid"]))
        self.assertIsNotNone(
            self.repository.get_rule(
                original["rule_uuid"],
                include_deleted=True,
            )
        )

    def test_create_rolls_back_when_schedule_is_invalid(self):
        rule = self._rule()
        invalid_schedule = self._daily_schedule(
            once_at_utc=datetime(2026, 9, 8, 12, 0),
        )

        with self.assertRaises(Exception):
            self.repository.create_rule(rule, invalid_schedule)

        self.assertIsNone(
            self.repository.get_rule(
                rule["rule_uuid"],
                include_deleted=True,
            )
        )

    def test_enable_disable_requires_a_cursor(self):
        rule = self.repository.create_rule(
            self._rule(),
            self._daily_schedule(),
        )

        with self.assertRaises(ValueError):
            self.repository.set_enabled(rule["rule_uuid"], True)

        next_run = datetime(2026, 9, 8, 14, 30)
        enabled = self.repository.set_enabled(
            rule["rule_uuid"],
            True,
            next_run_at=next_run,
        )
        self.assertTrue(enabled["is_enabled"])
        self.assertEqual(enabled["version"], 2)
        self.assertEqual(enabled["next_run_at"], next_run)

        disabled = self.repository.set_enabled(rule["rule_uuid"], False)
        self.assertFalse(disabled["is_enabled"])
        self.assertEqual(disabled["version"], 3)
        self.assertIsNone(disabled["next_run_at"])

    def test_claim_is_atomic_and_can_be_marked_dispatched(self):
        scheduled_for = datetime(2026, 9, 9, 14, 30)
        next_run = scheduled_for + timedelta(days=1)
        rule_input = self._rule(is_enabled=True)
        rule = self.repository.create_rule(
            rule_input,
            self._daily_schedule(next_run_at=scheduled_for),
        )

        due = self.repository.list_due(scheduled_for)
        self.assertIn(rule["rule_uuid"], [item["rule_uuid"] for item in due])

        execution = self.repository.claim_occurrence(
            rule["automation_rule_id"],
            scheduled_for,
            next_run_at=next_run,
            now=scheduled_for + timedelta(milliseconds=100),
        )
        self.assertEqual(execution["status_key"], "running")

        duplicate = self.repository.claim_occurrence(
            rule["automation_rule_id"],
            scheduled_for,
            next_run_at=next_run,
            now=scheduled_for + timedelta(milliseconds=200),
        )
        self.assertIsNone(duplicate)

        command = self.actuator_repository.create_set_state_command(
            "fan",
            1,
        )
        dispatched = self.repository.mark_dispatched(
            execution["execution_uuid"],
            command["actuator_command_id"],
            finished_at=scheduled_for + timedelta(seconds=1),
        )

        self.assertEqual(dispatched["status_key"], "dispatched")
        self.assertEqual(
            dispatched["actuator_command_id"],
            command["actuator_command_id"],
        )
        self.assertEqual(dispatched["command_status_key"], "pending")

    def test_misfire_is_skipped_without_command(self):
        scheduled_for = datetime(2026, 9, 10, 14, 30)
        rule = self.repository.create_rule(
            self._rule(is_enabled=True),
            self._daily_schedule(next_run_at=scheduled_for),
        )

        execution = self.repository.claim_occurrence(
            rule["automation_rule_id"],
            scheduled_for,
            next_run_at=scheduled_for + timedelta(days=1),
            now=scheduled_for + timedelta(minutes=10),
            skipped_reason="Ocurrencia fuera de la ventana de gracia.",
        )

        self.assertEqual(execution["status_key"], "skipped")
        self.assertIsNone(execution["started_at"])
        self.assertIsNotNone(execution["finished_at"])
        self.assertEqual(
            self.repository.get_execution(execution["execution_uuid"])[
                "status_key"
            ],
            "skipped",
        )

    def test_once_claim_disables_rule(self):
        scheduled_for = datetime(2026, 9, 11, 18, 0)
        rule = self.repository.create_rule(
            self._rule(is_enabled=True),
            {
                "schedule_type": "once",
                "once_at_utc": scheduled_for,
                "time_of_day": None,
                "timezone_name": None,
                "next_run_at": scheduled_for,
                "misfire_grace_seconds": 300,
            },
        )

        execution = self.repository.claim_occurrence(
            rule["automation_rule_id"],
            scheduled_for,
            next_run_at=scheduled_for + timedelta(days=1),
            now=scheduled_for,
        )
        self.assertIsNotNone(execution)

        refreshed = self.repository.get_rule(rule["rule_uuid"])
        self.assertFalse(refreshed["is_enabled"])
        self.assertEqual(refreshed["version"], 2)
        self.assertIsNone(refreshed["next_run_at"])

    def test_abandoned_running_is_failed_without_redispatch(self):
        scheduled_for = datetime(2026, 9, 12, 14, 30)
        rule = self.repository.create_rule(
            self._rule(is_enabled=True),
            self._daily_schedule(next_run_at=scheduled_for),
        )
        execution = self.repository.claim_occurrence(
            rule["automation_rule_id"],
            scheduled_for,
            next_run_at=scheduled_for + timedelta(days=1),
            now=scheduled_for,
        )

        affected = self.repository.fail_abandoned_running(
            scheduled_for + timedelta(minutes=1),
            failed_at=scheduled_for + timedelta(minutes=2),
        )
        self.assertGreaterEqual(affected, 1)

        failed = self.repository.get_execution(execution["execution_uuid"])
        self.assertEqual(failed["status_key"], "failed")
        self.assertIsNone(failed["actuator_command_id"])
        self.assertIn("no se redispara", failed["error_message"])


if __name__ == "__main__":
    unittest.main()
