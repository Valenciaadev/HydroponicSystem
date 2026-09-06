"""Durable protocol-v1 telemetry batches and conservative freshness."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping

from ..domain.errors import ProtocolViolation
from ..domain.telemetry import SENSOR_UNITS
from ..ports.clock import Clock
from ..ports.event_store import EventStore


@dataclass(frozen=True)
class TelemetryDisposition:
    accepted: bool
    disposition: str
    batch_status: str | None = None


class TelemetryCoordinator:
    def __init__(
        self,
        *,
        store: EventStore,
        clock: Clock,
        batch_timeout_ms: int = 2_000,
        freshness_ms: int = 5_000,
        open_batch_limit: int = 64,
    ):
        if any(
            type(value) is not int or value < 1
            for value in (batch_timeout_ms, freshness_ms, open_batch_limit)
        ):
            raise ValueError("telemetry policies must be positive integers")
        if open_batch_limit > 999:
            raise ValueError("open telemetry batch limit cannot exceed 999")
        self._store = store
        self._clock = clock
        self._batch_timeout_ms = batch_timeout_ms
        self._freshness_ms = freshness_ms
        self._open_batch_limit = open_batch_limit
        self._freshness: dict[str, tuple[int, dict[str, Any]]] = {}
        self._last_batch_seq: dict[str, int] = {}

    def handle(self, payload: Mapping[str, Any]) -> TelemetryDisposition:
        if payload.get("batch_size") != 6:
            raise ProtocolViolation("protocol v1 telemetry batch_size must be 6")
        observed_at = _format_utc(self._clock.now_utc())
        now_ms = self._clock.monotonic_ms()
        sequence_update: tuple[str, int] | None = None
        summary_status: str | None = None
        with self._store.transaction():
            result = self._store.register_telemetry_sample(payload, observed_at)
            disposition = str(result["disposition"])
            if disposition == "conflict":
                raise ProtocolViolation("telemetry batch identity conflict")
            if disposition != "inserted":
                return TelemetryDisposition(False, disposition, result.get("status"))

            boot_id = str(payload["boot_id"])
            batch_seq = int(payload["batch_seq"])
            if int(result["received_count"]) == 1:
                sequence_update = self._record_sequence_evidence(boot_id, batch_seq)
            self._store.append_journal(
                "telemetry.sample",
                {
                    "batch_seq": batch_seq,
                    "index": int(payload["index"]),
                    "sensor_key": payload["sensor_key"],
                    "status": payload["status"],
                },
                aggregate_id=f"{boot_id}:{batch_seq}",
            )
            self._store.enqueue_outbox(
                "telemetry",
                payload,
                f"telemetry:{boot_id}:{batch_seq}:{int(payload['index'])}",
            )
            if int(result["received_count"]) == 6:
                self._close_batch(boot_id, batch_seq, "complete", observed_at, "complete")
                summary_status = "complete"
            self._enforce_open_limit(observed_at)

        if sequence_update is not None:
            self._last_batch_seq[sequence_update[0]] = sequence_update[1]
        self._freshness[str(payload["sensor_key"])] = (now_ms, dict(payload))
        return TelemetryDisposition(True, "inserted", summary_status)

    def expire(self) -> int:
        now = self._clock.now_utc()
        observed_at = _format_utc(now)
        expired = []
        for batch in self._store.open_telemetry_batches(1000):
            first = _parse_utc(str(batch["first_observed_at"]))
            if (now - first).total_seconds() * 1000 >= self._batch_timeout_ms:
                expired.append(batch)
        if not expired:
            return 0
        with self._store.transaction():
            for batch in expired:
                self._close_batch(
                    str(batch["boot_id"]), int(batch["batch_seq"]),
                    "partial", observed_at, "timeout",
                )
        return len(expired)

    def close_open_batches(self) -> int:
        batches = list(self._store.open_telemetry_batches(1000))
        if not batches:
            return 0
        closed_at = _format_utc(self._clock.now_utc())
        with self._store.transaction():
            for batch in batches:
                self._close_batch(
                    str(batch["boot_id"]), int(batch["batch_seq"]),
                    "partial", closed_at, "session_end",
                )
        return len(batches)

    def freshness_snapshot(self) -> Mapping[str, Mapping[str, Any]]:
        now_ms = self._clock.monotonic_ms()
        snapshot: dict[str, Mapping[str, Any]] = {}
        for sensor_key in SENSOR_UNITS:
            reading = self._freshness.get(sensor_key)
            if reading is None:
                snapshot[sensor_key] = {"freshness": "never", "age_ms": None}
                continue
            observed_ms, payload = reading
            age_ms = now_ms - observed_ms
            snapshot[sensor_key] = {
                "freshness": "fresh" if 0 <= age_ms < self._freshness_ms else "stale",
                "age_ms": max(age_ms, 0),
                "sample_status": payload["status"],
                "boot_id": payload["boot_id"],
                "batch_seq": payload["batch_seq"],
                "uptime_ms": payload["uptime_ms"],
            }
        return snapshot

    def _record_sequence_evidence(self, boot_id: str, batch_seq: int) -> tuple[str, int] | None:
        previous = self._last_batch_seq.get(boot_id)
        if previous is None:
            return boot_id, batch_seq
        delta = (batch_seq - previous) & 0xFFFFFFFF
        if delta == 0:
            return None
        if delta < 0x80000000:
            if delta > 1:
                self._store.append_journal(
                    "telemetry.batch_gap",
                    {"previous_batch_seq": previous, "batch_seq": batch_seq, "missing_count": delta - 1},
                    aggregate_id=boot_id,
                )
            return boot_id, batch_seq
        self._store.append_journal(
            "telemetry.batch_reordered",
            {"latest_batch_seq": previous, "batch_seq": batch_seq},
            aggregate_id=boot_id,
        )
        return None

    def _enforce_open_limit(self, closed_at: str) -> None:
        batches = list(self._store.open_telemetry_batches(self._open_batch_limit + 1))
        overflow = len(batches) - self._open_batch_limit
        for batch in batches[:max(overflow, 0)]:
            self._close_batch(
                str(batch["boot_id"]), int(batch["batch_seq"]),
                "partial", closed_at, "capacity",
            )

    def _close_batch(
        self, boot_id: str, batch_seq: int, status: str, closed_at: str, reason: str
    ) -> None:
        summary = dict(self._store.close_telemetry_batch(boot_id, batch_seq, status, closed_at))
        summary["reason"] = reason
        self._store.append_journal(
            f"telemetry.batch_{status}", summary, aggregate_id=f"{boot_id}:{batch_seq}"
        )
        self._store.enqueue_outbox(
            "telemetry_batch", summary, f"telemetry-batch:{boot_id}:{batch_seq}"
        )


def _format_utc(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("telemetry clock must return timezone-aware UTC")
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _parse_utc(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("stored telemetry timestamp is invalid") from error
    if parsed.tzinfo is None:
        raise ValueError("stored telemetry timestamp must be timezone-aware")
    return parsed.astimezone(timezone.utc)
