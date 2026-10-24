"""Read-only local presentation; never authorizes control or declares an ACK.

Inputs are copies supplied by the Edge owner, not claims from an IPC client.
No I/O, credentials, persistence, timers or runtime composition live here.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import math
from uuid import RFC_4122, UUID

from .telemetry import SENSOR_UNITS


ACTUATOR_KEYS = (
    "fan", "flora_bloom_pump", "flora_grow_pump", "flora_micro_pump",
    "led_lamp", "water_pump",
)


@dataclass(frozen=True)
class Evidence:
    observed_at: datetime | None
    age_ms: int | None
    freshness: str  # absent / unverified / stale / current
    reason: str


@dataclass(frozen=True)
class SensorSnapshot:
    sensor_key: str
    unit: str
    status: str | None
    value: float | int | None
    error_code: str | None
    evidence: Evidence

    @property
    def is_live(self) -> bool:
        return self.status == "ok" and self.evidence.freshness == "current"


@dataclass(frozen=True)
class ActuatorSnapshot:
    actuator_key: str
    reported_state: int | None
    basis: str | None
    command_uuid: str | None
    evidence: Evidence


@dataclass(frozen=True)
class LocalSnapshot:
    generated_at: datetime
    sensors: tuple[SensorSnapshot, ...]
    actuators: tuple[ActuatorSnapshot, ...]


def project_local_snapshot(
    *,
    now: datetime,
    boot_id: str | None,
    edge_session: str | None,
    link_online: bool,
    telemetry: Mapping,
    reported_states: Mapping,
    telemetry_freshness: Mapping,
    freshness_ms: int,
    reported_freshness: Mapping | None = None,
) -> LocalSnapshot:
    """Project bounded canonical readings without refreshing their timestamps.

    TelemetryCoordinator's monotonic evidence must match the durable sample.
    Migrated/legacy reports and restart caches cannot prove current evidence.
    link_online describes the physical link, independently of API/broker health.
    """
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValueError("snapshot now must be timezone-aware")
    if type(freshness_ms) is not int or freshness_ms < 1:
        raise ValueError("freshness_ms must be a positive integer")
    if type(link_online) is not bool:
        raise ValueError("link_online must be a boolean")
    if any(value is not None and (not isinstance(value, str) or not value)
           for value in (boot_id, edge_session)):
        raise ValueError("physical identity must be a nonempty string or None")
    if reported_freshness is None:
        reported_freshness = {}
    if not all(isinstance(value, Mapping) for value in
               (telemetry, reported_states, telemetry_freshness, reported_freshness)):
        raise ValueError("snapshot inputs must be mappings")
    now = now.astimezone(timezone.utc)
    sensors = []
    for key, unit in SENSOR_UNITS.items():
        record = telemetry.get(key)
        payload = record.get("payload") if isinstance(record, Mapping) else None
        valid = _valid_sample(payload, key, unit)
        if record is None:
            evidence = Evidence(None, None, "absent", "no_sample")
        elif not valid:
            evidence = Evidence(None, None, "unverified", "invalid_sample")
        else:
            evidence = _sensor_evidence(
                record, payload, telemetry_freshness.get(key), now,
                boot_id, edge_session, link_online, freshness_ms,
            )
        sensors.append(SensorSnapshot(
            key, unit, payload["status"] if valid else None,
            payload.get("value") if valid else None,
            payload.get("error_code") if valid else None, evidence,
        ))

    actuators = []
    for key in ACTUATOR_KEYS:
        record = reported_states.get(key)
        valid = (
            isinstance(record, Mapping) and record.get("actuator_key") == key
            and type(record.get("state")) is int and record["state"] in (0, 1)
            and record.get("basis") in ("output_applied", "feedback_verified", "safe_state_applied")
            and (record.get("command_uuid") is None
                 or _command_uuid(record["command_uuid"]))
        )
        observed = _timestamp(record.get("observed_at")) if valid else None
        age = _age(now, observed)
        if record is None:
            evidence = Evidence(None, None, "absent", "no_report")
        elif not valid or observed is None:
            evidence = Evidence(None, None, "unverified", "invalid_report")
        else:
            evidence = _report_evidence(
                record, reported_freshness.get(key), observed, age,
                boot_id, edge_session, link_online, freshness_ms,
            )
        actuators.append(ActuatorSnapshot(
            key, record["state"] if valid else None,
            record["basis"] if valid else None,
            record.get("command_uuid") if valid else None, evidence,
        ))
    return LocalSnapshot(now, tuple(sensors), tuple(actuators))


def _valid_sample(payload: object, key: str, unit: str) -> bool:
    if not isinstance(payload, Mapping):
        return False
    if payload.get("sensor_key") != key or payload.get("unit") != unit:
        return False
    if any(type(payload.get(field)) is not int or not 0 <= payload[field] <= 0xFFFFFFFF
           for field in ("batch_seq", "uptime_ms")):
        return False
    value, error = payload.get("value"), payload.get("error_code")
    if payload.get("status") == "ok":
        return (type(value) in (int, float) and _finite(value) and error is None)
    return (
        payload.get("status") in ("missing", "error") and value is None
        and isinstance(error, str) and bool(error)
    )


def _sensor_evidence(
    record: Mapping, payload: Mapping, monotonic: object, now: datetime,
    boot: str | None, session: str | None, online: bool, limit: int,
) -> Evidence:
    observed = _timestamp(record.get("observed_at"))
    age = _age(now, observed)
    if observed is None:
        return Evidence(None, None, "unverified", "invalid_timestamp")
    if age is None:
        return Evidence(observed, None, "unverified", "clock_future")
    if not boot or not session:
        return Evidence(observed, age, "unverified", "session_unverified")
    if payload.get("boot_id") != boot or payload.get("edge_session") != session:
        return Evidence(observed, age, "stale", "different_session")
    if not online:
        return Evidence(observed, age, "stale", "link_offline")
    if age >= limit:
        return Evidence(observed, age, "stale", "expired")
    if not isinstance(monotonic, Mapping):
        return Evidence(observed, age, "unverified", "no_monotonic_evidence")
    if any(type(monotonic.get(field)) is not type(payload.get(field))
           or monotonic.get(field) != payload.get(field) for field in
           ("boot_id", "batch_seq", "uptime_ms")) or (
        monotonic.get("sample_status") != payload["status"]
    ):
        return Evidence(observed, age, "unverified", "evidence_mismatch")
    elapsed = monotonic.get("age_ms")
    if type(elapsed) is not int or elapsed < 0:
        return Evidence(observed, age, "unverified", "invalid_monotonic_age")
    if elapsed >= limit or monotonic.get("freshness") != "fresh":
        return Evidence(observed, elapsed, "stale", "expired")
    return Evidence(observed, elapsed, "current", "current_session_sample")


def _report_evidence(record, monotonic, observed, age, boot, session, online, limit) -> Evidence:
    if age is None:
        return Evidence(observed, None, "unverified", "clock_future")
    if not boot or not session or any(record.get(key) is None for key in
                                     ("boot_id", "edge_session", "uptime_ms", "frame_seq")):
        return Evidence(observed, age, "unverified", "session_unverified")
    if any(type(record[key]) is not int or not 0 <= record[key] <= 0xFFFFFFFF
           for key in ("uptime_ms", "frame_seq")):
        return Evidence(observed, age, "unverified", "invalid_report_identity")
    if record["boot_id"] != boot or record["edge_session"] != session:
        return Evidence(observed, age, "stale", "different_session")
    if not online:
        return Evidence(observed, age, "stale", "link_offline")
    if age >= limit:
        return Evidence(observed, age, "stale", "expired")
    if not isinstance(monotonic, Mapping):
        return Evidence(observed, age, "unverified", "no_monotonic_evidence")
    fields = ("actuator_key", "state", "basis", "command_uuid", "boot_id",
              "edge_session", "uptime_ms", "frame_seq", "observed_at")
    if any(type(monotonic.get(key)) is not type(record.get(key))
           or monotonic.get(key) != record.get(key) for key in fields):
        return Evidence(observed, age, "unverified", "evidence_mismatch")
    elapsed = monotonic.get("age_ms")
    if type(elapsed) is not int or elapsed < 0:
        return Evidence(observed, age, "unverified", "invalid_monotonic_age")
    if elapsed >= limit:
        return Evidence(observed, elapsed, "stale", "expired")
    return Evidence(observed, elapsed, "current", "current_session_report")


def _finite(value: int | float) -> bool:
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _command_uuid(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = UUID(value)
        return str(parsed) == value and parsed.variant == RFC_4122 and parsed.version in (1, 2, 3, 4, 5)
    except ValueError:
        return False


def _timestamp(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return result.astimezone(timezone.utc) if result.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def _age(now: datetime, observed: datetime | None) -> int | None:
    if observed is None or observed > now:
        return None
    return int((now - observed).total_seconds() * 1000)
