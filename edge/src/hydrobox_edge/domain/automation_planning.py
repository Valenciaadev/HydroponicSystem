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
