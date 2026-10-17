"""Bounded affine telemetry handoff (DEC-083), without Qt or transport I/O.

Only admitted snapshots are retained here. Waiting producers retain their own
input; this is not a global memory bound or a durable delivery/ACK protocol.
"""
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import logging
from threading import Event, current_thread, main_thread
from uuid import uuid4

from config.logging_config import get_logger, log_event
from models.repositories.measurement_repository import SENSOR_KEYS
from services.edge_telemetry_ingestion_service import _normalize_payload


LOGGER = get_logger(__name__)


class TelemetryAdmissionError(RuntimeError):
    """Constant local rejection code, NOT a transport ACK or persisted result."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class TelemetrySnapshot:
    event_uuid: str
    source_record_key: str
    captured_at: datetime
    readings: tuple

    @classmethod
    def capture(cls, payload):
        value = _normalize_payload(payload)  # existing identity/UTC/key validation; no SQL
        readings = tuple(value["readings"][key] for key in SENSOR_KEYS)
        # Mutable/custom objects must not cross threads even if float(obj) works.
        if any(item is not None and type(item) not in (int, float, str, Decimal) for item in readings):
            raise ValueError("Telemetry handoff requires immutable scalar readings")
        return cls(value["event_uuid"], value["source_record_key"],
                   datetime.fromisoformat(value["captured_at"].isoformat()), readings)

    def payload(self):
        return dict(event_uuid=self.event_uuid, source_key="edge",
                    source_record_key=self.source_record_key, captured_at=self.captured_at,
                    readings=dict(zip(SENSOR_KEYS, self.readings)))


@dataclass(frozen=True)
class TelemetryResult:
    request_id: str
    event_uuid: str
    outcome: str
    code: str = ""
    measurement_batch_id: int | None = None
    snapshot: TelemetrySnapshot | None = None


class TelemetryReceipt:
    def __init__(self, event_uuid):
        self._request_id, self._event_uuid = str(uuid4()), event_uuid
        self._done, self._value = Event(), None

    @property
    def request_id(self):
        return self._request_id

    def done(self):
        return self._done.is_set()

    def result(self, timeout=0):
        if not self._done.wait(timeout):
            raise TimeoutError("Telemetry result is pending")
        return self._value

    def _finish(self, outcome, **kwargs):
        self._value = TelemetryResult(self.request_id, self._event_uuid, outcome, **kwargs)
        self._done.set()
        return self._value


@dataclass(frozen=True)
class TelemetryState:
    accepting: bool
    capacity: int
    queued: int
    active: bool
    waiting: int
    admitted: int
    inserted: int
    duplicates: int
    unconfirmed: int
    rejected: int
    last_rejection_code: str
    last_result: TelemetryResult | None
    latest_inserted: TelemetryResult | None


@dataclass(frozen=True)
class _TelemetryJob:
    snapshot: TelemetrySnapshot
    receipt: TelemetryReceipt


class TelemetryInbox:
    """Internal to ControlExecutor; shares its admission/shutdown condition.

    The creator/main (future GUI) thread is forbidden as a producer. Foreign
    producers wait for a slot; owner callbacks execute inline in one reserved
    slot rather than deadlock waiting for themselves. Nested ingestion is
    explicitly rejected. Caller supplies trusted worker-owned ingest at bind.
    """
    def __init__(self, condition, capacity):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("Telemetry capacity must be a positive integer")
        self._condition, self._capacity = condition, capacity
        self._consumer_thread = current_thread()
        self._owner_thread = self._ingest = None
        self._accepting = False
        self._queue = deque()
        self._active = None
        self._waiting = self._admitted = 0
        self._inserted = self._duplicates = self._unconfirmed = self._rejected = 0
        self._last_rejection_code = ""
        self._last_result = self._latest_inserted = None

    def snapshot(self):
        with self._condition:
            return TelemetryState(self._accepting, self._capacity, len(self._queue),
                                  self._active is not None, self._waiting, self._admitted,
                                  self._inserted, self._duplicates, self._unconfirmed, self._rejected,
                                  self._last_rejection_code, self._last_result, self._latest_inserted)

    def bind(self, ingest, *, accepting):
        if not callable(ingest):
            raise TypeError("An affine telemetry ingest callable is required")
        with self._condition:
            self._owner_thread, self._ingest = current_thread(), ingest
            self._accepting = accepting

    def stop_admission(self):
        with self._condition:
            self._accepting = False
            self._condition.notify_all()

    def detach(self):
        with self._condition:
            self._accepting = False
            self._ingest = self._owner_thread = None
            self._condition.notify_all()

    def _reject(self, code):
        # All rejection paths hold the shared condition. No input/error retained.
        self._rejected += 1
        self._last_rejection_code = code
        raise TelemetryAdmissionError(code)

    def receive(self, payload):
        with self._condition:
            if not self._accepting:
                self._reject("NOT_ACCEPTING")
            if current_thread() in (self._consumer_thread, main_thread()):
                self._reject("CALLER_THREAD")
        valid = True
        try:
            snapshot = TelemetrySnapshot.capture(payload)
        except Exception:
            valid = False
        if not valid:
            with self._condition:
                self._reject("INVALID_PAYLOAD")  # outside except: no private exception context
        with self._condition:
            inline = current_thread() is self._owner_thread
            if inline and self._active is not None:
                self._reject("REENTRANT_INGEST")
            if not inline:
                self._waiting += 1
                self._condition.notify_all()
                try:
                    self._condition.wait_for(lambda: not self._accepting or
                                             len(self._queue) + int(self._active is not None) < self._capacity)
                finally:
                    self._waiting -= 1
            if not self._accepting:
                self._reject("NOT_ACCEPTING")
            job = _TelemetryJob(snapshot, TelemetryReceipt(snapshot.event_uuid))
            self._admitted += 1
            if inline:
                self._active = job  # one reserved owner-inline slot, even with a full inbox
            else:
                self._queue.append(job)
                self._condition.notify_all()
        if inline:
            self.perform(job)
        return job.receipt

    def take(self):
        # Used only by the owner while holding the shared condition.
        if self._queue:
            self._active = self._queue.popleft()
            return self._active
        return None

    def has_pending(self):
        return bool(self._queue)

    def perform(self, job):
        public = dict(code="INGEST_UNCONFIRMED")
        outcome = "unconfirmed"
        try:
            value = self._ingest(job.snapshot.payload())
            disposition = value["disposition"]
            batch_id = value["measurement"]["measurement_batch_id"]
            if disposition not in {"inserted", "duplicate"} or type(batch_id) is not int or batch_id <= 0:
                raise ValueError("Invalid telemetry correlation")
            outcome = disposition
            public = dict(measurement_batch_id=batch_id,
                          snapshot=job.snapshot if outcome == "inserted" else None)
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "control.telemetry.ingest.failed",
                      component="control_telemetry", operation="ingest",
                      exception_type=type(error).__name__, outcome="unconfirmed")
        finally:
            with self._condition:
                result = job.receipt._finish(outcome, **public)
                self._last_result = result
                if outcome == "inserted":
                    self._inserted += 1
                    self._latest_inserted = result
                elif outcome == "duplicate":
                    self._duplicates += 1
                else:
                    self._unconfirmed += 1
                self._active = None
                self._condition.notify_all()
