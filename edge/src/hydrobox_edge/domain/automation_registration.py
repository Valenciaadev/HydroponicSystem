"""Versioned calendar intent facts only; never authorization or dispatch."""

from datetime import timedelta
import hashlib
from uuid import NAMESPACE_URL, uuid5

from .automations import occurrence_id, parse_calendar_utc, validate_revision
from .errors import ProtocolViolation
from .local_command_registration import REVERSIBLE_ACTUATORS, _fields, _integer, _utc
from .sync_v1 import SyncContractError, _require_boot_id, _require_key, _require_uuid, canonical_json


SCHEMA = "hydrobox.local-command-registration.v2"
TIMED_SCHEMA = "hydrobox.local-command-registration.v3"
_FIELDS = {"schema", "device_key", "command_uuid", "actuator_key", "command_key",
           "target_state", "admitted_at", "ttl_ms", "physical_session", "actor",
           "authority_change_uuid"}


def command_id(execution_uuid: str) -> str:
    _require_uuid(execution_uuid, "execution_uuid")
    return str(uuid5(NAMESPACE_URL, f"hydrobox:automation-command:v1:{execution_uuid}"))


def validate_registration(value: object, *, expected_device_key: str | None = None) -> None:
    _validate_fact(value, expected_device_key=expected_device_key, timed=False)


def validate_timed_registration(value: object, *, expected_device_key: str | None = None) -> None:
    _validate_fact(value, expected_device_key=expected_device_key, timed=True)


def _validate_fact(value: object, *, expected_device_key: str | None, timed: bool) -> None:
    try:
        _fields(value, (_FIELDS - {"target_state"}) | {"duration_ms"} if timed else _FIELDS)
        if value["schema"] != (TIMED_SCHEMA if timed else SCHEMA):
            _invalid()
        _require_key(value["device_key"], "device_key")
        if expected_device_key is not None and value["device_key"] != expected_device_key:
            raise SyncContractError("sync.identity_mismatch", "local device identity mismatch")
        _require_uuid(value["command_uuid"], "command_uuid")
        _require_uuid(value["authority_change_uuid"], "authority_change_uuid")
        if (not isinstance(value["actuator_key"], str) or value["actuator_key"] not in REVERSIBLE_ACTUATORS
                or value["command_key"] != ("run_for" if timed else "set_state")):
            _invalid()
        if timed:
            _integer(value["duration_ms"], 1000, 86_400_000)
            if value["duration_ms"] % 1000:
                _invalid()
        else:
            _integer(value["target_state"], 0, 1)
        _integer(value["ttl_ms"], 100, 60_000)
        admitted = parse_calendar_utc(value["admitted_at"])
        # Reject expiration overflow here rather than letting adapters normalize it.
        admitted + timedelta(milliseconds=value["ttl_ms"])
        session = value["physical_session"]
        _fields(session, {"boot_id", "edge_session", "uptime_ms"})
        _require_boot_id(session["boot_id"])
        _require_uuid(session["edge_session"], "edge_session")
        _integer(session["uptime_ms"], 0, 0xFFFFFFFF)
        actor = value["actor"]
        _fields(actor, {"kind", "rule_uuid", "rule_version", "execution_uuid", "scheduled_for", "definition_hash"})
        if actor["kind"] != "automation":
            _invalid()
        _integer(actor["rule_version"], 1, 0xFFFFFFFF)
        validate_revision(actor["definition_hash"])
        scheduled = parse_calendar_utc(actor["scheduled_for"])
        expected = occurrence_id(actor["rule_uuid"], actor["scheduled_for"])
        if (actor["execution_uuid"] != expected or value["command_uuid"] != command_id(expected)
                or scheduled > admitted):
            _invalid()
    except (SyncContractError, ProtocolViolation, ValueError, OverflowError) as error:
        if isinstance(error, SyncContractError) and error.code == "sync.identity_mismatch":
            raise
        raise SyncContractError("sync.local_command_invalid", "invalid calendar intent fact") from error


def intent_hash(registration: object) -> str:
    validate_registration(registration)
    return hashlib.sha256(canonical_json(registration).encode("ascii")).hexdigest()


def validate_receipt(receipt: object, *, registration: object) -> None:
    digest = intent_hash(registration)
    _fields(receipt, {"command_uuid", "status", "intent_hash", "registered_at"})
    if (receipt["command_uuid"] != registration["command_uuid"]
            or receipt["status"] not in ("registered", "duplicate") or receipt["intent_hash"] != digest):
        _invalid()
    _utc(receipt["registered_at"])


def timed_intent_hash(registration: object) -> str:
    validate_timed_registration(registration)
    return hashlib.sha256(canonical_json(registration).encode("ascii")).hexdigest()


def validate_timed_receipt(receipt: object, *, registration: object) -> None:
    digest = timed_intent_hash(registration)
    _fields(receipt, {"command_uuid", "status", "intent_hash", "registered_at"})
    if (receipt["command_uuid"] != registration["command_uuid"]
            or receipt["status"] not in ("registered", "duplicate") or receipt["intent_hash"] != digest):
        _invalid()
    _utc(receipt["registered_at"])


def _invalid() -> None:
    raise SyncContractError("sync.local_command_invalid", "invalid calendar intent fact")
