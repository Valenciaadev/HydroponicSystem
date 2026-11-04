"""Pure calendar cursor decisions; no storage, authority or physical dispatch."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
import hashlib
import json

from .automations import occurrence_id, parse_calendar_utc, validate_definition
from .errors import EdgeError, ProtocolViolation
from .schedule_calculator import ScheduleCalculator


class CalendarClockUnavailable(EdgeError):
    """UTC precedes the calendar's established planning watermark."""


@dataclass(frozen=True)
class AutomationCursor:
    rule_uuid: str
    rule_version: int
    definition_hash: str
    initialized_at: datetime
    next_due_at: datetime | None
    last_advanced_at: datetime


@dataclass(frozen=True)
class AutomationPlanStep:
    cursor: AutomationCursor
    status: str
    scheduled_for: datetime | None = None
    execution_uuid: str | None = None


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("calendar clock must be timezone-aware")
    return value.astimezone(timezone.utc)


def _digest(definition) -> str:
    payload = json.dumps(definition, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def _next(definition, after: datetime) -> datetime | None:
    schedule = definition["schedule"]
    value = ScheduleCalculator().next_occurrence(
        schedule_type=schedule["schedule_type"], after_utc=after,
        once_at_utc=parse_calendar_utc(schedule["once_at"]) if "once_at" in schedule else None,
        time_of_day=schedule.get("time_of_day"), timezone_name=schedule.get("timezone_name"),
        weekdays=schedule.get("iso_weekdays"),
    )
    return None if value is None else value.replace(tzinfo=timezone.utc)


def initialize_cursor(definition, *, received_at: datetime) -> AutomationCursor:
    """New/version-edited calendars begin at receipt, including its exact instant."""
    definition = validate_definition(definition)
    received = _utc(received_at)
    return AutomationCursor(
        definition["rule_uuid"], definition["version"], _digest(definition), received,
        _next(definition, received - timedelta(microseconds=1)), received,
    )


def plan_step(definition, cursor: AutomationCursor, *, now: datetime) -> AutomationPlanStep:
    """Evaluate an installed cursor without resetting it or catching up all backlog.

    'due' expresses only time eligibility. The owner must atomically validate,
    reserve and persist before any separate physical admission can be considered.
    """
    definition = validate_definition(definition)
    clock = _utc(now)
    if (not isinstance(cursor, AutomationCursor) or cursor.rule_uuid != definition["rule_uuid"]
            or type(cursor.rule_version) is not int or cursor.rule_version != definition["version"]
            or cursor.definition_hash != _digest(definition)):
        raise ProtocolViolation("calendar cursor does not match the definition")
    initial = _utc(cursor.initialized_at)
    advanced = _utc(cursor.last_advanced_at)
    due = None if cursor.next_due_at is None else _utc(cursor.next_due_at)
    if advanced < initial or (due is not None and (due < initial or due < advanced)):
        raise ProtocolViolation("calendar cursor chronology is invalid")
    if due is None:
        schedule = definition["schedule"]
        if (schedule["schedule_type"] != "once"
                or parse_calendar_utc(schedule["once_at"]) > advanced):
            raise ProtocolViolation("calendar cursor is unexpectedly exhausted")
    elif _next(definition, due - timedelta(microseconds=1)) != due:
        raise ProtocolViolation("calendar cursor instant does not match its schedule")
    if clock < advanced:
        raise CalendarClockUnavailable("calendar clock precedes the last cursor advance")
    if due is None:
        return AutomationPlanStep(cursor, "exhausted")
    if due > clock:
        return AutomationPlanStep(cursor, "idle")
    skipped = clock - due > timedelta(seconds=definition["schedule"]["misfire_grace_seconds"])
    next_due = _next(definition, clock if skipped else due)
    return AutomationPlanStep(
        replace(cursor, next_due_at=next_due, last_advanced_at=clock),
        "skipped" if skipped else "due", due,
        occurrence_id(cursor.rule_uuid, due.isoformat(timespec="microseconds").replace("+00:00", "Z")),
    )


@dataclass(frozen=True)
class CalendarStateCandidate:
    rule_uuid: str
    rule_version: int
    definition_hash: str
    scheduled_for: str
    actuator_key: str
    target_state: int

    @property
    def execution_uuid(self) -> str:
        return occurrence_id(self.rule_uuid, self.scheduled_for)

    @classmethod
    def from_definition(cls, definition, scheduled_for: str):
        definition = validate_definition(definition)
        action = definition["action"]
        if action["action_key"] != "set_state":
            raise ProtocolViolation("calendar arbitration requires set_state")
        return cls(definition["rule_uuid"], definition["version"], _digest(definition), scheduled_for,
                   action["actuator_key"], action["target_state"])


@dataclass(frozen=True)
class CalendarStateDecision:
    candidate: CalendarStateCandidate
    winner_execution_uuid: str
    reason: str | None

    @property
    def selected(self) -> bool:
        return self.candidate.execution_uuid == self.winner_execution_uuid


def arbitrate_calendar_states(candidates) -> tuple[CalendarStateDecision, ...]:
    """DEC-098 only. No admission, state, I/O or changing an old occurrence."""
    from .automations import validate_revision
    from .local_command_registration import REVERSIBLE_ACTUATORS
    unique = {}
    for candidate in candidates:
        if not isinstance(candidate, CalendarStateCandidate):
            raise ProtocolViolation("invalid calendar state candidate")
        identifier = candidate.execution_uuid
        parse_calendar_utc(candidate.scheduled_for)
        validate_revision(candidate.definition_hash)
        if (type(candidate.rule_version) is not int or not 1 <= candidate.rule_version <= 4294967295
                or not isinstance(candidate.actuator_key, str) or candidate.actuator_key not in REVERSIBLE_ACTUATORS or type(candidate.target_state) is not int
                or candidate.target_state not in (0, 1)):
            raise ProtocolViolation("invalid calendar state candidate")
        if identifier in unique and unique[identifier] != candidate:
            raise ProtocolViolation("calendar occurrence has conflicting snapshots")
        unique[identifier] = candidate
    ordered = sorted(unique.values(), key=lambda c: (c.scheduled_for, c.actuator_key, c.rule_uuid))
    winners = {}
    for candidate in ordered:
        key = (candidate.actuator_key, candidate.scheduled_for)
        current = winners.get(key)
        if current is None or (candidate.target_state, candidate.rule_uuid) < (current.target_state, current.rule_uuid):
            winners[key] = candidate
    result = []
    for candidate in ordered:
        winner = winners[(candidate.actuator_key, candidate.scheduled_for)]
        reason = None if candidate == winner else ("simultaneous_off" if candidate.target_state != winner.target_state else "redundant_state")
        result.append(CalendarStateDecision(candidate, winner.execution_uuid, reason))
    return tuple(result)
