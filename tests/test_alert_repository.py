from datetime import datetime, timedelta
import unittest
from uuid import uuid4

from models.repositories.alert_repository import (
    AlertConflictError,
    AlertNotFoundError,
    AlertRepository,
)
from models.repositories.user_repository import UserRepository
from services.alert_policy import AlertCondition


NOW = datetime(2026, 9, 24, 15, 0)


class AlertRepositoryIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.repository = AlertRepository()

    @staticmethod
    def _condition(subject_key=None):
        subject_key = subject_key or f"sensor-{uuid4()}"
        return AlertCondition(
            alert_key="sensor_out_of_range",
            severity_key="warning",
            subject_type="sensor",
            subject_key=subject_key,
            summary="Lectura fuera de rango",
            detail="La lectura de prueba está fuera del rango permitido.",
            occurred_at=NOW,
            correlation_uuid=str(uuid4()),
        )

    @staticmethod
    def _create_user():
        marker = uuid4().hex
        return UserRepository().create_user(
            first_name="Alert",
            paternal_last_name="Integration",
            maternal_last_name="Test",
            email=f"alert-{marker}@example.invalid",
            phone=f"{marker[:10]}",
            password_hash="$2b$12$integration-test-only",
            role_key="operator",
        )

    def test_open_repeat_cooldown_resolve_and_reopen(self):
        condition = self._condition()

        opened = self.repository.open_or_repeat(
            condition, evaluated_at=NOW, cooldown_seconds=300
        )
        suppressed = self.repository.open_or_repeat(
            condition,
            evaluated_at=NOW + timedelta(seconds=30),
            cooldown_seconds=300,
        )
        repeated = self.repository.open_or_repeat(
            condition,
            evaluated_at=NOW + timedelta(minutes=6),
            cooldown_seconds=300,
        )

        self.assertEqual(opened["event"]["event_key"], "opened")
        self.assertIsNone(suppressed["event"])
        self.assertEqual(repeated["event"]["event_key"], "repeated")
        self.assertEqual(repeated["alert"]["occurrence_count"], 2)
        self.assertIn(condition.dedupe_key, self.repository.active_dedupe_keys())

        resolved = self.repository.resolve(
            condition.dedupe_key, resolved_at=NOW + timedelta(minutes=7)
        )
        self.assertEqual(resolved["event"]["event_key"], "resolved")
        self.assertEqual(resolved["alert"]["status_key"], "resolved")
        self.assertNotIn(condition.dedupe_key, self.repository.active_dedupe_keys())

        reopened = self.repository.open_or_repeat(
            condition,
            evaluated_at=NOW + timedelta(minutes=8),
            cooldown_seconds=300,
        )
        self.assertEqual(reopened["event"]["event_key"], "opened")
        self.assertNotEqual(
            reopened["alert"]["alert_uuid"], opened["alert"]["alert_uuid"]
        )

    def test_human_acknowledgement_is_idempotent_and_does_not_resolve(self):
        first = self.repository.open_or_repeat(
            self._condition(), evaluated_at=NOW, cooldown_seconds=300
        )
        other = self.repository.open_or_repeat(
            self._condition(), evaluated_at=NOW, cooldown_seconds=300
        )
        user = self._create_user()
        key = f"alert-ack-{uuid4()}"

        acknowledged = self.repository.acknowledge(
            first["alert"]["alert_uuid"], user["id"], key,
            acknowledged_at=NOW + timedelta(seconds=1),
        )
        replay = self.repository.acknowledge(
            first["alert"]["alert_uuid"], user["id"], key,
            acknowledged_at=NOW + timedelta(seconds=2),
        )

        self.assertEqual(acknowledged["event"]["event_key"], "acknowledged")
        self.assertEqual(acknowledged["alert"]["status_key"], "acknowledged")
        self.assertFalse(acknowledged["idempotent_replay"])
        self.assertTrue(replay["idempotent_replay"])
        self.assertIsNone(replay["event"])
        self.assertIn(
            first["alert"]["dedupe_key"], self.repository.active_dedupe_keys()
        )

        with self.assertRaises(AlertConflictError):
            self.repository.acknowledge(
                other["alert"]["alert_uuid"], user["id"], key
            )
        with self.assertRaises(AlertConflictError):
            self.repository.acknowledge(
                first["alert"]["alert_uuid"], user["id"], f"other-{uuid4()}"
            )
        with self.assertRaises(AlertNotFoundError):
            self.repository.acknowledge(str(uuid4()), user["id"], f"missing-{uuid4()}")

    def test_notification_failure_can_be_retried_once_due(self):
        opened = self.repository.open_or_repeat(
            self._condition(), evaluated_at=NOW, cooldown_seconds=300
        )
        event_id = opened["event"]["alert_event_id"]
        failed = self.repository.record_notification_attempt(
            event_id,
            delivered=False,
            attempted_at=NOW,
            error_code="NOTIFIER_TEST_ERROR",
            retry_after_seconds=10,
        )

        self.assertEqual(failed["attempt_number"], 1)
        self.assertEqual(
            self.repository.list_retryable_notifications(
                due_at=NOW + timedelta(seconds=9)
            ),
            [],
        )
        retryable = self.repository.list_retryable_notifications(
            due_at=NOW + timedelta(seconds=10)
        )
        self.assertEqual(len(retryable), 1)
        self.assertEqual(retryable[0]["alert_event_id"], event_id)

        delivered = self.repository.record_notification_attempt(
            event_id,
            delivered=True,
            attempted_at=NOW + timedelta(seconds=10),
        )
        self.assertEqual(delivered["attempt_number"], 2)
        self.assertTrue(delivered["delivered"])
        self.assertEqual(
            self.repository.list_retryable_notifications(
                due_at=NOW + timedelta(minutes=1)
            ),
            [],
        )

    def test_fresh_install_snapshot_does_not_fabricate_sensor_or_device_data(self):
        snapshot = self.repository.load_evaluation_snapshot()

        self.assertEqual(snapshot["sensors"], [])
        self.assertEqual(snapshot["devices"], [])
        self.assertEqual(snapshot["commands"], [])
        self.assertEqual(snapshot["dosing"], [])
        self.assertEqual(snapshot["automation"], [])


if __name__ == "__main__":
    unittest.main()
