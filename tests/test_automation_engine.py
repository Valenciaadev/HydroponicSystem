import unittest
from datetime import datetime, timedelta

from services.automation_engine import AutomationEngine
from services.dispatch_error import DispatchError


class FakeAutomationRepository:
    def __init__(self, rules):
        self.rules = rules
        self.claimed = []
        self.dispatched = []
        self.failed = []

    def list_due(self, now, limit=100):
        return self.rules

    def claim_occurrence(self, rule_id, scheduled_for, **kwargs):
        execution = {
            "execution_uuid": f"execution-{rule_id}",
            "status_key": "skipped" if kwargs.get("skipped_reason") else "running",
        }
        self.claimed.append((rule_id, scheduled_for, kwargs))
        return execution

    def mark_dispatched(self, execution_uuid, command_id, **kwargs):
        self.dispatched.append((execution_uuid, command_id, kwargs))

    def mark_failed(self, execution_uuid, message, **kwargs):
        self.failed.append((execution_uuid, message, kwargs))

    def fail_abandoned_running(self, started_before, *, failed_at):
        return 2


class FakeAutomationService:
    def next_after(self, rule, *, after_utc):
        return after_utc + timedelta(days=1)


class FakeCommandService:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def request_set_state(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.error:
            raise self.error
        return {"actuator_command_id": 91}

    request_run_for = request_set_state


class FakeDosingService:
    def request_dose(self, *args, **kwargs):
        return {"command": {"actuator_command_id": 92}}


def rule(scheduled_for, **overrides):
    value = {
        "automation_rule_id": 1,
        "next_run_at": scheduled_for,
        "misfire_grace_seconds": 300,
        "schedule_type": "daily",
        "once_at_utc": None,
        "time_of_day": "08:00:00",
        "timezone_name": "UTC",
        "weekdays": [],
        "action_key": "set_state",
        "actuator_key": "fan",
        "target_state": 1,
        "duration_seconds": None,
        "amount_ml": None,
    }
    value.update(overrides)
    return value


class AutomationEngineTests(unittest.TestCase):
    def _engine(self, repository, command_service=None):
        return AutomationEngine(
            lambda: object(),
            automation_repository=repository,
            automation_service=FakeAutomationService(),
            actuator_command_service=command_service or FakeCommandService(),
            dosing_service=FakeDosingService(),
        )

    def test_due_occurrence_is_claimed_and_dispatched(self):
        now = datetime(2026, 9, 4, 12, 0)
        repository = FakeAutomationRepository([rule(now)])
        summary = self._engine(repository).tick(now=now)

        self.assertEqual(summary["claimed"], 1)
        self.assertEqual(summary["dispatched"], 1)
        self.assertEqual(repository.dispatched[0][1], 91)

    def test_misfire_is_skipped_and_cursor_advances_from_now(self):
        now = datetime(2026, 9, 4, 12, 0)
        scheduled_for = now - timedelta(minutes=10)
        repository = FakeAutomationRepository([rule(scheduled_for)])
        summary = self._engine(repository).tick(now=now)

        self.assertEqual(summary["skipped"], 1)
        claim_kwargs = repository.claimed[0][2]
        self.assertIn("misfire", claim_kwargs["skipped_reason"])
        self.assertEqual(claim_kwargs["next_run_at"], now + timedelta(days=1))
        self.assertEqual(repository.dispatched, [])

    def test_dispatch_failure_links_persisted_command(self):
        now = datetime(2026, 9, 4, 12, 0)
        repository = FakeAutomationRepository([rule(now)])
        error = DispatchError(
            "adapter rejected",
            command={"actuator_command_id": 93},
        )
        with self.assertLogs(
            "hydrobox.services.automation_engine",
            level="WARNING",
        ) as logs:
            summary = self._engine(
                repository,
                FakeCommandService(error),
            ).tick(now=now)

        self.assertEqual(summary["failed"], 1)
        self.assertEqual(repository.failed[0][2]["actuator_command_id"], 93)
        self.assertIn("execution-1", logs.output[0])

    def test_recovery_is_conservative(self):
        now = datetime(2026, 9, 4, 12, 0)
        repository = FakeAutomationRepository([])
        affected = self._engine(repository).recover_abandoned(
            now=now,
            age_seconds=120,
        )
        self.assertEqual(affected, 2)


if __name__ == "__main__":
    unittest.main()
