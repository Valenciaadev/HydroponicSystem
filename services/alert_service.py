from datetime import datetime, timedelta, timezone
import logging
import re

from config.logging_config import get_logger, log_event
from models.repositories.alert_repository import AlertRepository
from services.alert_policy import derive_alert_evaluation


LOGGER = get_logger(__name__)


class InAppAlertNotifier:
    """Publishing to Core makes the alert available to in-app pull clients."""

    def notify(self, alert, event):
        return None


class AlertService:
    def __init__(self, repository=None, notifier=None, *, stale_after_seconds=300,
                 cooldown_seconds=300):
        self.repository = repository or AlertRepository()
        self.notifier = notifier or InAppAlertNotifier()
        self.stale_after = timedelta(seconds=int(stale_after_seconds))
        self.cooldown_seconds = int(cooldown_seconds)
        if self.stale_after <= timedelta(0) or self.cooldown_seconds <= 0:
            raise ValueError("Los umbrales de alertas deben ser positivos.")

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).replace(tzinfo=None)

    def tick(self, *, now=None):
        now = now or self._now()
        snapshot = self.repository.load_evaluation_snapshot()
        evaluation = derive_alert_evaluation(
            snapshot, now_utc=now, stale_after=self.stale_after
        )
        active_keys = {condition.dedupe_key for condition in evaluation.active_conditions}
        summary = {"opened": 0, "repeated": 0, "resolved": 0,
                   "notified": 0, "notification_failed": 0}

        for condition in evaluation.active_conditions:
            result = self.repository.open_or_repeat(
                condition, evaluated_at=now, cooldown_seconds=self.cooldown_seconds
            )
            event = result.get("event")
            if event is None:
                continue
            summary[event["event_key"]] += 1
            self._deliver(result["alert"], event, now, summary)

        resolvable = (
            self.repository.active_dedupe_keys()
            & set(evaluation.evaluated_dedupe_keys)
            - active_keys
        )
        for dedupe_key in sorted(resolvable):
            result = self.repository.resolve(dedupe_key, resolved_at=now)
            if result is None:
                continue
            summary["resolved"] += 1
            self._deliver(result["alert"], result["event"], now, summary)

        self.retry_notifications(now=now, summary=summary)
        if any(summary.values()):
            log_event(LOGGER, logging.INFO, "alerts.tick.completed",
                      component="alerts", outcome="completed", **summary)
        return summary

    def acknowledge(self, alert_uuid, user_id, idempotency_key, *, now=None):
        result = self.repository.acknowledge(
            alert_uuid, user_id, idempotency_key,
            acknowledged_at=now or self._now(),
        )
        event = result.get("event")
        if event is not None:
            summary = {"notified": 0, "notification_failed": 0}
            self._deliver(result["alert"], event, now or self._now(), summary)
        return result

    def retry_notifications(self, *, now=None, summary=None):
        now = now or self._now()
        summary = summary if summary is not None else {
            "notified": 0, "notification_failed": 0
        }
        for item in self.repository.list_retryable_notifications(due_at=now):
            event = {
                "alert_event_id": item["alert_event_id"],
                "event_uuid": item["event_uuid"],
                "event_key": item["event_key"],
                "occurred_at": item["occurred_at"],
            }
            attempt = int(item["attempt_number"]) + 1
            self._deliver(item, event, now, summary, attempt_number=attempt)
        return summary

    def _deliver(self, alert, event, now, summary, *, attempt_number=1):
        try:
            self.notifier.notify(alert, event)
        except Exception as error:
            error_code = _error_code(error)
            delay = min(300, 2 ** min(attempt_number - 1, 8))
            self.repository.record_notification_attempt(
                event["alert_event_id"], delivered=False, attempted_at=now,
                error_code=error_code, retry_after_seconds=delay,
            )
            summary["notification_failed"] += 1
            log_event(LOGGER, logging.WARNING, "alert.notification.failed",
                      component="alerts", alert_uuid=alert.get("alert_uuid"),
                      event_uuid=event.get("event_uuid"), outcome="failed",
                      error_code=error_code)
            return

        self.repository.record_notification_attempt(
            event["alert_event_id"], delivered=True, attempted_at=now
        )
        summary["notified"] += 1


def _error_code(error):
    name = re.sub(r"[^A-Za-z0-9]+", "_", type(error).__name__).strip("_").upper()
    return ("NOTIFIER_" + (name or "ERROR"))[:64]
