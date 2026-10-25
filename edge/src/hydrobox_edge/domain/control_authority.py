"""Pure control-fence contract; no grants, persistence or physical dispatch."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
import hashlib
import re

from .local_command_registration import REVERSIBLE_ACTUATORS, _fields, _utc
from .mqtt_v1 import MqttContractError, command_topic, decode_payload, validate_message
from .sync_v1 import SyncContractError, _require_key, _require_uuid, canonical_json


SCHEMA = "hydrobox.control-authority-change.v1"
COMMAND_SCHEMA = "hydrobox.command-request.v2"
LOCAL_HOLD_MS = 300_000
OUTBOX_TOPIC = "control_authority_change"
_CHANGE_FIELDS = {
    "schema", "site_key", "device_key", "actuator_key", "change_uuid",
    "previous_change_uuid", "mode", "reason", "command_uuid", "occurred_at", "hold_ms",
}
_COMMAND_FIELDS = {
    "schema", "message_id", "site_key", "device_key", "source_key", "occurred_at",
    "correlation_id", "causation_id", "expires_at", "payload", "authority_change_uuid",
}


def publication_key(change_uuid: str) -> str:
    return f"control-authority:{change_uuid}"


def validate_change(value: object) -> None:
    try:
        _fields(value, _CHANGE_FIELDS)
        if value["schema"] != SCHEMA:
            _invalid()
        _require_key(value["site_key"], "site_key")
        _require_key(value["device_key"], "device_key")
        if not isinstance(value["actuator_key"], str) or value["actuator_key"] not in REVERSIBLE_ACTUATORS:
            _invalid()
        _require_uuid(value["change_uuid"], "change_uuid")
        previous = value["previous_change_uuid"]
        if previous is not None:
            _require_uuid(previous, "previous_change_uuid")
            if previous == value["change_uuid"]:
                _invalid()
        _utc(value["occurred_at"])
        if type(value["hold_ms"]) is not int:
            _invalid()
        if value["reason"] == "initialized":
            if previous is not None or value["mode"] != "automatic" or value["hold_ms"] != 0 or value["command_uuid"] is not None:
                _invalid()
        elif value["reason"] == "local_command":
            if previous is None or value["mode"] != "local" or value["hold_ms"] != LOCAL_HOLD_MS:
                _invalid()
            _require_uuid(value["command_uuid"], "command_uuid")
        elif value["reason"] == "local_period_elapsed":
            if previous is None or value["mode"] != "automatic" or value["hold_ms"] != 0 or value["command_uuid"] is not None:
                _invalid()
        else:
            _invalid()
    except SyncContractError as error:
        raise SyncContractError("sync.control_authority_invalid", "invalid control authority contract") from error


def change_hash(change: object) -> str:
    validate_change(change)
    return hashlib.sha256(canonical_json(change).encode("ascii")).hexdigest()


def validate_transition(change: object, *, current: object | None) -> str:
    """Validate a successor, not history lookup or elapsed-time evidence.

    A repository must resolve older duplicate receipts first and atomically
    compare/replace its current head. UUIDs are opaque, never sortable clocks.
    """
    digest = change_hash(change)
    if current is None:
        if change["reason"] != "initialized":
            _conflict()
        return "registered"
    validate_change(current)
    if any(change[key] != current[key] for key in ("site_key", "device_key", "actuator_key")):
        _conflict()
    if change["change_uuid"] == current["change_uuid"]:
        if digest != change_hash(current):
            _conflict()
        return "duplicate"
    if change["previous_change_uuid"] != current["change_uuid"]:
        _conflict()
    if change["reason"] == "local_period_elapsed" and current["mode"] != "local":
        _conflict()
    if change["reason"] == "local_command" and change["command_uuid"] == current["command_uuid"]:
        _conflict()
    return "registered"


def validate_receipt(receipt: object, *, change: object) -> None:
    digest = change_hash(change)
    try:
        _fields(receipt, {"change_uuid", "status", "change_hash", "registered_at"})
        if (receipt["change_uuid"] != change["change_uuid"]
                or receipt["status"] not in ("registered", "duplicate")
                or receipt["change_hash"] != digest):
            _invalid()
        _utc(receipt["registered_at"])
    except SyncContractError as error:
        raise SyncContractError("sync.control_authority_invalid", "invalid authority receipt") from error


def fenced_command_topic(site_key: str, device_key: str) -> str:
    return command_topic(site_key, device_key).replace("hydrobox/v1/", "hydrobox/v2/", 1)


def decode_fenced_command(topic: str, wire: bytes) -> Mapping:
    """Validate shape at original creation time, retaining expired valid intents.

    Admission must still check the real clock and current authority. Decoding
    alone grants nothing; it lets an expired delivery receive a durable denial.
    """
    value = decode_payload(wire)
    _command_utc(value.get("occurred_at"))
    created_at = datetime.fromisoformat(value["occurred_at"][:-1] + "+00:00")
    validate_fenced_command(topic, value, now=created_at)
    return value


def validate_fenced_command(topic: str, value: object, *, now: datetime) -> None:
    """Reuse v1 identity/expiry/payload validation without changing v1 readers."""
    try:
        _fields(value, _COMMAND_FIELDS)
        if value["schema"] != COMMAND_SCHEMA:
            _invalid()
        _require_uuid(value["authority_change_uuid"], "authority_change_uuid")
        payload = value["payload"]
        if (not isinstance(payload, Mapping) or not isinstance(payload.get("actuator_key"), str)
                or payload["actuator_key"] not in REVERSIBLE_ACTUATORS
                or payload.get("command_key") != "set_state"):
            _invalid()
        for timestamp in (value["occurred_at"], value["expires_at"], payload.get("requested_at")):
            _command_utc(timestamp)
        legacy = {key: item for key, item in value.items() if key != "authority_change_uuid"}
        legacy["schema"] = "hydrobox.command-request.v1"
        v1_topic = command_topic(value["site_key"], value["device_key"])
        validate_message(v1_topic, legacy, now=now)
        if topic != fenced_command_topic(value["site_key"], value["device_key"]):
            _invalid()
    except (SyncContractError, MqttContractError) as error:
        code = "mqtt.message_expired" if error.code == "mqtt.message_expired" else "sync.control_authority_invalid"
        raise SyncContractError(code, "invalid fenced command") from error


def authorize_fenced_command(topic: str, value: object, *, current: object | None, now: datetime) -> None:
    """Check only the fence; this is NOT human auth, physical safety or dispatch."""
    validate_fenced_command(topic, value, now=now)
    if current is None:
        _conflict()
    validate_change(current)
    if (current["mode"] != "automatic"
            or value["authority_change_uuid"] != current["change_uuid"]
            or value["site_key"] != current["site_key"]
            or value["device_key"] != current["device_key"]
            or value["payload"]["actuator_key"] != current["actuator_key"]):
        _conflict()


def _invalid() -> None:
    raise SyncContractError("sync.control_authority_invalid", "invalid control authority contract")


def _command_utc(value: object) -> None:
    # Preserve v1's canonical microseconds without Carbon's date normalization
    # or Python's permissive ISO syntax changing the meaning across runtimes.
    if (not isinstance(value, str) or re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.(?:[0-9]{3}|[0-9]{6}))?Z", value,
    ) is None):
        _invalid()
    try:
        datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        _invalid()


def _conflict() -> None:
    raise SyncContractError("sync.authority_conflict", "control authority precondition does not match")
