from datetime import datetime, timedelta
import unittest

from services.alert_service import AlertService


NOW = datetime(2026, 9, 24, 12, 0)


class FakeRepository:
    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.active = {}
        self.attempts = []
        self.retryable = []
        self.next_id = 1

    def load_evaluation_snapshot(self):
        return self.snapshot

    def active_dedupe_keys(self):
        return set(self.active)

    def open_or_repeat(self, condition, *, evaluated_at, cooldown_seconds):
        current = self.active.get(condition.dedupe_key)
        if current is None:
            alert = {"alert_uuid": f"alert-{self.next_id}",
                     "dedupe_key": condition.dedupe_key,
                     "last_occurred_at": evaluated_at}
            self.next_id += 1
            self.active[condition.dedupe_key] = alert
            event = {"alert_event_id": self.next_id, "event_uuid": f"event-{self.next_id}",
                     "event_key": "opened", "occurred_at": evaluated_at}
            return {"alert": alert, "event": event}
        if evaluated_at - current["last_occurred_at"] >= timedelta(seconds=cooldown_seconds):
            current["last_occurred_at"] = evaluated_at
            event = {"alert_event_id": self.next_id, "event_uuid": f"event-{self.next_id}",
                     "event_key": "repeated", "occurred_at": evaluated_at}
            self.next_id += 1
            return {"alert": current, "event": event}
        return {"alert": current, "event": None}

    def resolve(self, dedupe_key, *, resolved_at):
        alert = self.active.pop(dedupe_key, None)
        if alert is None:
            return None
        event = {"alert_event_id": self.next_id, "event_uuid": f"event-{self.next_id}",
                 "event_key": "resolved", "occurred_at": resolved_at}
        self.next_id += 1
        return {"alert": alert, "event": event}

    def record_notification_attempt(self, event_id, **values):
        self.attempts.append((event_id, values))

    def list_retryable_notifications(self, **_values):
        return list(self.retryable)


class FailingNotifier:
    def __init__(self):
        self.fail = True

    def notify(self, _alert, _event):
        if self.fail:
            raise OSError("red no disponible")


class AlertServiceTests(unittest.TestCase):
    def _stale_snapshot(self):
        return {"sensors": [{"sensor_key": "ph", "value": 6,
                             "min_value": 5, "max_value": 7,
                             "captured_at": NOW - timedelta(minutes=6)}]}

    def test_opens_dedupes_after_cooldown_and_resolves(self):
        repository = FakeRepository(self._stale_snapshot())
        service = AlertService(repository, stale_after_seconds=300,
                               cooldown_seconds=300)
        first = service.tick(now=NOW)
        second = service.tick(now=NOW + timedelta(seconds=30))
        third = service.tick(now=NOW + timedelta(minutes=6))
        repository.snapshot["sensors"][0]["captured_at"] = NOW + timedelta(minutes=6)
        fourth = service.tick(now=NOW + timedelta(minutes=6, seconds=1))

        self.assertEqual(first["opened"], 1)
        self.assertEqual(second["opened"], 0)
        self.assertEqual(third["repeated"], 1)
        self.assertEqual(fourth["resolved"], 1)
        self.assertEqual(len(repository.attempts), 3)

    def test_notification_failure_is_recorded_without_losing_alert(self):
        repository = FakeRepository(self._stale_snapshot())
        notifier = FailingNotifier()
        service = AlertService(repository, notifier)
        summary = service.tick(now=NOW)

        self.assertEqual(summary["opened"], 1)
        self.assertEqual(summary["notification_failed"], 1)
        self.assertEqual(len(repository.active), 1)
        self.assertFalse(repository.attempts[0][1]["delivered"])
        self.assertEqual(repository.attempts[0][1]["error_code"], "NOTIFIER_OSERROR")


if __name__ == "__main__":
    unittest.main()
