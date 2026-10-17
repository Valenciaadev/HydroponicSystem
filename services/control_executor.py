"""Isolated control owner. No default ports, Qt imports or application wiring.

Admission is local, not gateway acceptance. Only started operations call domain
services. Callers must retain receipts and reconcile them on their own UI epoch.
"""
from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
import logging
from threading import Condition, Event, Thread, current_thread
from uuid import UUID, uuid4

from config.logging_config import get_logger, log_event
from services.control_validation import control_failure_code
from services.control_telemetry import TelemetryInbox


LOGGER = get_logger(__name__)
SAFE_OFF_KEYS = (
    "led_lamp", "fan", "flora_micro_pump", "flora_grow_pump",
    "flora_bloom_pump", "water_pump",
)


@dataclass(frozen=True)
class ControlIntent:
    kind: str
    actuator_key: str
    epoch: int
    actor_id: int | None = None
    target_state: int | None = None
    amount_ml: Decimal | None = None

    def __post_init__(self):
        if type(self.epoch) is not int or self.epoch < 0:
            raise ValueError("Invalid control epoch")
        if type(self.kind) is not str or type(self.actuator_key) is not str or self.actuator_key not in SAFE_OFF_KEYS:
            raise ValueError("Unknown actuator key")
        if self.actor_id is not None and (type(self.actor_id) is not int or self.actor_id <= 0):
            raise ValueError("Invalid control actor")
        if self.kind == "set_state":
            if type(self.target_state) is not int or self.target_state not in (0, 1) or self.amount_ml is not None:
                raise ValueError("Invalid state intent")
        elif self.kind == "dose":
            if (self.actor_id is None or self.target_state is not None
                    or type(self.amount_ml) is not Decimal
                    or not self.amount_ml.is_finite() or self.amount_ml <= 0
                    or self.actuator_key not in SAFE_OFF_KEYS[2:5]):
                raise ValueError("Invalid manual dose intent")
        else:
            raise ValueError("Unknown manual operation")


@dataclass(frozen=True)
class ControlResult:
    request_id: str
    operation: str
    outcome: str
    code: str = ""
    accepted: bool | None = None
    command_uuid: str | None = None
    tracking_warning: bool = False
    failed_keys: tuple = ()


class ControlReceipt:
    """No callbacks or exception payloads; result() is nonblocking by default."""
    def __init__(self, operation):
        self._request_id = str(uuid4())
        self._operation = operation
        self._done = Event()
        self._value = None

    @property
    def request_id(self):
        return self._request_id

    @property
    def operation(self):
        return self._operation

    def done(self):
        return self._done.is_set()

    def result(self, timeout=0):
        if not self._done.wait(timeout):
            raise TimeoutError("Control result is pending")
        return self._value

    def _finish(self, outcome, **kwargs):
        if outcome in {"discarded", "rejected"}:
            kwargs.setdefault("accepted", False)
        self._value = ControlResult(self.request_id, self.operation, outcome, **kwargs)
        self._done.set()

    def _finish_result(self, result):
        self._value = result
        self._done.set()


@dataclass(frozen=True)
class ControlPorts:
    gateway: object
    commands: object
    dosing: object
    automation: object
    telemetry: object = None


@dataclass(frozen=True)
class GatewayState:
    available: bool = False
    connection_state: str = "unknown"
    mode: str = "unknown"
    observed_at: datetime | None = None


@dataclass(frozen=True)
class ExecutorState:
    state: str
    epoch: int
    active: str | None
    queued: int
    barrier: bool
    gateway: GatewayState


@dataclass(frozen=True)
class _Job:
    kind: str
    receipt: ControlReceipt
    intent: ControlIntent | None = None


class ControlExecutor:
    """One affine, non-daemon owner; resources are built only by explicit start.

    Factory must be exception-safe and return fresh worker-owned ports. It must
    not capture widgets or already-started gateways/connections. This class is
    intentionally not constructed by main.py yet. No durable replay/dedupe.
    """
    def __init__(self, ports_factory, *, telemetry_capacity=32):
        if not callable(ports_factory):
            raise TypeError("Control ports factory must be callable")
        self._factory = ports_factory
        self._condition = Condition()
        self._telemetry = TelemetryInbox(self._condition, telemetry_capacity)
        self._state, self._epoch = "new", 0
        self._queue = deque()
        self._active = self._barrier = None
        self._closing = False
        self._gateway_state = GatewayState()
        self._thread = None
        self._closed = Event()
        self._startup = ControlReceipt("startup")

    def snapshot(self):
        with self._condition:
            return ExecutorState(self._state, self._epoch,
                                 self._active.kind if self._active else
                                 ("telemetry" if self._telemetry.snapshot().active else None),
                                 len(self._queue), self._barrier is not None,
                                 self._gateway_state)

    def telemetry_snapshot(self):
        return self._telemetry.snapshot()  # immutable cache only; no service/SQL

    def receive_telemetry(self, payload):
        return self._telemetry.receive(payload)  # producer API, never the GUI thread

    def start(self):
        with self._condition:
            if self._state == "new":
                self._state = "starting"
                self._thread = Thread(target=self._run, name="hydrobox-control", daemon=False)
                try:
                    self._thread.start()
                except Exception as error:
                    self._thread = None
                    self._factory = None
                    self._state = "failed"
                    self._startup._finish("unconfirmed", code="START_FAILED")
                    self._closed.set()
                    self._log_failure(error, "thread_start")
            elif self._state == "closed" and not self._startup.done():
                self._startup._finish("rejected", code="CLOSED")
            return self._startup

    def _reject(self, kind, code):
        receipt = ControlReceipt(kind)
        receipt._finish("rejected", code=code)
        return receipt

    def submit(self, intent):
        if type(intent) is not ControlIntent:
            raise TypeError("An immutable ControlIntent is required")
        with self._condition:
            if self._closing or self._state != "ready" or self._barrier:
                return self._reject(intent.kind, "NOT_READY")
            if intent.epoch != self._epoch:
                return self._reject(intent.kind, "STALE_SESSION")
            if self._active or self._telemetry.snapshot().active or any(job.intent is not None for job in self._queue):
                return self._reject(intent.kind, "BUSY")
            return self._enqueue(intent.kind, intent)

    def tick(self):
        return self._system_job("tick")

    def refresh_status(self):
        return self._system_job("status")

    def _system_job(self, kind):
        with self._condition:
            if self._closing or self._state != "ready" or self._barrier:
                return self._reject(kind, "NOT_READY")
            for job in (self._active, *self._queue):
                if job and job.kind == kind:
                    return job.receipt  # one pending/active tick or status read
            return self._enqueue(kind)

    def _enqueue(self, kind, intent=None):
        job = _Job(kind, ControlReceipt(kind), intent)
        self._queue.append(job)
        self._condition.notify_all()
        return job.receipt

    def leave(self, *, exit_process=False):
        """Invalidate pending manual work; coalesce OFF after the active call.

        Started calls are not aborted. Exit is terminal; logout resumes system
        admission only after OFF. Never wait here or invoke a domain port.
        """
        with self._condition:
            if self._state in {"closed", "failed"}:
                return self._reject("safe_off", "CLOSED")
            self._epoch += 1
            self._closing = self._closing or bool(exit_process)
            if self._closing:
                self._telemetry.stop_admission()  # atomic with the slot admission/cut
            if self._state == "new":
                receipt = ControlReceipt("safe_off")
                receipt._finish("completed", code="NOT_STARTED")
                if self._closing:
                    self._state = "closed"
                    self._closed.set()
                return receipt
            if self._barrier:
                self._state = "closing" if self._closing else "barrier"
                return self._barrier.receipt
            for job in self._queue:
                job.receipt._finish("discarded", code="SESSION_ENDED")
            self._queue.clear()
            self._barrier = _Job("safe_off", ControlReceipt("safe_off"))
            self._queue.append(self._barrier)
            self._state = "closing" if self._closing else "barrier"
            self._condition.notify_all()
            return self._barrier.receipt

    def join(self, timeout=0):
        """A timeout is only an observation; never kills/abandons the worker."""
        thread = self._thread
        if thread is current_thread():
            raise RuntimeError("Control owner cannot join itself")
        if thread is not None and thread.ident is None:
            return False  # start() may be concurrently creating the OS thread
        if thread is not None:
            thread.join(timeout)
        return self._closed.is_set() and (thread is None or not thread.is_alive())

    @staticmethod
    def _log_failure(error, operation):
        log_event(LOGGER, logging.ERROR, "control.owner.operation.failed",
                  component="control_owner", operation=operation,
                  exception_type=type(error).__name__, outcome="unconfirmed")

    def _refresh_gateway(self, ports):
        try:
            available = bool(ports.gateway.is_available())
            value = ports.gateway.status_snapshot()
            connection = value.get("connection_state")
            mode = value.get("mode")
            observed = value.get("observed_at")
            state = GatewayState(available,
                                 connection if connection in {"online", "offline", "unknown"} else "unknown",
                                 mode if mode in {"simulation", "disabled", "unknown"} else "unknown",
                                 observed if type(observed) is datetime else None)
        except Exception as error:
            self._log_failure(error, "status")
            state = GatewayState()
        with self._condition:
            self._gateway_state = state

    @staticmethod
    def _command_result(value):
        if value["accepted"] is not True:
            raise ValueError("Command acceptance is unconfirmed")
        command_uuid = value["command_uuid"]
        if type(command_uuid) is not str or str(UUID(command_uuid)) != command_uuid:
            raise ValueError("Invalid command correlation")
        return dict(accepted=True, command_uuid=command_uuid,
                    tracking_warning=value.get("tracking_error") is not None)

    def _execute(self, ports, job):
        receipt, intent = job.receipt, job.intent
        try:
            if intent is not None:
                if intent.kind == "set_state":
                    value = ports.commands.request_set_state(intent.actuator_key, intent.target_state,
                                                            ports.gateway, requested_by_user_id=intent.actor_id)
                else:
                    value = ports.dosing.request_manual_dose(intent.actuator_key, intent.amount_ml,
                                                             ports.gateway, requested_by_user_id=intent.actor_id)
                try:
                    public = self._command_result(value)
                except Exception:
                    if isinstance(value, dict) and value.get("accepted") is True:
                        return ControlResult(receipt.request_id, job.kind, "unconfirmed",
                                             code="CORRELATION_UNCONFIRMED", accepted=True)
                    raise
                return ControlResult(receipt.request_id, job.kind, "accepted", **public)
            if job.kind == "tick":
                ports.automation.tick()
            elif job.kind == "safe_off":
                failed, warning = [], False
                if not ports.gateway.is_available():
                    return ControlResult(receipt.request_id, job.kind, "unconfirmed", code="EDGE_UNAVAILABLE", accepted=False, failed_keys=SAFE_OFF_KEYS)
                for key in SAFE_OFF_KEYS:
                    try:
                        value = ports.commands.request_set_state(key, 0, ports.gateway,
                                                                requested_by_user_id=None,
                                                                restore_desired_state_on_failure=False)
                        warning = self._command_result(value)["tracking_warning"] or warning
                    except Exception as error:
                        self._log_failure(error, "safe_off")
                        failed.append(key)
                return ControlResult(receipt.request_id, job.kind, "unconfirmed" if failed else "accepted",
                                     accepted=not failed, tracking_warning=warning, failed_keys=tuple(failed))
            return ControlResult(receipt.request_id, job.kind, "completed")
        except Exception as error:
            self._log_failure(error, job.kind)
            return ControlResult(receipt.request_id, job.kind, "unconfirmed",
                                 code=control_failure_code(error, job.kind))

    def _run(self):
        ports, terminal_job, terminal_result = None, None, None
        unsubscribe = None
        failed = False
        try:
            ports = self._factory()
            self._factory = None
            if type(ports) is not ControlPorts:
                raise TypeError("Control factory must return ControlPorts")
            if ports.telemetry is not None:
                with self._condition:
                    self._telemetry.bind(ports.telemetry.ingest, accepting=not self._closing)
                unsubscribe = ports.gateway.subscribe_telemetry(self._telemetry.receive)
                if not callable(unsubscribe):
                    raise TypeError("Telemetry subscription must return an unsubscribe callable")
            ports.gateway.start()
            recovery_code = ""
            try:
                ports.automation.recover_abandoned()
            except Exception as error:
                # Existing Main recovery is best-effort, not a new permanent
                # scheduler/manual-control disable policy.
                self._log_failure(error, "recovery")
                recovery_code = "RECOVERY_UNCONFIRMED"
            self._refresh_gateway(ports)
            with self._condition:
                if not self._barrier:
                    self._state = "ready"
                self._startup._finish("completed", code=recovery_code)
            prefer_control = True
            while True:
                with self._condition:
                    self._condition.wait_for(lambda: bool(self._queue) or self._telemetry.has_pending())
                    if self._queue and (self._barrier or prefer_control or not self._telemetry.has_pending()):
                        job = self._active = self._queue.popleft()
                        telemetry_job = None
                        prefer_control = False
                    else:
                        telemetry_job = self._telemetry.take()
                        prefer_control = True
                if telemetry_job is not None:
                    self._telemetry.perform(telemetry_job)
                    continue
                result = self._execute(ports, job)
                self._refresh_gateway(ports)
                with self._condition:
                    if job is self._barrier:
                        if self._closing:
                            terminal_job, terminal_result = job, result
                            break
                        self._barrier = None
                        self._state = "ready"
                    self._active = None
                    job.receipt._finish_result(result)
        except Exception as error:
            failed = True
            self._log_failure(error, "startup")
            with self._condition:
                if not self._startup.done():
                    self._startup._finish("unconfirmed", code="START_FAILED")
                for job in self._queue:
                    job.receipt._finish("unconfirmed", code="START_FAILED")
                self._queue.clear()
                if self._active is not None and not self._active.receipt.done():
                    self._active.receipt._finish("unconfirmed", code="RESULT_UNCONFIRMED")
        finally:
            self._factory = None
            self._telemetry.stop_admission()
            if callable(unsubscribe):
                try:
                    unsubscribe()  # wake blocked producers before a possibly joining unsubscribe
                except Exception as error:
                    self._log_failure(error, "unsubscribe")
                    if terminal_result is not None:
                        terminal_result = replace(terminal_result, outcome="unconfirmed", code="UNSUBSCRIBE_UNCONFIRMED")
            # OFF/started control finished first. Never discard admitted snapshots.
            while True:
                with self._condition:
                    telemetry_job = self._telemetry.take()
                if telemetry_job is None:
                    break
                self._telemetry.perform(telemetry_job)
            self._telemetry.detach()  # captured late callbacks retain no service/ports
            if ports is not None and type(ports) is ControlPorts:
                try:
                    ports.gateway.close()
                except Exception as error:
                    self._log_failure(error, "close")
                    if terminal_result is not None:
                        terminal_result = replace(terminal_result, outcome="unconfirmed", code="CLOSE_UNCONFIRMED")
            with self._condition:
                self._active = self._barrier = None
                self._gateway_state = GatewayState()
                self._state = "failed" if failed else "closed"
                if terminal_job is not None:
                    terminal_job.receipt._finish_result(terminal_result)
                self._closed.set()
