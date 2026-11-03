"""Headless deterministic Smart Rule evaluation over durable Edge evidence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from ..domain.commands import CommandOperation, PhysicalCommand
from ..domain.errors import CommandAuthorityBlocked
from ..domain.smart_rules import SmartRuleDefinition, TelemetryEvidence
from ..ports.clock import Clock
from ..ports.event_store import EventStore
from .command_coordinator import CommandCoordinator


@dataclass(frozen=True)
class SmartRuleTick:
    evaluated: int
    dispatched: int
    suppressed: int


@dataclass(frozen=True)
class _Candidate:
    target_active: bool
    since: datetime


@dataclass(frozen=True)
class _RuleState:
    rule: SmartRuleDefinition
    is_active: bool
    evidence_key: str
    last_activated_at: str | None

    @property
    def target_state(self) -> int:
        return self.rule.active_state if self.is_active else self.rule.inactive_state


class SmartRuleRunner:
    def __init__(
        self,
        *,
        store: EventStore,
        coordinator: CommandCoordinator,
        clock: Clock,
        command_ttl_ms: int = 5_000,
        reported_state_freshness_seconds: int = 300,
    ):
        if type(command_ttl_ms) is not int or command_ttl_ms < 100:
            raise ValueError("Smart Rule command TTL must be at least 100 ms")
        if (
            type(reported_state_freshness_seconds) is not int
            or reported_state_freshness_seconds < 1
        ):
            raise ValueError("reported state freshness must be positive")
        self._store = store
        self._coordinator = coordinator
        self._clock = clock
        self._command_ttl_ms = command_ttl_ms
        self._reported_state_freshness_seconds = reported_state_freshness_seconds
        # Deliberately volatile: incomplete debounce never survives a restart.
        self._candidates: dict[str, _Candidate] = {}
        self._last_evidence_suppressions: dict[str, tuple[str, str | None]] = {}
        self._last_policy_suppressions: dict[str, tuple[str, str | None]] = {}
        self._last_conflicts: dict[str, tuple[str, tuple[str, ...], int]] = {}

    async def tick(self) -> SmartRuleTick:
        now = self._clock.now_utc().astimezone(timezone.utc)
        now_text = _timestamp(now)
        evaluated = 0
        suppressed = 0
        states: list[_RuleState] = []
        for payload in self._store.smart_rules(enabled_only=True):
            rule = SmartRuleDefinition.from_mapping(payload)
            runtime = self._store.smart_rule_runtime(
                rule.rule_uuid, rule.version, updated_at=now_text
            )
            evidence = self._evidence(rule)
            evaluated += 1
            if evidence is None:
                self._candidates.pop(rule.rule_uuid, None)
                suppressed += 1
                self._journal_suppressed(rule, "missing_telemetry")
                continue
            usable, reason = evidence.usable_for(rule, now)
            if not usable:
                self._candidates.pop(rule.rule_uuid, None)
                suppressed += 1
                self._journal_suppressed(rule, reason, evidence.evidence_key)
                continue
            self._last_evidence_suppressions.pop(rule.rule_uuid, None)

            current_active = bool(runtime["is_active"])
            should_contribute = current_active or runtime["last_evidence_key"] is not None
            target_active = rule.target_active(
                float(evidence.value), currently_active=current_active
            )
            last_activated_at = runtime["last_activated_at"]
            if target_active == current_active:
                self._candidates.pop(rule.rule_uuid, None)
            else:
                candidate = self._candidates.get(rule.rule_uuid)
                if candidate is None or candidate.target_active != target_active:
                    candidate = _Candidate(target_active, now)
                    self._candidates[rule.rule_uuid] = candidate
                if (now - candidate.since).total_seconds() >= rule.debounce_seconds:
                    current_active = target_active
                    should_contribute = True
                    self._candidates.pop(rule.rule_uuid, None)
                    self._store.save_smart_rule_runtime(
                        rule.rule_uuid,
                        rule.version,
                        is_active=current_active,
                        evidence_key=evidence.evidence_key,
                        last_activated_at=last_activated_at,
                        updated_at=now_text,
                    )
                    self._store.append_journal(
                        "smart_rule.transition",
                        {
                            "rule_uuid": rule.rule_uuid,
                            "rule_version": rule.version,
                            "is_active": current_active,
                            "evidence_key": evidence.evidence_key,
                        },
                        aggregate_id=rule.rule_uuid,
                    )
            if should_contribute:
                states.append(
                    _RuleState(rule, current_active, evidence.evidence_key, last_activated_at)
                )

        dispatched = 0
        by_actuator: dict[str, list[_RuleState]] = {}
        for state in states:
            by_actuator.setdefault(state.rule.actuator_key, []).append(state)
        for actuator_key, contenders in sorted(by_actuator.items()):
            winner = min(
                contenders,
                key=lambda item: (
                    -item.rule.priority,
                    item.target_state,
                    item.rule.rule_uuid,
                ),
            )
            losers = [item.rule.rule_uuid for item in contenders if item is not winner]
            if losers:
                conflict = (
                    winner.rule.rule_uuid,
                    tuple(sorted(losers)),
                    winner.target_state,
                )
                if self._last_conflicts.get(actuator_key) != conflict:
                    self._store.append_journal(
                        "smart_rule.conflict_resolved",
                        {
                            "actuator_key": actuator_key,
                            "winner_rule_uuid": winner.rule.rule_uuid,
                            "suppressed_rule_uuids": list(conflict[1]),
                            "target_state": winner.target_state,
                        },
                        aggregate_id=actuator_key,
                    )
                    self._last_conflicts[actuator_key] = conflict
            else:
                self._last_conflicts.pop(actuator_key, None)
            try:
                generation = self._coordinator.rule_generation(actuator_key)
            except CommandAuthorityBlocked:
                suppressed += 1
                self._journal_suppressed(winner.rule, "local_authority", policy=True)
                continue
            if self._store.active_external_hold(actuator_key, now=now_text) is not None:
                suppressed += 1
                self._journal_suppressed(
                    winner.rule, "external_authority_hold", policy=True
                )
                continue
            if winner.target_state == 1 and _cooldown_active(winner, now):
                suppressed += 1
                self._journal_suppressed(winner.rule, "cooldown", policy=True)
                continue
            self._last_policy_suppressions.pop(winner.rule.rule_uuid, None)
            reported = self._store.reported_state(actuator_key)
            if reported is not None and _fresh_matching_state(
                reported,
                winner.target_state,
                now,
                self._reported_state_freshness_seconds,
            ):
                continue
            intent = self._store.smart_rule_intent(actuator_key)
            if (intent is not None and int(intent["target_state"]) == winner.target_state
                    and self._coordinator.rule_intent_is_current(intent["command_uuid"], generation)):
                continue

            command_uuid = str(
                uuid5(
                    NAMESPACE_URL,
                    "hydrobox:smart-rule:"
                    f"{winner.rule.rule_uuid}:{winner.rule.version}:"
                    f"{winner.target_state}:{winner.evidence_key}"
                    + (f":{generation}" if generation is not None else ""),
                )
            )
            command = PhysicalCommand(
                command_uuid=command_uuid,
                operation=CommandOperation.SET_STATE,
                actuator_key=actuator_key,
                state=winner.target_state,
            )
            try:
                dispatch = await self._coordinator.submit(
                    command, ttl_ms=self._command_ttl_ms, origin="smart_rule",
                    local_actor={
                        "kind": "smart_rule",
                        "rule_uuid": winner.rule.rule_uuid,
                        "rule_version": winner.rule.version,
                        "evidence_key": winner.evidence_key,
                    },
                )
            except CommandAuthorityBlocked:
                suppressed += 1
                self._journal_suppressed(winner.rule, "local_authority", policy=True)
                continue
            if dispatch.status in {"failed", "expired"}:
                suppressed += 1
                self._journal_suppressed(winner.rule, "terminal_intent", policy=True)
                continue
            if winner.target_state == 1:
                self._store.save_smart_rule_runtime(
                    winner.rule.rule_uuid,
                    winner.rule.version,
                    is_active=winner.is_active,
                    evidence_key=winner.evidence_key,
                    last_activated_at=now_text,
                    updated_at=now_text,
                )
            self._store.record_smart_rule_intent(
                actuator_key,
                winner.target_state,
                command_uuid,
                winner.rule.rule_uuid,
                winner.rule.version,
                winner.evidence_key,
                requested_at=now_text,
            )
            self._store.append_journal(
                "smart_rule.command_requested",
                {
                    "rule_uuid": winner.rule.rule_uuid,
                    "rule_version": winner.rule.version,
                    "actuator_key": actuator_key,
                    "target_state": winner.target_state,
                    "evidence_key": winner.evidence_key,
                    "command_uuid": command_uuid,
                },
                aggregate_id=winner.rule.rule_uuid,
            )
            dispatched += 1
        return SmartRuleTick(evaluated, dispatched, suppressed)

    def _evidence(self, rule: SmartRuleDefinition) -> TelemetryEvidence | None:
        record = self._store.latest_telemetry(rule.sensor_key)
        if record is None:
            return None
        payload = record["payload"]
        return TelemetryEvidence(
            evidence_key=str(record["evidence_key"]),
            sensor_key=str(payload.get("sensor_key", "")),
            status=str(payload.get("status", "")),
            observed_at=_parse_timestamp(str(record["observed_at"])),
            value=payload.get("value"),
        )

    def _journal_suppressed(
        self,
        rule: SmartRuleDefinition,
        reason: str,
        evidence_key: str | None = None,
        *,
        policy: bool = False,
    ) -> None:
        payload: dict[str, Any] = {
            "rule_uuid": rule.rule_uuid,
            "rule_version": rule.version,
            "reason": reason,
        }
        if evidence_key is not None:
            payload["evidence_key"] = evidence_key
        signature = (reason, evidence_key)
        history = (
            self._last_policy_suppressions
            if policy
            else self._last_evidence_suppressions
        )
        if history.get(rule.rule_uuid) == signature:
            return
        history[rule.rule_uuid] = signature
        self._store.append_journal(
            "smart_rule.suppressed", payload, aggregate_id=rule.rule_uuid
        )


def _cooldown_active(state: _RuleState, now: datetime) -> bool:
    if state.rule.cooldown_seconds == 0 or state.last_activated_at is None:
        return False
    return (
        now - _parse_timestamp(state.last_activated_at)
    ).total_seconds() < state.rule.cooldown_seconds


def _fresh_matching_state(
    reported: dict[str, Any] | Any,
    target_state: int,
    now: datetime,
    freshness_seconds: int,
) -> bool:
    try:
        observed_at = _parse_timestamp(str(reported["observed_at"]))
        state = int(reported["state"])
    except (KeyError, TypeError, ValueError):
        return False
    age = (now - observed_at).total_seconds()
    return 0 <= age <= freshness_seconds and state == target_state


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp must be timezone-aware")
    return parsed.astimezone(timezone.utc)


def _timestamp(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")
