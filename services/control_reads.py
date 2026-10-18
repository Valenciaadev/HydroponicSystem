"""Fresh, read-only reconciliation for control; no gateway, Qt or default I/O."""
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from services.control_executor import SAFE_OFF_KEYS
from services.operational_status import OperationalStatusService, StatusPresentation


@dataclass(frozen=True)
class ActuatorRead:
    actuator_key: str
    desired_state: int
    reported_state: int | None
    availability_key: str
    reported_at: datetime | None
    last_seen_at: datetime | None
    command_uuid: str | None
    command: StatusPresentation


@dataclass(frozen=True)
class ControlReadResult:
    actuators: tuple = ()
    code: str = ""


def _time(value):
    if value is None:
        return None
    if type(value) is not datetime:
        raise ValueError("Invalid evidence time")
    value = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    return datetime.fromisoformat(value.isoformat())


def read_control_state(repository_factory):
    """Run in a READ worker. Never return a SQL row or exception to Qt.

    The two existing repository queries are not a transactional/physical snapshot.
    A newer system/external command may already supersede the original WRITE.
    """
    try:
        repository = repository_factory()  # fresh repository, not owner resources
        rows = repository.list_actuators(active_only=False)
        commands = repository.list_latest_commands_by_actuator()
        if type(rows) not in (list, tuple) or type(commands) is not dict:
            raise ValueError("Incomplete reconciliation")
        found = {}
        status = OperationalStatusService()
        for row in rows:
            key = row["actuator_key"]
            if type(key) is not str or key not in SAFE_OFF_KEYS:
                continue
            desired, reported = row["desired_state"], row["reported_state"]
            availability = row["availability_key"]
            if (key in found or type(desired) is not int or desired not in (0, 1)
                    or (reported is not None and (type(reported) is not int or reported not in (0, 1)))
                    or type(availability) is not str or availability not in {"unknown", "online", "offline"}):
                raise ValueError("Invalid reconciliation state")
            command = commands.get(key)
            command_uuid = None
            public_command = None
            if command is not None:
                command_uuid = command["command_uuid"]
                if type(command_uuid) is not str or str(UUID(command_uuid)) != command_uuid:
                    raise ValueError("Invalid command correlation")
                # No error_message, actor, row identity or free text crosses Qt.
                public_command = {name: _time(command.get(name)) for name in (
                    "requested_at", "sent_at", "accepted_at", "acknowledged_at",
                    "completed_at", "failed_at", "expires_at")}
                state = command.get("status_key")
                public_command["status_key"] = state if type(state) is str and state in {
                    "pending", "sent", "accepted", "acknowledged", "completed", "failed", "expired",
                } else "unknown"
            found[key] = ActuatorRead(key, desired, reported, availability,
                                      _time(row.get("reported_at")), _time(row.get("last_seen_at")),
                                      command_uuid, status.command(public_command))
        if set(found) != set(SAFE_OFF_KEYS):
            raise ValueError("Incomplete actuator reconciliation")
        return ControlReadResult(tuple(found[key] for key in SAFE_OFF_KEYS))
    except Exception:
        return ControlReadResult(code="READ_UNCONFIRMED")
