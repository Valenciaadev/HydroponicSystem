"""Validate and persist physical events before exposing internal outbox items."""

from __future__ import annotations

from datetime import timezone
from typing import Any, Mapping

from ..domain.errors import ProtocolViolation
from ..domain.telemetry import TelemetrySample, TelemetryStatus
from ..ports.event_store import EventStore
from ..ports.protocol import ProtocolFrame
from .physical_session import PhysicalSession
from .telemetry_coordinator import TelemetryCoordinator


class PhysicalEventRouter:
    def __init__(
        self, *, store: EventStore, session: PhysicalSession,
        telemetry: TelemetryCoordinator | None = None,
    ):
        self._store = store
        self._session = session
        self._telemetry = telemetry or TelemetryCoordinator(
            store=store, clock=session.clock
        )
        self._reported_freshness: dict[str, tuple[int, dict[str, Any]]] = {}

    def expire_telemetry_batches(self) -> int:
        return self._telemetry.expire()

    def close_telemetry_batches(self) -> int:
        return self._telemetry.close_open_batches()

    def telemetry_freshness(self) -> Mapping[str, Mapping[str, Any]]:
        return self._telemetry.freshness_snapshot()

    def reported_state_freshness(self) -> Mapping[str, Mapping[str, Any]]:
        """Monotonic evidence only for reports committed by this router lifetime."""
        now_ms = self._session.clock.monotonic_ms()
        return {
            key: {**report, "age_ms": now_ms - received_ms}
            for key, (received_ms, report) in self._reported_freshness.items()
            if report["boot_id"] == self._session.boot_id
            and report["edge_session"] == self._session.edge_session
        }

    def handle(self, wire: bytes) -> ProtocolFrame:
        return self.handle_frame(self._session.codec.decode(wire))

    def handle_frame(self, frame: ProtocolFrame) -> ProtocolFrame:
        """Accept only a frame already validated by the physical codec."""
        if frame.message_type == "HEARTBEAT":
            self._session.observe_heartbeat(frame)
            self._store.append_journal("physical.heartbeat", {"uptime_ms": frame.fields["uptime_ms"]})
        elif frame.message_type == "ACK":
            self._handle_ack(frame)
        elif frame.message_type == "ERROR":
            self._handle_error(frame)
        elif frame.message_type == "STATE":
            self._handle_state(frame)
        elif frame.message_type == "TELEMETRY":
            self._handle_telemetry(frame)
        else:
            raise ProtocolViolation(f"unexpected active-session frame {frame.message_type}")
        return frame

    def _handle_ack(self, frame: ProtocolFrame) -> None:
        self._session.verify_active_frame(frame)
        command_uuid = frame.fields["command_uuid"]
        record = self._correlated_command(frame)
        status = "accepted" if frame.fields["stage"] == "accepted" else "completed"
        if status == "accepted" and record["status"] != "received":
            return  # Late/duplicate accepted never regresses terminal evidence.
        result = {"stage": frame.fields["stage"], "uptime_ms": frame.fields["uptime_ms"]}
        if "basis" in frame.fields:
            result["basis"] = frame.fields["basis"]
        with self._store.transaction():
            self._store.transition_command(command_uuid, status, result)
            self._store.append_journal(f"command.{status}", result, aggregate_id=command_uuid)
            if status == "accepted":
                accepted = {
                    "command_uuid": command_uuid,
                    "boot_id": frame.fields["boot_id"],
                    "edge_session": frame.fields["edge_session"],
                    "uptime_ms": int(frame.fields["uptime_ms"]),
                }
                if "basis" in frame.fields:
                    accepted["basis"] = frame.fields["basis"]
                self._store.enqueue_outbox(
                    "command_accepted", accepted, f"command:{command_uuid}:accepted"
                )
            else:
                self._store.enqueue_outbox(
                    "command_result",
                    {
                        "command_uuid": command_uuid,
                        "boot_id": frame.fields["boot_id"],
                        "edge_session": frame.fields["edge_session"],
                        "status": status,
                        **result,
                    },
                    f"command:{command_uuid}:completed",
                )

    def _handle_error(self, frame: ProtocolFrame) -> None:
        command_uuid = frame.fields.get("command_uuid")
        if command_uuid is not None:
            if "boot_id" not in frame.fields or "edge_session" not in frame.fields:
                raise ProtocolViolation("command ERROR requires physical session identity")
            self._session.verify_active_frame(frame)
            self._correlated_command(frame)
            if frame.fields["scope"] != "command":
                raise ProtocolViolation("command ERROR requires command scope")
        result: dict[str, Any] = {
            "code": frame.fields["code"],
            "scope": frame.fields["scope"],
            "terminal": frame.fields["terminal"],
            "uptime_ms": frame.fields["uptime_ms"],
        }
        if command_uuid is None:
            self._store.append_journal("physical.error", result)
            return
        with self._store.transaction():
            # These describe a rejected retry/query, not the outcome of the
            # original command; cache loss cannot prove non-execution.
            if frame.fields["terminal"] == "1" and frame.fields["code"] not in {
                "IDEMPOTENCY_CONFLICT", "UNKNOWN_COMMAND", "SESSION_MISMATCH", "NOT_READY"
            }:
                status = "expired" if frame.fields["code"] == "COMMAND_EXPIRED" else "failed"
                self._store.transition_command(command_uuid, status, result)
                self._store.enqueue_outbox(
                    "command_result",
                    {"command_uuid": command_uuid, "status": status, **result},
                    f"command:{command_uuid}:{status}",
                )
            self._store.append_journal("command.error", result, aggregate_id=command_uuid)

    def _correlated_command(self, frame: ProtocolFrame) -> Any:
        record = self._store.command_record(frame.fields["command_uuid"])
        if record is None or self._store.command_attempt_count(frame.fields["command_uuid"]) == 0:
            raise ProtocolViolation("response has no durable dispatch intent")
        envelope = record["payload"]["wire_fields"]
        if any(envelope.get(key) != frame.fields.get(key) for key in ("boot_id", "edge_session")):
            raise ProtocolViolation("response does not match durable command session")
        return record

    def _handle_state(self, frame: ProtocolFrame) -> None:
        self._session.verify_active_frame(frame)
        self._require_capability(frame.fields["actuator_key"], "actuator")
        if "command_uuid" in frame.fields:
            record = self._correlated_command(frame)
            request = record["payload"]["request"]
            if request["operation"] != "all_off" and request.get("actuator_key") != frame.fields["actuator_key"]:
                raise ProtocolViolation("reported state does not match command actuator")
        payload: dict[str, Any] = {
            "boot_id": frame.fields["boot_id"],
            "edge_session": frame.fields["edge_session"],
            "actuator_key": frame.fields["actuator_key"],
            "state": int(frame.fields["state"]),
            "basis": frame.fields["basis"],
            "uptime_ms": int(frame.fields["uptime_ms"]),
        }
        if "command_uuid" in frame.fields:
            payload["command_uuid"] = frame.fields["command_uuid"]
        received_ms = self._session.clock.monotonic_ms()
        observed_at = (
            self._session.clock.now_utc()
            .astimezone(timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )
        with self._store.transaction():
            disposition = self._store.record_reported_state(
                payload, observed_at=observed_at, frame_seq=frame.seq
            )
            if disposition == "conflict":
                raise ProtocolViolation("reported state identity conflict")
            if disposition in {"duplicate", "out_of_order"}:
                return
            if disposition != "inserted":
                raise ProtocolViolation("reported state admission was not confirmed")
            self._store.enqueue_outbox("reported_state", payload, self._event_key(frame))
        self._reported_freshness[payload["actuator_key"]] = (
            received_ms,
            {**payload, "observed_at": observed_at, "frame_seq": frame.seq},
        )

    def _handle_telemetry(self, frame: ProtocolFrame) -> None:
        self._session.verify_active_frame(frame)
        self._require_capability(frame.fields["sensor_key"], "sensor")
        status = TelemetryStatus(frame.fields["status"])
        sample = TelemetrySample(
            sensor_key=frame.fields["sensor_key"],
            unit=frame.fields["unit"],
            status=status,
            uptime_ms=int(frame.fields["uptime_ms"]),
            value=float(frame.fields["value"]) if "value" in frame.fields else None,
            error_code=frame.fields.get("error_code"),
        )
        sample.validate()
        payload: dict[str, Any] = {
            "boot_id": frame.fields["boot_id"],
            "edge_session": frame.fields["edge_session"],
            "sensor_key": sample.sensor_key,
            "unit": sample.unit,
            "status": sample.status.value,
            "uptime_ms": sample.uptime_ms,
            "batch_seq": int(frame.fields["batch_seq"]),
            "batch_size": int(frame.fields["batch_size"]),
            "index": int(frame.fields["index"]),
        }
        if sample.value is not None:
            payload["value"] = sample.value
        if sample.error_code is not None:
            payload["error_code"] = sample.error_code
        self._telemetry.handle(payload)

    def _require_capability(self, key: str, kind: str) -> None:
        if self._session.capabilities.get(key, {}).get("kind") != kind:
            raise ProtocolViolation("event capability was not negotiated")

    def _event_key(self, frame: ProtocolFrame) -> str:
        return (
            f"physical:{self._session.edge_session}:{self._session.boot_id}:"
            f"{frame.seq}:{frame.message_type.lower()}"
        )
