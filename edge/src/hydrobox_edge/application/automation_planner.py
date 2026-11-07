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

    def resolve_policy_skip(self, rule_uuid: str, *, site_key: str, device_key: str,
                            scheduled_for: str, now: datetime, proof: Mapping[str, Any] | None = None):
        with self._store.transaction():
            return self.resolve_policy_skip_in_transaction(rule_uuid, site_key=site_key, device_key=device_key,
                scheduled_for=scheduled_for, now=now, proof=proof)

    def resolve_policy_skip_in_transaction(self, rule_uuid: str, *, site_key: str, device_key: str,
                            scheduled_for: str, now: datetime, proof: Mapping[str, Any] | None = None):
        from ..domain.automations import occurrence_id, parse_calendar_utc
        due = parse_calendar_utc(scheduled_for)
        identifier = occurrence_id(rule_uuid, scheduled_for)
        existing = self._store.automation_policy_skip(identifier)
        if existing is not None:
            if (existing['site_key'], existing['device_key']) != (site_key, device_key):
                raise StoreError('policy skip original scope mismatch')
            return self._enqueue_policy_skip(existing)
        original = self._store.automation_occurrence(identifier)
        if original is not None and original['status_key'] == 'skipped':
            return self._enqueue_policy_skip(self._store.record_automation_policy_skip(identifier, site_key=site_key, device_key=device_key,
                decided_at=original['recorded_at'], proof={'kind': 'misfire',
                    'grace_seconds': original['definition']['schedule']['misfire_grace_seconds']}))
        preview = self.preview(rule_uuid, now=now)
        if preview is None or preview[2].scheduled_for != due or preview[2].status not in ('due', 'skipped'):
            raise StoreError('policy skip is not the next original occurrence')
        definition, _, step = preview
        if step.status == 'skipped':
            proof = {'kind': 'misfire', 'grace_seconds': definition['schedule']['misfire_grace_seconds']}
        if (proof is None or not isinstance(proof, Mapping)
                or proof.get('kind') == 'misfire' and step.status != 'skipped'):
            raise StoreError('due calendar requires an explicit non-time policy proof')
        plan = self.plan_in_transaction(rule_uuid, now=now)
        if plan.occurrence is None or plan.occurrence['execution_uuid'] != identifier:
            raise StoreError('policy skip original reservation changed')
        return self._enqueue_policy_skip(self._store.record_automation_policy_skip(identifier, site_key=site_key, device_key=device_key,
            decided_at=now.astimezone(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z'), proof=proof))

    def _enqueue_policy_skip(self, body):
        from .automation_omissions import enqueue_original_policy_omission
        enqueue_original_policy_omission(self._store, body['execution_uuid'],
            site_key=body['site_key'], device_key=body['device_key'])
        return body

    def resolve_duration_conflict(self, *, site_key: str, device_key: str,
                                  actuator_key: str, scheduled_for: str, now: datetime):
        """Resolve only a no-winner group, atomically; never send a command."""
        from ..domain.automation_planning import CalendarActionCandidate, arbitrate_calendar_actions
        from ..domain.automations import parse_calendar_utc
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
            raise ValueError('calendar clock must be timezone-aware')
        due = parse_calendar_utc(scheduled_for)
        scope = dict(site_key=site_key, device_key=device_key, actuator_key=actuator_key, scheduled_for=scheduled_for)
        with self._store.transaction():
            existing = self._store.automation_duration_conflict(**scope)
            if existing is not None:
                return existing
            candidates = []
            for definition in self._store.automations():
                if definition['action']['actuator_key'] != actuator_key:
                    continue
                preview = self.preview(definition['rule_uuid'], now=now)
                if preview is not None and preview[2].status == 'due' and preview[2].scheduled_for == due:
                    candidates.append(CalendarActionCandidate.from_definition(preview[0], scheduled_for))
            decisions = arbitrate_calendar_actions(candidates)
            if not decisions or any(item.reason not in ('duration_conflict', 'activation_conflict') for item in decisions):
                return None
            identifiers = []
            for decision in decisions:
                plan = self.plan_in_transaction(decision.candidate.rule_uuid, now=now)
                if (plan.status != 'due' or plan.occurrence is None
                        or plan.occurrence['execution_uuid'] != decision.candidate.execution_uuid):
                    raise StoreError('calendar duration conflict candidate changed before resolution')
                identifiers.append(decision.candidate.execution_uuid)
            result = self._store.record_automation_duration_conflict(identifiers, **scope,
                decided_at=now.astimezone(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z'))
            from .automation_conflicts import enqueue_original_conflict
            for identifier in identifiers:
                enqueue_original_conflict(self._store, identifier, site_key=site_key, device_key=device_key)
            return result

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
