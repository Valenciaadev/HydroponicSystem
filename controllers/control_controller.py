"""Process-scoped control coordinator; deliberately NOT wired into Main yet."""
from dataclasses import dataclass, replace
from uuid import uuid4

from PyQt5 import sip
from PyQt5.QtCore import QObject, QRunnable, QThread, QThreadPool, QTimer, Qt, pyqtSignal, pyqtSlot

from services.control_executor import ControlExecutor, ControlIntent, ExecutorState
from services.control_reads import ControlReadResult, read_control_state
from views.control_bridge import ControlBridge, ControlDelivery, TelemetryDelivery


@dataclass(frozen=True)
class ControlSession:
    epoch: int
    serial: int
    actor_id: int | None
    role_key: str


@dataclass(frozen=True)
class ControlAdmission:
    admitted: bool
    request_id: str | None = None
    code: str = ""


@dataclass(frozen=True)
class ControllerState:
    executor: ExecutorState
    session: ControlSession | None
    busy: bool
    read_phase: str
    closing: bool
    closed: bool


@dataclass(frozen=True)
class Reconciliation:
    session: ControlSession
    control: ControlDelivery
    read: ControlReadResult | None


@dataclass(frozen=True)
class TelemetryUpdate:
    session: ControlSession
    delivery: TelemetryDelivery


@dataclass(frozen=True)
class ControllerExit:
    control: ControlDelivery
    read_failed: bool


class _ReadSignals(QObject):
    done = pyqtSignal(str, object)


class _ReadWork(QRunnable):
    def __init__(self, request_id, factory):
        super().__init__()
        self.request_id, self.factory = request_id, factory
        self.signals = _ReadSignals()

    def run(self):
        try:
            result = read_control_state(self.factory)
        finally:
            self.factory = None
        self.signals.done.emit(self.request_id, result)


class ControlController(QObject):
    """Own ONE bridge/owner for the process, not a page or dialog.

    Only trusted authentication code may activate_session; UI requests carry the
    exact issued token. This is a local role/session guard, not DB/API auth.
    Repository factory must not capture widgets/connections/gateway resources.
    Application retains this object until shutdown_ready; no automatic app.quit.
    """
    state_changed = pyqtSignal(object)
    write_finished = pyqtSignal(object)  # Reconciliation with read=None before READ
    reconciled = pyqtSignal(object)
    reconciliation_failed = pyqtSignal(object)
    telemetry_changed = pyqtSignal(object)
    shutdown_ready = pyqtSignal(object)

    def __init__(self, executor, repository_factory, *, development, parent=None, tick_interval_ms=5000):
        super().__init__(parent)
        if type(executor) is not ControlExecutor or not callable(repository_factory):
            raise TypeError("Explicit owner and fresh READ repository factory required")
        if type(development) is not bool:
            raise ValueError("Explicit development flag required")
        if type(tick_interval_ms) is not int or tick_interval_ms <= 0:
            raise ValueError("Invalid scheduler interval")
        self.executor = executor
        self.bridge = ControlBridge(executor, self)
        self._repository_factory, self._development = repository_factory, development
        self._session, self._serial = None, 0
        self._write_id = self._write_session = self._result = None
        self._job = self._read_id = self._read_write_id = self._read_session = None
        self._read_phase, self._read_failed = "idle", False
        self._closing = self._closed = False
        self._owner_exit = self._sent_state = None
        self._baseline_result = self._baseline_inserted = None
        self._scheduler = QTimer(self)
        self._scheduler.setInterval(tick_interval_ms)
        self._scheduler.timeout.connect(self.tick)
        self.bridge.result_ready.connect(self._control_result)
        self.bridge.state_changed.connect(self._bridge_state)
        self.bridge.telemetry_changed.connect(self._telemetry)
        self.bridge.shutdown_ready.connect(self._owner_closed)

    def _assert_thread(self):
        if QThread.currentThread() != self.thread():
            raise RuntimeError("ControlController must be used on its Qt thread")

    @property
    def state(self):
        self._assert_thread()
        return ControllerState(self.executor.snapshot(), self._session,
                               self._write_id is not None or self._job is not None,
                               self._read_phase, self._closing, self._closed)

    def _notify(self):
        state = self.state
        if state != self._sent_state:
            self._sent_state = state
            self.state_changed.emit(state)

    def start(self):
        self._assert_thread()
        if self._closing:
            return None
        receipt = self.bridge.start()
        self._scheduler.start()
        return receipt

    def activate_session(self, actor_id, role_key):
        self._assert_thread()
        if self._closing:
            return None
        if (type(role_key) is not str or role_key not in {"administrator", "operator"}
                or (type(actor_id) is not int or actor_id <= 0)
                and not (actor_id is None and self._development and role_key == "administrator")):
            raise ValueError("Invalid local control session")
        if self._session is not None:
            serial = self._serial
            self.logout()  # same actor re-login is still a new session/boundary
            if (sip.isdeleted(self) or self._closing or self._session is not None
                    or self._serial != serial):
                return None
        self._serial += 1
        session = ControlSession(self.executor.snapshot().epoch, self._serial, actor_id, role_key)
        self._session = session
        telemetry = self.executor.telemetry_snapshot()
        self._baseline_result = telemetry.last_result.request_id if telemetry.last_result else None
        self._baseline_inserted = telemetry.latest_inserted.request_id if telemetry.latest_inserted else None
        self._notify()
        return session if not sip.isdeleted(self) and self._current(session) else None

    def _current(self, session):
        return (session is not None and session is self._session and not self._closing
                and session.epoch == self.executor.snapshot().epoch)

    def _admit(self, session, kind, key, **values):
        self._assert_thread()
        if not self._current(session):
            return ControlAdmission(False, code="STALE_SESSION")
        if session.role_key != "administrator" or (kind == "dose" and session.actor_id is None):
            return ControlAdmission(False, code="FORBIDDEN")
        if self.state.busy:
            return ControlAdmission(False, code="BUSY")
        try:
            intent = ControlIntent(kind, key, session.epoch, session.actor_id, **values)
        except (ValueError, TypeError):
            return ControlAdmission(False, code="INVALID_INTENT")
        receipt = self.bridge.submit(intent)
        if receipt is None:
            return ControlAdmission(False, code="BUSY")
        if receipt.done() and receipt.result().outcome == "rejected":
            return ControlAdmission(False, code=receipt.result().code)
        self._write_id, self._write_session = receipt.request_id, session
        self._notify()
        return ControlAdmission(True, receipt.request_id)

    def set_state(self, session, key, target):
        return self._admit(session, "set_state", key, target_state=target)

    def dose(self, session, key, amount_ml):
        return self._admit(session, "dose", key, amount_ml=amount_ml)

    @pyqtSlot()
    def tick(self):
        self._assert_thread()
        if not self._closing:
            return self.bridge.tick()  # system activity survives logout, no user actor
        return None

    def _clear_session(self):
        self._session = self._write_id = self._write_session = self._result = None
        self._read_phase = "discarding" if self._job is not None else "idle"

    def logout(self):
        self._assert_thread()
        self._clear_session()  # before any signal or control I/O
        receipt = self.bridge.leave()
        self._notify()
        return receipt

    def request_exit(self):
        self._assert_thread()
        if self._closing:
            return
        self._closing = True
        self._scheduler.stop()
        self._clear_session()
        self.bridge.leave(exit_process=True)
        self._notify()  # application can show wait BEFORE quit, no blocking join

    @pyqtSlot(object)
    def _bridge_state(self, value):
        if self._session is not None and self._session.epoch != self.executor.snapshot().epoch:
            self._clear_session()  # external invalidation: no second OFF batch
        self._notify()

    @pyqtSlot(object)
    def _control_result(self, delivery):
        session = self._write_session
        if (delivery.result.request_id != self._write_id or not self._current(session)
                or delivery.epoch != session.epoch or delivery.generation != self.bridge.state.generation):
            return
        self._result = delivery
        self._start_read()
        if not sip.isdeleted(self) and self._current(session) and delivery is self._result:
            self.write_finished.emit(Reconciliation(session, delivery, None))

    def _start_read(self):
        if self._job is not None or self._result is None or not self._current(self._write_session):
            return False
        self._read_id = str(uuid4())
        self._read_write_id, self._read_session = self._write_id, self._write_session
        job = _ReadWork(self._read_id, self._repository_factory)
        self._job, self._read_phase = job, "reading"
        job.signals.done.connect(self._read_completed, Qt.QueuedConnection)
        try:
            QThreadPool.globalInstance().start(job)
        except Exception:
            # A dispatch failure is NOT a failed/rolled-back WRITE. Explicit READ retry only.
            job.factory = None
            job.signals.done.emit(self._read_id, ControlReadResult(code="READ_UNCONFIRMED"))
        self._notify()
        return self._job is not None

    def retry_reconciliation(self, session):
        self._assert_thread()
        if not self._current(session) or self._read_phase != "failed":
            return False
        return self._start_read()

    @pyqtSlot(str, object)
    def _read_completed(self, request_id, read):
        if request_id != self._read_id:
            return
        session, write_id = self._read_session, self._read_write_id
        self._job = self._read_id = self._read_write_id = self._read_session = None
        self._read_failed = bool(read.code)
        if self._current(session) and write_id == self._write_id and self._result is not None:
            result = Reconciliation(session, self._result, read)
            if read.code or not self.bridge.reconcile(write_id, session.epoch):
                self._read_phase = "failed"
                signal = self.reconciliation_failed
                expected_write = write_id
            else:
                self._write_id = self._write_session = self._result = None
                self._read_phase = "idle"
                signal = self.reconciled
                expected_write = None
            self._notify()
            if sip.isdeleted(self):
                return
            if (self._current(session) and self._write_id == expected_write
                    and self._read_id is None):
                signal.emit(result)
                if sip.isdeleted(self):
                    return
        else:
            self._read_phase = "idle"
            self._notify()
            if sip.isdeleted(self):
                return
        self._try_finish_close()

    @pyqtSlot(object)
    def _telemetry(self, delivery):
        session = self._session
        if not self._current(session) or delivery.epoch != session.epoch:
            return
        value = delivery.state
        last, inserted = value.last_result, value.latest_inserted
        if last and last.request_id == self._baseline_result:
            last = None
        if inserted and inserted.request_id == self._baseline_inserted:
            inserted = None
        self.telemetry_changed.emit(TelemetryUpdate(session, replace(
            delivery, state=replace(value, last_result=last, latest_inserted=inserted))))

    @pyqtSlot(object)
    def _owner_closed(self, delivery):
        self._owner_exit = delivery
        self._try_finish_close()

    def _try_finish_close(self):
        if not self._closing or self._closed or self._owner_exit is None or self._job is not None:
            return
        self._closed = True
        self._read_phase = "idle"
        self._notify()
        if not sip.isdeleted(self):
            self.shutdown_ready.emit(ControllerExit(self._owner_exit, self._read_failed))
