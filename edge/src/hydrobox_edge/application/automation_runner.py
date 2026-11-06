"""One calendar tick over the existing planner/coordinator; no loop or transport."""
import asyncio
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone

from ..domain.automation_planning import CalendarActionCandidate, CalendarClockUnavailable, arbitrate_calendar_actions
from ..domain.automations import occurrence_id, parse_calendar_utc
from ..domain.errors import CommandAuthorityBlocked, CommandHandoffBlocked, ProtocolViolation, StoreError, TransientAdapterError
from ..domain.local_command_registration import REVERSIBLE_ACTUATORS
from ..domain.local_recovery import parse_utc
from ..domain.sync_v1 import _require_key
from .automation_planner import AutomationPlanner


@dataclass(frozen=True)
class AutomationTick:
    dispatched: int
    suppressed: int
    blocked: int
    unsupported: int


class AutomationRunner:
    def __init__(self, *, store, coordinator, clock, site_key: str, device_key: str, command_ttl_ms: int = 5000):
        _require_key(site_key, 'site_key')
        _require_key(device_key, 'device_key')
        if type(command_ttl_ms) is not int or not 100 <= command_ttl_ms <= 60000:
            raise ValueError('calendar command TTL is outside policy')
        self._store, self._coordinator, self._clock = store, coordinator, clock
        self._site, self._device, self._ttl = site_key, device_key, command_ttl_ms
        self._planner = AutomationPlanner(store=store)

    def _now(self):
        now = self._clock.now_utc()
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
            raise CalendarClockUnavailable('calendar clock must be timezone-aware')
        return now.astimezone(timezone.utc)

    def _skip_definitions(self, definitions, due, now, proof):
        suppressed = blocked = 0
        with self._store.transaction():
            for definition in definitions:
                preview = self._planner.preview(definition['rule_uuid'], now=now)
                if (preview is None or preview[0] != definition
                        or preview[2].scheduled_for != parse_calendar_utc(due)):
                    blocked += 1
                    continue
                self._planner.resolve_policy_skip_in_transaction(definition['rule_uuid'],
                    site_key=self._site, device_key=self._device, scheduled_for=due, now=now, proof=proof)
                suppressed += 1
        return suppressed, blocked

    def _historical_priority(self, head, actuator, due):
        if head is None or head['mode'] != 'automatic' or head['reason'] != 'local_period_elapsed':
            return None
        cursor = head
        times = [parse_utc(head['occurred_at'])]
        visited = {head['change_uuid']}
        for _ in range(1000):
            previous = self._store.authority_change(cursor['previous_change_uuid'])
            if (previous is None or previous['change_uuid'] in visited
                    or (previous['site_key'], previous['device_key'], previous['actuator_key']) != (self._site, self._device, actuator)):
                raise StoreError('calendar authority history is incomplete or out of scope')
            visited.add(previous['change_uuid'])
            if previous['mode'] == 'automatic':
                if len(times) < 2:
                    raise StoreError('calendar return has no original local period')
                instant = parse_calendar_utc(due)
                chronological = list(reversed(times))
                if any(earlier > later for earlier, later in zip(chronological, chronological[1:])):
                    if min(times) <= instant <= max(times):
                        raise CalendarClockUnavailable('manual period has uncertain UTC chronology')
                    return None
                if times[-1] <= instant < times[0]:
                    return {'kind': 'authority_changed', 'requested_change_uuid': previous['change_uuid'],
                            'observed_change_uuid': head['change_uuid']}
                return None
            times.append(parse_utc(previous['occurred_at']))
            cursor = previous
        raise StoreError('calendar authority history exceeds verification bound')

    async def tick(self) -> AutomationTick:
        self._coordinator.require_calendar_scope(site_key=self._site, device_key=self._device)
        now = self._now()
        self._coordinator.expire_local_authorities()
        groups = defaultdict(list)
        dispatched = suppressed = blocked = unsupported = 0
        catalog = tuple(self._store.automations())  # Validate the whole snapshot before exposing a candidate.
        for offset in range(0, len(catalog), 32):
            now = self._now()
            with self._store.transaction():
                for definition in catalog[offset:offset+32]:
                    preview = self._planner.preview(definition['rule_uuid'], now=now)
                    if preview is None or preview[0] != definition:
                        continue
                    _, _, step = preview
                    if step.status not in ('due', 'skipped'):
                        continue  # No idle cursor writes or repeated journal entries.
                    due = step.scheduled_for.isoformat(timespec='microseconds').replace('+00:00', 'Z')
                    if step.status == 'skipped':
                        self._planner.resolve_policy_skip_in_transaction(definition['rule_uuid'],
                            site_key=self._site, device_key=self._device, scheduled_for=due, now=now)
                        suppressed += 1
                    elif (definition['action']['actuator_key'] not in REVERSIBLE_ACTUATORS
                            or definition['action']['action_key'] not in ('set_state', 'run_for')):
                        unsupported += 1  # Calibration/physical support is never inferred from a feed.
                    else:
                        groups[(due, definition['action']['actuator_key'])].append(definition)
            if offset + 32 < len(catalog):
                await asyncio.sleep(0)  # Never yield while an owner transaction is open.
        for (due, actuator), definitions in sorted(groups.items()):
            now = self._now()
            head = self._store.authority_head(self._site, self._device, actuator)
            proof = self._historical_priority(head, actuator, due)
            if proof is not None:
                skipped, waiting = self._skip_definitions(definitions, due, now, proof)
                suppressed += skipped
                blocked += waiting
                continue
            decisions = arbitrate_calendar_actions(CalendarActionCandidate.from_definition(d, due) for d in definitions)
            if head is None or head['mode'] != 'local':
                if not any(item.selected for item in decisions):
                    result = self._planner.resolve_duration_conflict(site_key=self._site, device_key=self._device,
                        actuator_key=actuator, scheduled_for=due, now=now)
                    if result is None:
                        blocked += len(definitions)
                    else:
                        suppressed += len(result['occurrences'])
                    continue
                head = self._coordinator.prepare_calendar_authority(actuator, site_key=self._site, device_key=self._device)
            if head['mode'] == 'local':
                skipped, waiting = self._skip_definitions(definitions, due, now,
                    {'kind': 'local_priority', 'change_uuid': head['change_uuid']})
                suppressed += skipped
                blocked += waiting
                continue
            selected = next(item for item in decisions if item.selected)
            definition = next(d for d in definitions if d['rule_uuid'] == selected.candidate.rule_uuid)
            try:
                result = await self._coordinator.submit_calendar(definition, scheduled_for=due,
                    authority_change_uuid=head['change_uuid'], ttl_ms=self._ttl)
            except (CommandAuthorityBlocked, CommandHandoffBlocked, ProtocolViolation, TransientAdapterError):
                if self._store.automation_policy_skip(occurrence_id(definition['rule_uuid'], due)) is not None:
                    suppressed += 1
                else:
                    blocked += 1
                continue
            dispatched += int(result.sent)
            suppressed += len(decisions) - 1
        return AutomationTick(dispatched, suppressed, blocked, unsupported)
