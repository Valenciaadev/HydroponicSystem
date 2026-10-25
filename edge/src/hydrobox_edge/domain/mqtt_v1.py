"""Strict, transport-neutral validator for the accepted MQTT v1 contract."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import re
from typing import Any
from uuid import RFC_4122, UUID

from .errors import ProtocolViolation


MAX_MESSAGE_BYTES = 65_536
_KEY = re.compile(r"^[a-z][a-z0-9_-]{2,63}$")
_DECIMAL = re.compile(r"^(?:0\.(?!000)\d{3}|[1-9]\d{0,6}\.\d{3})$")
_ENVELOPE_KEYS = frozenset(
    {
        "schema",
        "message_id",
        "site_key",
        "device_key",
        "source_key",
        "occurred_at",
        "correlation_id",
        "causation_id",
        "expires_at",
        "payload",
    }
)
_COMMAND_KEYS = frozenset(
    {"command_uuid", "actuator_key", "command_key", "target_state", "duration_ms", "requested_at"}
)
_DOSING_KEYS = frozenset(
    {"request_uuid", "nutrient_key", "actuator_key", "amount_ml", "requested_at"}
)
_ACTUATORS = frozenset(
    {
        "flora_grow_pump",
        "flora_micro_pump",
        "flora_bloom_pump",
        "water_pump",
        "led_lamp",
        "fan",
    }
)
_NUTRIENT_ACTUATORS = {
    "flora_grow": "flora_grow_pump",
    "flora_micro": "flora_micro_pump",
    "flora_bloom": "flora_bloom_pump",
}


class MqttContractError(ProtocolViolation):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def command_topic(site_key: str, device_key: str) -> str:
    _require_key(site_key, "site_key")
    _require_key(device_key, "device_key")
    return f"hydrobox/v1/sites/{site_key}/devices/{device_key}/commands"


def dosing_topic(site_key: str, device_key: str) -> str:
    _require_key(site_key, "site_key")
    _require_key(device_key, "device_key")
    return f"hydrobox/v1/sites/{site_key}/devices/{device_key}/dosing-requests"


def decode_message(topic: str, wire: bytes, *, now: datetime | None = None) -> Mapping[str, Any]:
    value = decode_payload(wire)
    validate_message(topic, value, now=now)
    return value


def decode_payload(wire: bytes) -> Mapping[str, Any]:
    """Strict JSON boundary shared by versioned validators, without retagging."""
    if not isinstance(wire, bytes) or not wire or len(wire) > MAX_MESSAGE_BYTES:
        _invalid("MQTT payload size is invalid")
    try:
        text = wire.decode("utf-8", errors="strict")
        value = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise MqttContractError("mqtt.payload_invalid", "MQTT payload is not strict JSON UTF-8") from error
    if not isinstance(value, dict):
        _invalid("MQTT envelope must be an object")
    return value


def validate_message(topic: str, envelope: Mapping[str, Any], *, now: datetime | None = None) -> None:
    _require_fields(envelope, _ENVELOPE_KEYS)
    _require_uuid(envelope.get("message_id"), "message_id")
    _require_uuid(envelope.get("correlation_id"), "correlation_id")
    if envelope.get("causation_id") is not None:
        _require_uuid(envelope.get("causation_id"), "causation_id")
    site_key = _require_key(envelope.get("site_key"), "site_key")
    device_key = _require_key(envelope.get("device_key"), "device_key")
    if envelope.get("source_key") != "api":
        _invalid("source_key must be api")

    occurred_at = _timestamp(envelope.get("occurred_at"))
    expires_at = _timestamp(envelope.get("expires_at"))
    if expires_at <= occurred_at:
        _invalid("expires_at must be after occurred_at")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("MQTT validation clock must be timezone-aware")
    if expires_at <= current.astimezone(timezone.utc):
        raise MqttContractError("mqtt.message_expired", "MQTT message is expired")

    schema = envelope.get("schema")
    if schema == "hydrobox.command-request.v1":
        expected_topic = command_topic(site_key, device_key)
        _validate_command(envelope, occurred_at)
    elif schema == "hydrobox.dosing-request.v1":
        expected_topic = dosing_topic(site_key, device_key)
        _validate_dosing(envelope, occurred_at)
    else:
        _invalid("unsupported MQTT schema")
    if topic != expected_topic:
        raise MqttContractError("mqtt.topic_mismatch", "MQTT topic does not match envelope identity")


def _validate_command(envelope: Mapping[str, Any], occurred_at: datetime) -> None:
    payload = envelope.get("payload")
    if not isinstance(payload, Mapping):
        _invalid("command payload must be an object")
    _require_fields(payload, _COMMAND_KEYS)
    command_uuid = _require_uuid(payload.get("command_uuid"), "command_uuid")
    _require_identity(envelope, command_uuid)
    actuator_key = payload.get("actuator_key")
    if actuator_key not in _ACTUATORS:
        _invalid("invalid actuator_key")
    if _timestamp(payload.get("requested_at")) != occurred_at:
        _invalid("requested_at must equal occurred_at")
    if payload.get("command_key") == "set_state":
        if type(payload.get("target_state")) is not int or payload["target_state"] not in (0, 1):
            _invalid("invalid set_state target")
        if payload.get("duration_ms") is not None:
            _invalid("set_state duration_ms must be null")
    elif payload.get("command_key") == "run_for":
        duration = payload.get("duration_ms")
        if type(duration) is not int or not 1 <= duration <= 86_400_000:
            _invalid("invalid run_for duration")
        if payload.get("target_state") is not None:
            _invalid("run_for target_state must be null")
    else:
        _invalid("unsupported command_key")


def _validate_dosing(envelope: Mapping[str, Any], occurred_at: datetime) -> None:
    payload = envelope.get("payload")
    if not isinstance(payload, Mapping):
        _invalid("dosing payload must be an object")
    _require_fields(payload, _DOSING_KEYS)
    request_uuid = _require_uuid(payload.get("request_uuid"), "request_uuid")
    _require_identity(envelope, request_uuid)
    if _timestamp(payload.get("requested_at")) != occurred_at:
        _invalid("requested_at must equal occurred_at")
    nutrient = payload.get("nutrient_key")
    if not isinstance(nutrient, str) or nutrient not in _NUTRIENT_ACTUATORS:
        _invalid("invalid nutrient_key")
    if payload.get("actuator_key") != _NUTRIENT_ACTUATORS[nutrient]:
        _invalid("nutrient and actuator keys do not match")
    amount = payload.get("amount_ml")
    if not isinstance(amount, str) or _DECIMAL.fullmatch(amount) is None:
        _invalid("amount_ml must be a positive canonical decimal")
    try:
        if Decimal(amount) <= 0:
            _invalid("amount_ml must be positive")
    except InvalidOperation as error:
        raise MqttContractError("mqtt.payload_invalid", "amount_ml is invalid") from error


def _require_identity(envelope: Mapping[str, Any], domain_uuid: str) -> None:
    if envelope.get("message_id") != domain_uuid or envelope.get("correlation_id") != domain_uuid:
        raise MqttContractError("mqtt.identity_mismatch", "MQTT message identities do not match")


def _require_fields(value: Mapping[str, Any], expected: frozenset[str]) -> None:
    if frozenset(value.keys()) != expected:
        _invalid("MQTT object fields do not match schema v1")


def _require_uuid(value: object, field: str) -> str:
    if not isinstance(value, str):
        _invalid(f"{field} is not a canonical UUID")
    try:
        parsed = UUID(value)
    except ValueError as error:
        raise MqttContractError("mqtt.payload_invalid", f"{field} is not a canonical UUID") from error
    if str(parsed) != value or parsed.version not in {1, 2, 3, 4, 5} or parsed.variant != RFC_4122:
        _invalid(f"{field} is not a canonical UUID")
    return value


def _require_key(value: object, field: str) -> str:
    if not isinstance(value, str) or _KEY.fullmatch(value) is None:
        _invalid(f"{field} is invalid")
    return value


def _timestamp(value: object) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        _invalid("timestamp must be RFC 3339 UTC Z")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as error:
        raise MqttContractError("mqtt.payload_invalid", "timestamp is invalid") from error
    return parsed.astimezone(timezone.utc)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            _invalid("duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    _invalid(f"non-finite JSON number {value} is forbidden")


def _invalid(message: str) -> None:
    raise MqttContractError("mqtt.payload_invalid", message)
