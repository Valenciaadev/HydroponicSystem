"""Transactional calendar progress and reservation, without physical admission."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping

from ..domain.automation_planning import (
    AutomationCursor, CalendarClockUnavailable, initialize_cursor, plan_step,
)
from ..domain.errors import StoreError
from ..ports.event_store import EventStore


@dataclass(frozen=True)
class AutomationPlanningResult:
    status: str
    cursor: AutomationCursor | None
    occurrence: Mapping[str, Any] | None = None


class AutomationPlanner:
    def __init__(self, *, store: EventStore):
        self._store = store

    def plan_one(self, rule_uuid: str, *, now: datetime) -> AutomationPlanningResult:
        with self._store.transaction():
            return self.plan_in_transaction(rule_uuid, now=now)

    def preview(self, rule_uuid: str, *, now: datetime):
        """Read-only candidate; the owner must revalidate inside its transaction."""
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("calendar clock must be timezone-aware")
        clock = now.astimezone(timezone.utc)
        state = self._store.automation_plan_state(rule_uuid)
        if state is None:
            return None
        definition, previous = state["definition"], state["cursor"]
        if previous is not None:
            if clock < previous.last_advanced_at:
                raise CalendarClockUnavailable("calendar clock precedes the last cursor advance")
            if previous.rule_version > definition["version"]:
                raise StoreError("Automation cursor version is ahead of its definition")
        base = previous if previous is not None and previous.rule_version == definition["version"] else initialize_cursor(
            definition, received_at=state["received_at"],
        )
        step = plan_step(definition, base, now=clock)
        return definition, previous, step

    def plan_in_transaction(self, rule_uuid: str, *, now: datetime) -> AutomationPlanningResult:
        """The existing writer extends this transaction for physical admission."""
        preview = self.preview(rule_uuid, now=now)
        if preview is None:
            return AutomationPlanningResult("inactive", None)
        definition, previous, step = preview
        clock = now.astimezone(timezone.utc)
        occurrence = None
        duplicate = False
        if step.scheduled_for is not None:
            occurrence = self._store.record_automation_occurrence(
                rule_uuid, definition["version"],
                scheduled_for=step.scheduled_for.isoformat(timespec="microseconds").replace("+00:00", "Z"),
                recorded_at=clock.isoformat(timespec="microseconds").replace("+00:00", "Z"),
            )
            duplicate = occurrence is None
        self._store.save_automation_cursor(step.cursor, expected=previous)
        return AutomationPlanningResult("duplicate" if duplicate else step.status, step.cursor, occurrence)
