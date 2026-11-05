"""Pure logical omission fact; no Sync dispatch, authority or physical result."""
import hashlib
from uuid import UUID

from .automation_registration import command_id
from .automations import occurrence_id, parse_calendar_utc, validate_revision
from .local_command_registration import REVERSIBLE_ACTUATORS, _fields, _integer
from .sync_v1 import SyncContractError, _require_uuid, canonical_json
from .errors import ProtocolViolation

EVENT_TYPE = "automation.occurrence_omitted"
OUTBOX_TOPIC = "automation_omission"
FIELDS = {"execution_uuid", "rule_uuid", "rule_version", "definition_hash", "scheduled_for",
          "actuator_key", "target_state", "snapshot_revision", "winner_execution_uuid",
          "winner_command_uuid", "authority_change_uuid", "reason", "decided_at"}


def omission_key(execution_uuid: str) -> str:
    _require_uuid(execution_uuid, "execution_uuid")
    if UUID(execution_uuid).version != 5:
        _invalid()
    return "automation-omission:" + execution_uuid


def validate_omission(value: object) -> None:
    try:
        _fields(value, FIELDS)
        for field in ("execution_uuid", "rule_uuid", "winner_execution_uuid", "winner_command_uuid", "authority_change_uuid"):
            _require_uuid(value[field], field)
        _integer(value["rule_version"], 1, 4294967295)
        _integer(value["target_state"], 0, 1)
        validate_revision(value["definition_hash"])
        validate_revision(value["snapshot_revision"])
        due = parse_calendar_utc(value["scheduled_for"])
        decided = parse_calendar_utc(value["decided_at"])
        if (not isinstance(value["actuator_key"], str) or value["actuator_key"] not in REVERSIBLE_ACTUATORS
                or value["reason"] not in ("simultaneous_off", "redundant_state") or decided < due
                or value["execution_uuid"] != occurrence_id(value["rule_uuid"], value["scheduled_for"])
                or UUID(value["winner_execution_uuid"]).version != 5
                or value["winner_command_uuid"] != command_id(value["winner_execution_uuid"])
                or value["execution_uuid"] in (value["winner_execution_uuid"], value["winner_command_uuid"])
                or (value["reason"] == "simultaneous_off" and value["target_state"] != 1)):
            _invalid()
    except (ProtocolViolation, ValueError, TypeError) as error:
        raise SyncContractError("sync.automation_omission_invalid", "invalid logical calendar omission") from error


def omission_hash(value: object) -> str:
    validate_omission(value)
    return hashlib.sha256(canonical_json(value).encode("ascii")).hexdigest()


def _invalid():
    raise SyncContractError("sync.automation_omission_invalid", "invalid logical calendar omission")
