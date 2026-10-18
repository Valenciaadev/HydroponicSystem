"""Isolated Qt adapter for an explicitly owned ControlExecutor, not an ACL.

Only immutable values cross queued delivery. Worker retains no Qt object;
deleting this bridge does not abort/close its externally retained owner.
"""
from dataclasses import dataclass, replace

from PyQt5 import sip
from PyQt5.QtCore import QObject, QThread, QTimer, Qt, pyqtSignal, pyqtSlot

from services.control_executor import ControlExecutor, ControlIntent, ControlResult, ExecutorState
from services.control_telemetry import TelemetryState


@dataclass(frozen=True)
class ControlDelivery:
    result: ControlResult
    epoch: int
    generation: int


@dataclass(frozen=True)
class TelemetryDelivery:
    # Absolute process counters, not one event per ingestion/error. Historical
    # result/snapshot references are masked at each presentation boundary.
    state: TelemetryState
    epoch: int
    generation: int


@dataclass(frozen=True)
class BridgeState:
    executor: ExecutorState
    generation: int
    manual_request_id: str | None
    closing: bool


@dataclass(frozen=True)
class _Pending:
    receipt: object
    epoch: int
    generation: int


class ControlBridge(QObject):
    """Poll cached state, never ports. Call only from this object's Qt thread.

    Controller must own one bridge/owner globally, capture authorization before
    submit, reconcile READ after WRITE, and keep Qt alive until shutdown_ready.
    Signals connect to QObject slots, not closures retaining disposable views.
    No automatic scheduler, telemetry ingestion, retry or application wiring.
    """
    result_ready = pyqtSignal(object)
    state_changed = pyqtSignal(object)
    telemetry_changed = pyqtSignal(object)
    shutdown_ready = pyqtSignal(object)
    _wake = pyqtSignal()

    def __init__(self, executor, parent=None, *, poll_interval_ms=25):
        super().__init__(parent)
        if type(executor) is not ControlExecutor:
            raise TypeError("An isolated ControlExecutor is required")
        if type(poll_interval_ms) is not int or poll_interval_ms <= 0:
            raise ValueError("Invalid control poll interval")
        self._executor = executor
        self._cache = executor.snapshot()
        self._epoch, self._generation = self._cache.epoch, 0
        self._pending, self._ready, self._last_ids = {}, {}, {}
        self._manual_id = None
        self._manual_delivered = False
        self._closing, self._shutdown_announced = False, False
        self._exit_receipt = None
        self._sent_state = self._ready_state = None
        self._reset_telemetry()
        self._wake_queued = False
        self._timer = QTimer(self)
        self._timer.setInterval(poll_interval_ms)
        self._timer.timeout.connect(self.poll)
        self._wake.connect(self._deliver, Qt.QueuedConnection)

    def _assert_thread(self):
        if QThread.currentThread() != self.thread():
            raise RuntimeError("ControlBridge must be used on its Qt thread")

    @property
    def state(self):
        self._assert_thread()
        return BridgeState(self._cache, self._generation, self._manual_id, self._closing)

    @property
    def busy(self):
        self._assert_thread()
        return self._manual_id is not None

    @property
    def telemetry(self):
        self._assert_thread()
        return self._telemetry

    def _reset_telemetry(self):
        value = self._executor.telemetry_snapshot()
        self._baseline_result = value.last_result.request_id if value.last_result else None
        self._baseline_inserted = value.latest_inserted.request_id if value.latest_inserted else None
        self._telemetry = TelemetryDelivery(
            replace(value, last_result=None, latest_inserted=None), self._epoch, self._generation)
        self._sent_telemetry = self._ready_telemetry = None

    def _poll_telemetry(self):
        value = self._executor.telemetry_snapshot()  # cache only, never ingest on Qt
        last, inserted = value.last_result, value.latest_inserted
        if last and last.request_id == self._baseline_result:
            last = None
        if inserted and inserted.request_id == self._baseline_inserted:
            inserted = None
        self._telemetry = TelemetryDelivery(replace(
            value, last_result=last, latest_inserted=inserted,
        ), self._epoch, self._generation)
        self._ready_telemetry = self._telemetry if self._telemetry != self._sent_telemetry else None

    def _track(self, receipt, *, force=False):
        # Immediate admission rejections have no async delivery or retained slot.
        if not force and receipt.done() and receipt.result().outcome == "rejected":
            return receipt
        kind = receipt.operation
        if self._last_ids.get(kind) != receipt.request_id:
            self._last_ids[kind] = receipt.request_id
            self._pending[kind] = _Pending(receipt, self._epoch, self._generation)
        if not self._shutdown_announced and not self._timer.isActive():
            self._timer.start()
        return receipt

    def start(self):
        self._assert_thread()
        receipt = self._executor.start()
        return receipt if self._closing else self._track(receipt, force=True)

    def submit(self, intent):
        """None means local reconciliation/exit busy, never an admitted request.

        Returned rejection receipts are also synchronous admission failures.
        Callers must inspect these, not wait for result_ready or auto-retry.
        """
        self._assert_thread()
        if type(intent) is not ControlIntent:
            raise TypeError("An immutable ControlIntent is required")
        if self.busy or self._closing:
            return None
        receipt = self._executor.submit(intent)
        if receipt.done() and receipt.result().outcome == "rejected":
            return receipt
        self._manual_id, self._manual_delivered = receipt.request_id, False
        return self._track(receipt)

    def tick(self):
        return self._system_job("tick")

    def refresh_status(self):
        return self._system_job("status")

    def _system_job(self, kind):
        self._assert_thread()
        if kind in self._pending:
            return self._pending[kind].receipt
        receipt = self._executor.tick() if kind == "tick" else self._executor.refresh_status()
        return self._track(receipt)

    def reconcile(self, request_id, epoch):
        """Acknowledge presentation READ, not execution/ACK or durable state."""
        self._assert_thread()
        if (self._manual_delivered and request_id == self._manual_id
                and type(epoch) is int and epoch == self._epoch
                and self._executor.snapshot().epoch == epoch and not self._closing):
            self._manual_id, self._manual_delivered = None, False
            return True
        return False

    def _invalidate(self, epoch):
        self._generation += 1
        self._epoch = epoch
        self._pending.clear()
        self._ready.clear()
        self._last_ids.clear()
        self._manual_id, self._manual_delivered = None, False
        self._ready_state = None
        self._reset_telemetry()

    def leave(self, *, exit_process=False):
        self._assert_thread()
        if self._closing:
            return self._exit_receipt
        receipt = self._executor.leave(exit_process=exit_process)
        self._invalidate(self._executor.snapshot().epoch)
        self._closing = bool(exit_process)
        if self._closing:
            self._exit_receipt = receipt
        return self._track(receipt, force=True)

    @pyqtSlot()
    def poll(self):
        self._assert_thread()
        if self._shutdown_announced:
            return
        self._cache = self._executor.snapshot()  # lock + immutable cache, no port I/O
        if self._cache.epoch != self._epoch:
            self._invalidate(self._cache.epoch)  # fail closed on external invalidation
        state = self.state
        # Clear a no-longer-current queued state too, e.g. active -> idle before
        # delivery while the last state already delivered was idle.
        self._ready_state = state if state != self._sent_state else None
        for kind, pending in tuple(self._pending.items()):
            if not pending.receipt.done():
                continue
            if kind == "safe_off" and self._closing and not self._executor.join():
                continue  # receipt can finish just before the actual thread returns
            self._ready[kind] = (pending, pending.receipt.result())
        # Read AFTER the exit receipt/join check, so final delivery includes the
        # completed drain even if it finished while poll inspected receipts.
        self._poll_telemetry()
        if (not self._wake_queued and (self._ready or self._ready_state is not None
                                      or self._ready_telemetry is not None)):
            self._wake_queued = True
            self._wake.emit()

    @pyqtSlot()
    def _deliver(self):
        self._assert_thread()
        self._wake_queued = False
        if self._shutdown_announced:
            return
        epoch = self._executor.snapshot().epoch
        if epoch != self._epoch:
            self._invalidate(epoch)
        state, self._ready_state = self._ready_state, None
        telemetry, self._ready_telemetry = self._ready_telemetry, None
        ready, self._ready = tuple(self._ready.items()), {}
        if state is not None and state.generation == self._generation:
            self._sent_state = state
            self.state_changed.emit(state)
            if sip.isdeleted(self):
                return
        if (telemetry is not None and telemetry.generation == self._generation
                and telemetry.epoch == self._executor.snapshot().epoch):
            self._sent_telemetry = telemetry
            self.telemetry_changed.emit(telemetry)
            if sip.isdeleted(self):
                return
        for kind, (pending, result) in ready:
            if (self._pending.get(kind) is not pending
                    or pending.generation != self._generation
                    or pending.epoch != self._executor.snapshot().epoch):
                continue
            del self._pending[kind]
            if result.request_id == self._manual_id:
                self._manual_delivered = True
            delivery = ControlDelivery(result, pending.epoch, pending.generation)
            self.result_ready.emit(delivery)
            if sip.isdeleted(self):
                return
            if (kind == "safe_off" and self._closing and not self._shutdown_announced
                    and pending.generation == self._generation):
                self._shutdown_announced = True
                self._timer.stop()
                self.shutdown_ready.emit(delivery)
