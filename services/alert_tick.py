"""Isolated periodic alert evaluation; no Qt, widgets or shared service objects."""
from dataclasses import dataclass
import re
from threading import Thread

from services.alert_service import AlertService


COUNT_KEYS = ("opened", "repeated", "resolved", "notified", "notification_failed")


def _exception_type(error):
    # Never render the exception or carry its args/traceback to another thread.
    return re.sub(r"[^A-Za-z0-9_]", "_", type(error).__name__)[:64] or "Error"


@dataclass(frozen=True)
class AlertTickResult:
    outcome: str
    code: str = ""
    exception_type: str = ""
    opened: int = 0
    repeated: int = 0
    resolved: int = 0
    notified: int = 0
    notification_failed: int = 0

    def counts(self):
        return {key: getattr(self, key) for key in COUNT_KEYS}


def evaluate_alert_tick(service_factory=AlertService):
    """Create/use/drop fresh resources on the caller's worker, never a GUI service.

    Core repositories already open and close a connection per operation. Keep
    AlertService's transactions, cooldowns and notification retry policy intact.
    An exception may follow committed work: report uncertainty, not rollback.
    """
    try:
        service = service_factory()
        if not service.repository.is_schema_ready():
            return AlertTickResult("unavailable", "ALERT_SCHEMA_UNAVAILABLE")
        summary = service.tick()
        if (type(summary) is not dict or set(summary) != set(COUNT_KEYS)
                or any(type(summary[key]) is not int or summary[key] < 0 for key in COUNT_KEYS)):
            return AlertTickResult("unconfirmed", "ALERT_SUMMARY_INVALID")
        return AlertTickResult("completed", **summary)
    except Exception as error:
        return AlertTickResult("unconfirmed", "ALERT_TICK_UNCONFIRMED", _exception_type(error))


class AlertTickJob:
    """One non-daemon job with no Qt reference, queue, abort or automatic retry.

    The process owner must retain/join this job before quitting. Its factory must
    not capture a widget, existing connection, or already constructed service.
    """
    def __init__(self, service_factory):
        self._factory = service_factory
        self._result = AlertTickResult("unconfirmed", "ALERT_WORKER_ABORTED")
        self._thread = Thread(target=self._run, name="hydrobox-alert-tick", daemon=False)

    def start(self):
        try:
            self._thread.start()
        except Exception:
            self._factory = None
            raise

    def _run(self):
        try:
            self._result = evaluate_alert_tick(self._factory)
        except BaseException:
            # A worker-only SystemExit must not strand the process owner in busy.
            # The prefilled result remains uncertain, never a successful tick.
            pass
        finally:
            self._factory = None

    def collect(self):
        """Return only after the actual thread ended; never block a live GUI."""
        if self._thread.is_alive():
            return None
        self._thread.join(0)
        return self._result
