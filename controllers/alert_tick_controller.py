"""Process owner for periodic evaluation and human-review WRITE/join."""
from dataclasses import dataclass
import logging

from PyQt5.QtCore import QObject, QThread, QTimer, pyqtSignal

from config.logging_config import get_logger, log_event
from services.alert_service import AlertService
from services.alert_tick import AlertTickJob, AlertTickResult, _exception_type
from services.alert_review import AlertReviewJob, AlertReviewRequest, AlertReviewResult


LOGGER = get_logger(__name__)


@dataclass(frozen=True)
class AlertTickState:
    busy: bool
    closing: bool
    closed: bool
    last_result: AlertTickResult | None
    unconfirmed: int = 0
    notification_failed: int = 0
    reviewing: bool = False


class AlertTickController(QObject):
    """Qt-only admission; retain until shutdown_ready even without a login/view.

    There is no pending evaluation queue. A timer request while busy is not
    admitted, and neither a failed tick nor closing automatically retries it.
    Human review reserves the same admission slot before dispatch, then keeps
    it through worker join and Qt delivery, even if the page has been destroyed.
    """
    state_changed = pyqtSignal(object)
    tick_finished = pyqtSignal(object)
    review_finished = pyqtSignal(object, object)
    shutdown_ready = pyqtSignal(object)

    def __init__(self, service_factory=AlertService, *, parent=None,
                 interval_ms=30000, startup_ms=1000):
        super().__init__(parent)
        if not callable(service_factory):
            raise TypeError("Fresh alert service factory required")
        if type(interval_ms) is not int or interval_ms <= 0:
            raise ValueError("Invalid alert interval")
        if type(startup_ms) is not int or startup_ms < 0:
            raise ValueError("Invalid alert startup delay")
        self._factory = service_factory
        self._job = None
        self._last = self._error = None
        self._review = None
        self._review_job = None
        self._unconfirmed = self._notification_failed = 0
        self._started = self._closing = self._closed = self._delivering = False
        self._startup_ms = startup_ms
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.request_tick)
        self._startup = QTimer(self)
        self._startup.setSingleShot(True)
        self._startup.timeout.connect(self.request_tick)
        self._poll = QTimer(self)
        self._poll.setInterval(20)
        self._poll.timeout.connect(self._collect)

    @property
    def state(self):
        return AlertTickState(self._job is not None or self._delivering or self._review is not None,
                              self._closing, self._closed, self._last,
                              self._unconfirmed, self._notification_failed, self._review is not None)

    def stop_scheduler(self):
        if self._on_owner():
            self._startup.stop()
            self._timer.stop()

    def begin_review(self):
        if not self._on_owner() or self._closing or self.state.busy:
            return None
        lease = self._review = object()
        self.state_changed.emit(self.state)
        return lease  # Caller must recheck session/closing after this emission.

    def finish_review(self, lease, *, confirmed):
        if (not self._on_owner() or lease is None or lease is not self._review
                or self._review_job is not None or self._delivering):
            return False
        self._review = None
        if not confirmed:
            self._unconfirmed += 1
        self.state_changed.emit(self.state)
        self._finish_close()
        return True

    def submit_review(self, lease, request):
        if (not self._on_owner() or self._closing or lease is None or lease is not self._review
                or self._review_job is not None or self._delivering
                or type(request) is not AlertReviewRequest):
            return False
        try:
            job = AlertReviewJob(self._factory, request)
            job.start()
        except Exception as error:
            self._complete_review(AlertReviewResult(False, "ALERT_REVIEW_START_FAILED", _exception_type(error)))
            return True  # Admitted and delivered uncertain, not silently retryable.
        self._review_job = job
        self._poll.start()
        return True

    def _complete_review(self, result):
        lease = self._review
        self._unconfirmed += int(not result.confirmed)
        self._delivering = True
        try:
            if not result.confirmed:
                log_event(LOGGER, logging.WARNING, "desktop.alert.ack.failed",
                          component="alerts", operation="acknowledge", error_code=result.code,
                          exception_type=result.exception_type, outcome="unconfirmed")
            self.review_finished.emit(lease, result)
        finally:
            self._review = None
            self._delivering = False
        self.state_changed.emit(self.state)
        self._finish_close()

    def _on_owner(self):
        return QThread.currentThread() == self.thread()

    def start(self):
        if not self._on_owner() or self._started or self._closing:
            return False
        self._started = True
        self._timer.start()
        self._startup.start(self._startup_ms)
        return True

    def request_tick(self):
        if not self._on_owner() or self._closing or self.state.busy:
            return False
        try:
            job = AlertTickJob(self._factory)
            job.start()
        except Exception as error:
            self._deliver(AlertTickResult("unconfirmed", "ALERT_WORKER_START_FAILED",
                                          _exception_type(error)))
            return False
        self._job = job
        self._poll.start()
        self.state_changed.emit(self.state)
        return True

    def _collect(self):
        review = self._review_job
        if review is not None:
            result = review.collect()
            if result is not None:
                self._review_job = None
                self._poll.stop()
                self._complete_review(result)
            return
        job = self._job
        if job is None:
            return
        result = job.collect()
        if result is None:
            return
        self._job = None  # collect() joined the actual thread, not just its I/O.
        self._poll.stop()
        self._deliver(result)

    def _deliver(self, result):
        self._last = result
        self._unconfirmed += int(result.outcome != "completed")
        self._notification_failed += result.notification_failed
        self._delivering = True
        try:
            if result.outcome != "completed":
                signature = result.code, result.exception_type
                if signature != self._error:
                    log_event(LOGGER, logging.WARNING, "alerts.runtime.suspended",
                              component="alerts", operation="tick", error_code=result.code,
                              exception_type=result.exception_type, outcome="unconfirmed")
                self._error = signature
            else:
                if self._error is not None:
                    LOGGER.info("Evaluación de alertas reanudada.")
                self._error = None
                if any(result.counts().values()):
                    log_event(LOGGER, logging.INFO, "alerts.runtime.tick",
                              component="alerts", outcome="completed", **result.counts())
            self.tick_finished.emit(result)
        finally:
            self._delivering = False
        self.state_changed.emit(self.state)
        self._finish_close()

    def request_exit(self):
        if not self._on_owner() or self._closing:
            return False
        self._closing = True
        self.stop_scheduler()
        self.state_changed.emit(self.state)
        self._finish_close()
        return True

    def _finish_close(self):
        if not self._closing or self.state.busy or self._closed:
            return
        self._closed = True
        self._factory = None
        self._poll.stop()
        self.state_changed.emit(self.state)
        self.shutdown_ready.emit(self._last)
