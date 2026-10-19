"""Process-retained Qt PDF reservation/admission and joined outcomes."""
from dataclasses import dataclass
import weakref

from PyQt5 import sip
from PyQt5.QtCore import QObject, QThread, QTimer, pyqtSignal

from views.history_pdf_job import FILTERS, PDFExportJob, PDFExportRequest, PDFExportResult, _error_type


@dataclass(frozen=True)
class PDFContext:
    serial: int
    generation: int
    filter_name: str


@dataclass(frozen=True)
class PDFControllerState:
    busy: bool
    phase: str
    closing: bool
    closed: bool
    unconfirmed: int
    cleanup_failed: int
    diagnostic_failed: int


@dataclass(frozen=True)
class _Scope:
    context: PDFContext
    session: object
    page: object  # Weak reference, never a QWidget in a job/renderer.
    destroyed: object


class HistoryPDFController(QObject):
    """ONE instance is retained by the process runtime until closed.

    session_provider is a trusted Qt getter of an issued opaque session token,
    new on EVERY login, not an actor ID. This is not authentication/role policy.
    render must be a pure port, never a widget-bound method or a DB connection.
    Pages must invalidate context BEFORE hide/filter/manual refresh/logout;
    destruction also invalidates. Automatic READs preserve the click-time PDF
    source. The view checks its export intent before submit/admit and
    can_present again in the result handler. No destination I/O occurs on Qt.
    """
    state_changed = pyqtSignal(object)
    ready = pyqtSignal(object)  # Exact reservation, offered only once.
    finished = pyqtSignal(object, object)
    shutdown_ready = pyqtSignal(object)

    def __init__(self, session_provider, render, *, parent=None):
        super().__init__(parent)
        if (not callable(session_provider) or not callable(render)
                or isinstance(getattr(render, '__self__', None), QObject)):
            raise TypeError('Trusted session getter and pure renderer required')
        self._provider, self._render = session_provider, render
        self._scope = self._lease = self._lease_context = self._job = None
        self._last_result = self._sent_state = None
        self._serial = self._unconfirmed = self._cleanup_failed = self._diagnostic_failed = 0
        self._closing = self._closed = self._delivering = self._polling = False
        self._ready_offered = False
        self._poll = QTimer(self)
        self._poll.setInterval(20)
        self._poll.timeout.connect(self._collect)

    def _assert_thread(self):
        if QThread.currentThread() != self.thread():
            raise RuntimeError('HistoryPDFController requires its Qt thread')

    @property
    def state(self):
        self._assert_thread()
        phase = ('delivering' if self._delivering else self._job.state.phase if self._job is not None
                 else 'selecting' if self._lease is not None else 'closed' if self._closed else 'idle')
        return PDFControllerState(self._lease is not None, phase, self._closing, self._closed,
                                  self._unconfirmed, self._cleanup_failed, self._diagnostic_failed)

    @property
    def last_result(self):
        """Bounded process outcome, NOT an instruction to show it in a new view."""
        self._assert_thread()
        return self._last_result

    def _notify(self):
        state = self.state
        if state != self._sent_state:
            self._sent_state = state
            self.state_changed.emit(state)

    def _current(self, context):
        scope = self._scope
        if self._closing or scope is None or scope.context is not context:
            return False
        try:
            session = self._provider()
            page = scope.page()
            current = (not sip.isdeleted(self) and not self._closing and self._scope is scope
                       and session is scope.session and page is not None and not sip.isdeleted(page))
        except Exception:
            current = False  # Do not expose provider errors or infer another identity.
        if not current and self._scope is scope:
            self._retire_scope()  # Every observed stale boundary is irreversible.
        return current

    def _retire_scope(self):
        scope, self._scope = self._scope, None
        if scope is None:
            return
        page = scope.page()
        if page is not None and not sip.isdeleted(page):
            try:
                page.destroyed.disconnect(scope.destroyed)
            except (TypeError, RuntimeError):
                pass  # Already disconnected/retired; never prevent invalidation.
        if self._lease_context is scope.context and self._job is not None:
            self._job.cancel()  # False after admission; keep real work and slot.

    def bind_context(self, session, page, generation, filter_name):
        self._assert_thread()
        if self._closing:
            return None
        if (session is None or isinstance(session, (str, bytes, int, float, tuple, QObject))
                or not isinstance(page, QObject) or sip.isdeleted(page) or page.thread() != self.thread()
                or type(generation) is not int or generation < 0
                or type(filter_name) is not str or filter_name not in FILTERS):
            raise ValueError('Issued session, live page and exact history context required')
        self._retire_scope()
        self._serial += 1
        context = PDFContext(self._serial, generation, filter_name)
        destroyed = lambda *_: self.invalidate(context)
        self._scope = _Scope(context, session, weakref.ref(page), destroyed)
        page.destroyed.connect(destroyed)
        if not self._current(context):
            self.invalidate(context)
            return None
        self._notify()
        if self._current(context):
            return context
        self.invalidate(context)
        return None

    def invalidate(self, context):
        self._assert_thread()
        if self._scope is None or self._scope.context is not context:
            return False
        self._retire_scope()
        self._notify()
        return True  # Selector reservation remains until its caller returns.

    def invalidate_current(self):
        """Root session boundary; never release another caller's reservation."""
        self._assert_thread()
        return self.invalidate(self._scope.context) if self._scope is not None else False

    def _matches(self, lease, context):
        # Provider may process events: compare reservation AGAIN after its call.
        return (self._current(context) and lease is not None and lease is self._lease
                and context is self._lease_context)

    def reserve(self, context):
        self._assert_thread()
        if not self._current(context) or self.state.busy:
            return None
        lease = self._lease = object()
        self._lease_context = context
        self._notify()
        if not self.reservation_current(lease, context):
            self.release(lease)  # No selector has opened yet; exact lease only.
            return None
        return lease

    def reservation_current(self, lease, context):
        self._assert_thread()
        return self._matches(lease, context) and self._job is None and not self._delivering

    def release(self, lease):
        self._assert_thread()
        if lease is None or lease is not self._lease or self._job is not None or self._delivering:
            return False
        self._lease = self._lease_context = None
        self._notify()
        self._finish_close()
        return True

    def submit(self, lease, context, request):
        self._assert_thread()
        if (type(context) is not PDFContext or type(request) is not PDFExportRequest
                or request.filter_name != context.filter_name
                or not self.reservation_current(lease, context)):
            return False
        self._ready_offered = False
        try:
            job = PDFExportJob(request, self._render)
        except Exception as error:
            self._deliver(PDFExportResult(False, False, 'PDF_START_FAILED', _error_type(error)))
            return True
        self._job = job  # Retain BEFORE start, including immediate terminal failure.
        job.start()
        self._poll.start()
        self._notify()
        return True

    def admit(self, lease, context):
        self._assert_thread()
        if not self._matches(lease, context) or self._job is None or self._delivering:
            return False
        admitted = self._job.admit()  # No emit/event loop between guard and permission.
        self._notify()
        return admitted

    def can_present(self, lease, context):
        self._assert_thread()
        return self._matches(lease, context) and self._delivering

    def presentation_failed(self, lease):
        """Bounded UI diagnostic, no Qt filesystem logging or save retry."""
        self._assert_thread()
        if lease is None or lease is not self._lease:
            return False
        self._diagnostic_failed += 1
        self._notify()
        return True

    def _collect(self):
        self._assert_thread()
        if self._polling or self._job is None:
            return
        self._polling = True
        try:
            job, lease, context = self._job, self._lease, self._lease_context
            if not self._matches(lease, context):
                if self._scope is not None and self._scope.context is context:
                    self._retire_scope()  # An observed stale context cannot revive.
                job.cancel()
            result = job.collect()
            if result is not None:
                self._job = None  # Actual thread joined before delivery/free slot.
                self._poll.stop()
                self._deliver(result)
                return
            if job.state.phase == 'ready' and not self._ready_offered:
                self._ready_offered = True
                if self._matches(lease, context):
                    self.ready.emit(lease)
                if not self._matches(lease, context):
                    job.cancel()
            self._notify()
        finally:
            self._polling = False

    def _deliver(self, result):
        lease, context = self._lease, self._lease_context
        self._last_result = result
        self._unconfirmed += int(not result.saved and not result.cancelled)
        self._cleanup_failed += int(result.cleanup_failed)
        self._diagnostic_failed += int(result.diagnostic_failed)
        self._delivering = True
        try:
            if self._matches(lease, context):
                self.finished.emit(lease, result)
        finally:
            self._lease = self._lease_context = None
            self._delivering = False
        self._notify()
        self._finish_close()

    def request_exit(self):
        self._assert_thread()
        if self._closing:
            return False
        self._closing = True  # Before invalidation/signals: no late admission.
        self._retire_scope()
        self._notify()
        self._finish_close()
        return True

    def _finish_close(self):
        if not self._closing or self.state.busy or self._closed:
            return
        self._closed = True
        self._provider = self._render = None
        self._poll.stop()
        self._notify()
        self.shutdown_ready.emit(self._last_result)
