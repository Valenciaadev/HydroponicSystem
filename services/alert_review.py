"""One retained human-review WRITE with fresh worker resources; no Qt state."""
from dataclasses import dataclass
from threading import Thread
from uuid import UUID

from services.alert_tick import _exception_type


@dataclass(frozen=True)
class AlertReviewRequest:
    alert_uuid: str
    user_id: int
    idempotency_key: str

    def __post_init__(self):
        if type(self.alert_uuid) is not str or len(self.alert_uuid) != 36:
            raise ValueError("Invalid alert review identity")
        UUID(self.alert_uuid)
        if type(self.user_id) is not int or self.user_id <= 0:
            raise ValueError("Invalid alert review actor")
        if (type(self.idempotency_key) is not str
                or not 8 <= len(self.idempotency_key) <= 128
                or not all(c.isascii() and (c.isalnum() or c in "_-.") for c in self.idempotency_key)):
            raise ValueError("Invalid alert review request key")


@dataclass(frozen=True)
class AlertReviewResult:
    confirmed: bool
    code: str = ""
    exception_type: str = ""


def evaluate_alert_review(factory, request):
    try:
        service = factory()  # Never receive an existing Qt-created service.
        # Preserve acknowledge's existing transaction/notifier semantics. Its
        # return can contain private rows: do not retain or deliver those rows.
        service.acknowledge(request.alert_uuid, request.user_id, request.idempotency_key)
        return AlertReviewResult(True)
    except Exception as error:
        # A transaction may have committed before notifier/tracking failed.
        return AlertReviewResult(False, "ALERT_REVIEW_UNCONFIRMED", _exception_type(error))


class AlertReviewJob:
    def __init__(self, factory, request):
        if not callable(factory) or type(request) is not AlertReviewRequest:
            raise TypeError("Fresh review factory and frozen request required")
        self._factory, self._request = factory, request
        self._result = AlertReviewResult(False, "ALERT_REVIEW_ABORTED")
        self._thread = Thread(target=self._run, name="hydrobox-alert-review", daemon=False)

    def start(self):
        try:
            self._thread.start()
        except Exception:
            self._factory = self._request = None
            raise

    def _run(self):
        try:
            self._result = evaluate_alert_review(self._factory, self._request)
        except BaseException:
            pass  # Keep the prefilled uncertain result; never strand shutdown.
        finally:
            self._factory = self._request = None

    def collect(self):
        if self._thread.is_alive():
            return None
        self._thread.join(0)
        return self._result
