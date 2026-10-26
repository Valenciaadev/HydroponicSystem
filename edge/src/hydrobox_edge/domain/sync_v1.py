"""Strict, transport-neutral validator for the accepted HTTPS sync v1 contract."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import math
import re
from typing import Any, Callable
from uuid import NAMESPACE_URL, RFC_4122, UUID, uuid5

from .errors import ProtocolViolation
from .telemetry import SENSOR_UNITS


MAX_BATCH_EVENTS = 100
MAX_SEQUENCE = 9_223_372_036_854_775_807
_KEY = re.compile(r"^[a-z][a-z0-9_-]{2,63}$")
_ERROR_CODE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
_DETAIL_CODE = re.compile(r"^[A-Z][A-Z0-9_.-]{1,95}$")
_DECIMAL = re.compile(r"^(?:0\.(?!000)\d{3}|[1-9]\d{0,6}\.\d{3})$")
_TIMESTAMP = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$"
)
_BATCH_KEYS = frozenset({"batch_uuid", "payload_version", "device_key", "events"})
_EVENT_KEYS = frozenset(
    {
        "event_uuid",
        "event_type",
        "payload_version",
        "source_key",
        "source_sequence",
        "occurred_at",
        "aggregate_type",
        "aggregate_key",
        "correlation_uuid",
        "causation_uuid",
        "payload",
    }
)
_BASE_COMMAND_KEYS = frozenset(
    {"command_uuid", "boot_id", "edge_session", "uptime_ms"}
)
_BASIS = frozenset({"output_applied", "feedback_verified", "safe_state_applied"})


class SyncContractError(ProtocolViolation):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def event_uuid_for(site_key: str, device_key: str, idempotency_key: str) -> str:
    """Return the stable cross-retry UUID for one local outbox identity."""
    _require_key(site_key, "site_key")
    _require_key(device_key, "device_key")
    if not isinstance(idempotency_key, str) or not idempotency_key:
        _invalid("idempotency_key is required")
    return str(uuid5(NAMESPACE_URL, f"hydrobox-sync-v1:{site_key}:{device_key}:{idempotency_key}"))


def batch_uuid_for(device_key: str, event_uuids: Sequence[str]) -> str:
    """Return a deterministic batch identity for an ordered retry set."""
    _require_key(device_key, "device_key")
    if not event_uuids:
        _invalid("batch requires at least one event UUID")
    normalized = [_require_uuid(value, "event_uuid") for value in event_uuids]
    return str(uuid5(NAMESPACE_URL, f"hydrobox-sync-batch-v1:{device_key}:{','.join(normalized)}"))


def canonical_json(value: Mapping[str, Any]) -> str:
    try:
        return json.dumps(
            value,
            separators=(",", ":"),
            sort_keys=True,
            ensure_ascii=True,
            allow_nan=False,
        )
    except (TypeError, ValueError) as error:
        raise SyncContractError("sync.payload_invalid", "sync payload is not canonical JSON") from error


def validate_batch(batch: Mapping[str, Any], *, expected_device_key: str | None = None) -> None:
    if not isinstance(batch, Mapping):
        _invalid("sync batch must be an object")
    _require_fields(batch, _BATCH_KEYS, "sync batch")
    _require_uuid(batch.get("batch_uuid"), "batch_uuid")
    if batch.get("payload_version") != 1:
        _invalid("sync batch payload_version must be 1")
    device_key = _require_key(batch.get("device_key"), "device_key")
    if expected_device_key is not None and device_key != expected_device_key:
        raise SyncContractError("sync.identity_mismatch", "sync batch device identity does not match")
    events = batch.get("events")
    if not isinstance(events, list) or not 1 <= len(events) <= MAX_BATCH_EVENTS:
        _invalid("sync batch events must contain between 1 and 100 items")
    event_uuids: set[str] = set()
    sequences: set[int] = set()
    previous_sequence = 0
    for event in events:
        if not isinstance(event, Mapping):
            _invalid("sync event must be an object")
        validate_event(event, device_key=device_key)
        event_uuid = str(event["event_uuid"])
        sequence = int(event["source_sequence"])
        if event_uuid in event_uuids:
            _invalid("sync batch event_uuid values must be unique")
        if sequence in sequences or sequence <= previous_sequence:
            raise SyncContractError(
                "sync.sequence_conflict",
                "source_sequence must be unique and strictly increasing within a batch",
            )
        event_uuids.add(event_uuid)
        sequences.add(sequence)
        previous_sequence = sequence
    expected_batch_uuid = batch_uuid_for(
        device_key,
        [str(event["event_uuid"]) for event in events],
    )
    if batch.get("batch_uuid") != expected_batch_uuid:
        _invalid("batch_uuid does not match the ordered event identities")


def validate_event(event: Mapping[str, Any], *, device_key: str) -> None:
    if not isinstance(event, Mapping):
        _invalid("sync event must be an object")
    _require_fields(event, _EVENT_KEYS, "sync event")
    _require_uuid(event.get("event_uuid"), "event_uuid")
    if event.get("payload_version") != 1:
        _invalid("sync event payload_version must be 1")
    if event.get("source_key") != device_key:
        raise SyncContractError("sync.identity_mismatch", "sync event source_key does not match device")
    sequence = event.get("source_sequence")
    if type(sequence) is not int or not 1 <= sequence <= MAX_SEQUENCE:
        _invalid("source_sequence is outside the supported range")
    _timestamp(event.get("occurred_at"))
    for field in ("correlation_uuid", "causation_uuid"):
        value = event.get(field)
        if value is not None:
            _require_uuid(value, field)
    aggregate_key = event.get("aggregate_key")
    if not isinstance(aggregate_key, str) or not 1 <= len(aggregate_key) <= 100:
        _invalid("aggregate_key is invalid")
    payload = event.get("payload")
    if not isinstance(payload, Mapping):
        _invalid("sync event payload must be an object")
    event_type = event.get("event_type")
    validator = _EVENT_VALIDATORS.get(event_type)
    if validator is None:
        raise SyncContractError("sync.unsupported_event", "sync event_type is unsupported")
    expected_aggregate, validate_payload = validator
    if event.get("aggregate_type") != expected_aggregate:
        _invalid("aggregate_type does not match event_type")
    if event_type == "device.health_reported" and aggregate_key != device_key:
        raise SyncContractError(
            "sync.identity_mismatch",
            "device health aggregate_key does not match source device",
        )
    validate_payload(payload, aggregate_key, str(event["occurred_at"]))
    if event_type == "command.rejected" and (
        event["correlation_uuid"] != payload["command_uuid"]
        or event["causation_uuid"] is not None
    ):
        _invalid("command rejection correlation must identify the command without causation")


def _validate_telemetry(payload: Mapping[str, Any], aggregate_key: str, occurred_at: str) -> None:
    expected = frozenset(
        {"measurement_uuid", "boot_id", "edge_session", "batch_seq", "batch_status", "readings"}
    )
    _require_fields(payload, expected, "telemetry payload")
    measurement_uuid = _require_uuid(payload.get("measurement_uuid"), "measurement_uuid")
    if aggregate_key != measurement_uuid:
        _invalid("measurement aggregate_key does not match measurement_uuid")
    _require_boot_id(payload.get("boot_id"))
    _require_uuid(payload.get("edge_session"), "edge_session")
    batch_seq = payload.get("batch_seq")
    if type(batch_seq) is not int or not 0 <= batch_seq <= 0xFFFFFFFF:
        _invalid("telemetry batch_seq is invalid")
    batch_status = payload.get("batch_status")
    if batch_status not in {"complete", "partial"}:
        _invalid("telemetry batch_status is invalid")
    readings = payload.get("readings")
    if not isinstance(readings, list) or not 1 <= len(readings) <= len(SENSOR_UNITS):
        _invalid("telemetry readings count is invalid")
    seen: set[str] = set()
    for reading in readings:
        _validate_reading(reading)
        sensor_key = str(reading["sensor_key"])
        if sensor_key in seen:
            _invalid("telemetry sensor_key values must be unique")
        seen.add(sensor_key)
    if batch_status == "complete" and seen != set(SENSOR_UNITS):
        _invalid("complete telemetry requires all canonical sensors")


def _validate_reading(reading: object) -> None:
    if not isinstance(reading, Mapping):
        _invalid("telemetry reading must be an object")
    base = {"sensor_key", "unit", "status", "uptime_ms"}
    allowed = base | {"value", "error_code"}
    if not base.issubset(reading.keys()) or not set(reading.keys()).issubset(allowed):
        _invalid("telemetry reading fields do not match schema v1")
    sensor_key = reading.get("sensor_key")
    if SENSOR_UNITS.get(sensor_key) != reading.get("unit"):
        _invalid("telemetry sensor_key and unit do not match")
    uptime = reading.get("uptime_ms")
    if type(uptime) is not int or not 0 <= uptime <= 0xFFFFFFFF:
        _invalid("telemetry uptime_ms is invalid")
    status = reading.get("status")
    if status == "ok":
        value = reading.get("value")
        try:
            finite = (
                not isinstance(value, bool)
                and isinstance(value, (int, float))
                and math.isfinite(value)
            )
        except OverflowError:
            finite = False
        if not finite:
            _invalid("ok telemetry requires a finite value")
        if "error_code" in reading:
            _invalid("ok telemetry cannot contain error_code")
    elif status in {"missing", "error"}:
        if "value" in reading or not isinstance(reading.get("error_code"), str) or not reading["error_code"]:
            _invalid("missing/error telemetry requires error_code and no value")
    else:
        _invalid("telemetry status is invalid")


def _validate_command_received(payload: Mapping[str, Any], aggregate_key: str, occurred_at: str) -> None:
    _require_fields(payload, frozenset({"command_uuid", "transport", "received_at"}), "command receipt")
    _matching_uuid(payload, aggregate_key, "command_uuid")
    if payload.get("transport") not in {"mqtt", "https"}:
        _invalid("command receipt transport is invalid")
    if _timestamp(payload.get("received_at")) != _timestamp(occurred_at):
        _invalid("command received_at must equal occurred_at")


def _validate_command_stage(
    payload: Mapping[str, Any],
    aggregate_key: str,
    occurred_at: str,
    *,
    completed: bool,
) -> None:
    allowed = _BASE_COMMAND_KEYS | {"basis"}
    if not _BASE_COMMAND_KEYS.issubset(payload.keys()) or not set(payload.keys()).issubset(allowed):
        _invalid("command evidence fields do not match schema v1")
    _matching_uuid(payload, aggregate_key, "command_uuid")
    _require_boot_id(payload.get("boot_id"))
    _require_uuid(payload.get("edge_session"), "edge_session")
    _uptime(payload.get("uptime_ms"))
    basis = payload.get("basis")
    if completed and basis not in _BASIS:
        _invalid("completed command requires a valid basis")
    if not completed and basis is not None and basis not in _BASIS:
        _invalid("accepted command basis is invalid")


def _validate_command_failed(payload: Mapping[str, Any], aggregate_key: str, occurred_at: str) -> None:
    _require_fields(
        payload,
        frozenset({"command_uuid", "outcome", "code", "uptime_ms"}),
        "command failure",
    )
    _matching_uuid(payload, aggregate_key, "command_uuid")
    if payload.get("outcome") not in {"failed", "expired"}:
        _invalid("command failure outcome is invalid")
    if not isinstance(payload.get("code"), str) or _ERROR_CODE.fullmatch(str(payload["code"])) is None:
        _invalid("command failure code is invalid")
    _uptime(payload.get("uptime_ms"))


def validate_command_rejection(payload: Mapping[str, Any], aggregate_key: str, occurred_at: str) -> None:
    _require_fields(
        payload,
        frozenset({"command_uuid", "actuator_key", "authority_change_uuid", "reason", "rejected_at"}),
        "command rejection",
    )
    _matching_uuid(payload, aggregate_key, "command_uuid")
    _require_uuid(payload.get("authority_change_uuid"), "authority_change_uuid")
    if (
        not isinstance(payload.get("actuator_key"), str)
        or payload["actuator_key"] not in {"water_pump", "led_lamp", "fan"}
    ):
        _invalid("command rejection actuator is not reversible")
    if (
        not isinstance(payload.get("reason"), str)
        or payload["reason"] not in {"authority_conflict", "message_expired"}
    ):
        _invalid("command rejection reason is invalid")
    if _timestamp(payload.get("rejected_at")) != _timestamp(occurred_at):
        _invalid("rejected_at must equal occurred_at")


def _validate_reported_state(payload: Mapping[str, Any], aggregate_key: str, occurred_at: str) -> None:
    required = {"actuator_key", "state", "basis", "boot_id", "edge_session", "uptime_ms"}
    allowed = required | {"command_uuid"}
    if not required.issubset(payload.keys()) or not set(payload.keys()).issubset(allowed):
        _invalid("reported state fields do not match schema v1")
    actuator_key = _require_key(payload.get("actuator_key"), "actuator_key")
    if aggregate_key != actuator_key:
        _invalid("actuator aggregate_key does not match actuator_key")
    if type(payload.get("state")) is not int or payload["state"] not in (0, 1):
        _invalid("reported state is invalid")
    if payload.get("basis") not in _BASIS:
        _invalid("reported state basis is invalid")
    _require_boot_id(payload.get("boot_id"))
    _require_uuid(payload.get("edge_session"), "edge_session")
    _uptime(payload.get("uptime_ms"))
    if "command_uuid" in payload:
        _require_uuid(payload.get("command_uuid"), "command_uuid")


def _validate_dosing_received(payload: Mapping[str, Any], aggregate_key: str, occurred_at: str) -> None:
    _require_fields(payload, frozenset({"request_uuid", "transport", "received_at"}), "dosing receipt")
    _matching_uuid(payload, aggregate_key, "request_uuid")
    if payload.get("transport") not in {"mqtt", "https"}:
        _invalid("dosing receipt transport is invalid")
    if _timestamp(payload.get("received_at")) != _timestamp(occurred_at):
        _invalid("dosing received_at must equal occurred_at")


def _validate_nutrient_applied(payload: Mapping[str, Any], aggregate_key: str, occurred_at: str) -> None:
    expected = frozenset(
        {
            "application_uuid", "request_uuid", "command_uuid", "nutrient_key",
            "actuator_key", "amount_ml", "evidence_basis", "applied_at",
        }
    )
    _require_fields(payload, expected, "nutrient application")
    application_uuid = _require_uuid(payload.get("application_uuid"), "application_uuid")
    if aggregate_key != application_uuid:
        _invalid("application aggregate_key does not match application_uuid")
    _require_uuid(payload.get("request_uuid"), "request_uuid")
    _require_uuid(payload.get("command_uuid"), "command_uuid")
    _require_key(payload.get("nutrient_key"), "nutrient_key")
    _require_key(payload.get("actuator_key"), "actuator_key")
    amount = payload.get("amount_ml")
    if not isinstance(amount, str) or _DECIMAL.fullmatch(amount) is None:
        _invalid("amount_ml must be a positive canonical decimal")
    try:
        if Decimal(amount) <= 0:
            _invalid("amount_ml must be positive")
    except InvalidOperation as error:
        raise SyncContractError("sync.payload_invalid", "amount_ml is invalid") from error
    if payload.get("evidence_basis") not in {"output_applied", "feedback_verified"}:
        _invalid("nutrient evidence_basis is invalid")
    if _timestamp(payload.get("applied_at")) != _timestamp(occurred_at):
        _invalid("applied_at must equal occurred_at")


def _validate_health(payload: Mapping[str, Any], aggregate_key: str, occurred_at: str) -> None:
    _require_fields(payload, frozenset({"status", "observed_at", "components"}), "health payload")
    if payload.get("status") not in {
        "starting", "ready", "degraded_remote", "degraded_hardware",
        "degraded_storage", "stopping",
    }:
        _invalid("runtime health status is invalid")
    if _timestamp(payload.get("observed_at")) != _timestamp(occurred_at):
        _invalid("health observed_at must equal occurred_at")
    components = payload.get("components")
    if not isinstance(components, list) or not 1 <= len(components) <= 16:
        _invalid("health components count is invalid")
    seen: set[str] = set()
    for component in components:
        if not isinstance(component, Mapping):
            _invalid("health component must be an object")
        _require_fields(
            component,
            frozenset({"component_key", "state", "detail_code", "updated_at"}),
            "health component",
        )
        key = _require_key(component.get("component_key"), "component_key")
        if key in seen:
            _invalid("health component_key values must be unique")
        seen.add(key)
        if component.get("state") not in {"starting", "online", "offline", "degraded", "failed", "stopped"}:
            _invalid("health component state is invalid")
        if (
            not isinstance(component.get("detail_code"), str)
            or _DETAIL_CODE.fullmatch(str(component["detail_code"])) is None
        ):
            _invalid("health detail_code is invalid")
        _timestamp(component.get("updated_at"))
    _require_key(aggregate_key, "device aggregate_key")


def _matching_uuid(payload: Mapping[str, Any], aggregate_key: str, field: str) -> str:
    value = _require_uuid(payload.get(field), field)
    if aggregate_key != value:
        _invalid(f"{field} does not match aggregate_key")
    return value


def _require_fields(value: Mapping[str, Any], expected: frozenset[str], label: str) -> None:
    if frozenset(value.keys()) != expected:
        _invalid(f"{label} fields do not match schema v1")


def _require_uuid(value: object, field: str) -> str:
    if not isinstance(value, str):
        _invalid(f"{field} is not a canonical UUID")
    try:
        parsed = UUID(value)
    except ValueError as error:
        raise SyncContractError("sync.payload_invalid", f"{field} is not a canonical UUID") from error
    if str(parsed) != value or parsed.version not in {1, 2, 3, 4, 5} or parsed.variant != RFC_4122:
        _invalid(f"{field} is not a canonical UUID")
    return value


def _require_key(value: object, field: str) -> str:
    if not isinstance(value, str) or _KEY.fullmatch(value) is None:
        _invalid(f"{field} is invalid")
    return value


def _require_boot_id(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{16}", value) is None:
        _invalid("boot_id is invalid")
    return value


def _uptime(value: object) -> int:
    if type(value) is not int or not 0 <= value <= 0xFFFFFFFF:
        _invalid("uptime_ms is invalid")
    return int(value)


def _timestamp(value: object) -> datetime:
    if not isinstance(value, str) or _TIMESTAMP.fullmatch(value) is None:
        _invalid("timestamp must be RFC 3339 UTC Z")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as error:
        raise SyncContractError("sync.payload_invalid", "timestamp is invalid") from error
    return parsed.astimezone(timezone.utc)


def _invalid(message: str) -> None:
    raise SyncContractError("sync.payload_invalid", message)


_EVENT_VALIDATORS: dict[str, tuple[str, Callable[[Mapping[str, Any], str, str], None]]] = {
    "telemetry.measurement_captured": ("measurement", _validate_telemetry),
    "command.received": ("command", _validate_command_received),
    "command.accepted": (
        "command",
        lambda payload, key, occurred: _validate_command_stage(payload, key, occurred, completed=False),
    ),
    "command.completed": (
        "command",
        lambda payload, key, occurred: _validate_command_stage(payload, key, occurred, completed=True),
    ),
    "command.failed": ("command", _validate_command_failed),
    "command.rejected": ("command", validate_command_rejection),
    "actuator.state_reported": ("actuator", _validate_reported_state),
    "dosing_request.received": ("dosing_request", _validate_dosing_received),
    "nutrient.applied": ("nutrient_application", _validate_nutrient_applied),
    "device.health_reported": ("device", _validate_health),
}


SYNC_EVENT_TYPES = frozenset(_EVENT_VALIDATORS)
