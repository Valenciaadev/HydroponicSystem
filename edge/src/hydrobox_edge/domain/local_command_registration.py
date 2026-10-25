"""Pure contract for importing local intent facts, never dispatching commands."""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
import re

from .sync_v1 import (
    SyncContractError, canonical_json, _require_boot_id, _require_key,
    _require_uuid, _timestamp, _uptime,
)


SCHEMA = "hydrobox.local-command-registration.v1"
OUTBOX_TOPIC = "local_command_registration"
LOCAL_ORIGINS = frozenset({"smart_rule", "local_recovery"})
REVERSIBLE_ACTUATORS = frozenset({"water_pump", "led_lamp", "fan"})
_FIELDS = frozenset({
    "schema", "device_key", "command_uuid", "actuator_key", "command_key",
    "target_state", "admitted_at", "ttl_ms", "physical_session", "actor",
})


def registration_key(command_uuid: str) -> str:
    return f"local-command-registration:{command_uuid}"


def validate_registration(value: object, *, expected_device_key: str | None = None) -> None:
    try:
        _fields(value, _FIELDS)
        if value["schema"] != SCHEMA:
            _invalid()
        _require_key(value["device_key"], "device_key")
        if expected_device_key is not None and value["device_key"] != expected_device_key:
            raise SyncContractError("sync.identity_mismatch", "local device identity mismatch")
        _require_uuid(value["command_uuid"], "command_uuid")
        if (not isinstance(value["actuator_key"], str)
                or value["actuator_key"] not in REVERSIBLE_ACTUATORS
                or value["command_key"] != "set_state"):
            _invalid()
        _integer(value["target_state"], 0, 1)
        _integer(value["ttl_ms"], 100, 60_000)
        _utc(value["admitted_at"])
        session = value["physical_session"]
        _fields(session, {"boot_id", "edge_session", "uptime_ms"})
        _require_boot_id(session["boot_id"])
        _require_uuid(session["edge_session"], "edge_session")
        _uptime(session["uptime_ms"])
        actor = value["actor"]
        if not isinstance(actor, Mapping):
            _invalid()
        if actor.get("kind") == "local_recovery":
            _fields(actor, {"kind", "principal_uuid", "generation"})
            _require_uuid(actor["principal_uuid"], "principal_uuid")
            _require_uuid(actor["generation"], "generation")
        elif actor.get("kind") == "smart_rule":
            _fields(actor, {"kind", "rule_uuid", "rule_version", "evidence_key"})
            _require_uuid(actor["rule_uuid"], "rule_uuid")
            _integer(actor["rule_version"], 1, 0xFFFFFFFF)
            evidence = actor["evidence_key"]
            if (not isinstance(evidence, str) or not 1 <= len(evidence) <= 160
                    or re.fullmatch(r"[A-Za-z0-9_.:-]+", evidence) is None):
                _invalid()
        else:
            _invalid()
    except SyncContractError as error:
        if error.code == "sync.identity_mismatch":
            raise
        raise SyncContractError("sync.local_command_invalid", "invalid local command registration") from error


def intent_hash(registration: object) -> str:
    validate_registration(registration)
    return hashlib.sha256(canonical_json(registration).encode("ascii")).hexdigest()


def validate_receipt(receipt: object, *, registration: object) -> None:
    """A receipt releases export of results only; it is not physical acceptance."""
    digest = intent_hash(registration)
    _fields(receipt, {"command_uuid", "status", "intent_hash", "registered_at"})
    if (receipt["command_uuid"] != registration["command_uuid"]
            or receipt["status"] not in ("registered", "duplicate")
            or receipt["intent_hash"] != digest):
        _invalid()
    _utc(receipt["registered_at"])


def _fields(value: object, expected: set[str] | frozenset[str]) -> None:
    if not isinstance(value, Mapping) or set(value) != expected:
        _invalid()


def _integer(value: object, minimum: int, maximum: int) -> None:
    if type(value) is not int or not minimum <= value <= maximum:
        _invalid()


def _utc(value: object) -> None:
    if (not isinstance(value, str)
            or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z", value) is None):
        _invalid()
    try:
        _timestamp(value)
    except SyncContractError as error:
        raise SyncContractError("sync.local_command_invalid", "invalid local UTC timestamp") from error


def _invalid() -> None:
    raise SyncContractError("sync.local_command_invalid", "invalid local command contract")
