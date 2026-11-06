"""Durable command handoff from domain requests to the physical session."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
from typing import Any
from uuid import uuid4

from ..domain.commands import CommandOperation, PhysicalCommand
from ..domain.control_authority import (
    COMMAND_SCHEMA, LOCAL_HOLD_MS, SCHEMA as AUTHORITY_SCHEMA,
    authorize_fenced_command, decode_fenced_command, change_hash,
)
from ..domain.errors import AuthorityClockUnavailable, CommandAuthorityBlocked, CommandHandoffBlocked, ProtocolViolation, StoreError
from ..domain.local_command_registration import REVERSIBLE_ACTUATORS, SCHEMA, intent_hash
from ..domain.sync_v1 import SyncContractError, _require_key, canonical_json
from ..ports.event_store import EventStore
from ..ports.serial_transport import FrameSender
from .physical_session import PhysicalSession
from .command_rejections import enqueue_original_rejection
from .automation_omissions import enqueue_original_omission, enqueue_original_timed_omission
from .local_recovery import LocalRecoveryAccess


@dataclass(frozen=True)
class CommandDispatch:
    command_uuid: str
    status: str
    sent: bool


class CommandCoordinator:
    def __init__(
        self,
        *,
        serial: FrameSender,
        store: EventStore,
        session: PhysicalSession,
        device_key: str | None = None,
        site_key: str | None = None,
        maximum_ttl_ms: int = 60_000,
        retry_after_ms: int = 750,
        query_after_ms: int = 2_000,
        external_hold_seconds: int = 300,
        local_recovery: LocalRecoveryAccess | None = None,
    ):
        if any(
            type(value) is not int or value < 1
            for value in (maximum_ttl_ms, retry_after_ms, query_after_ms)
        ):
            raise ValueError("command timing policies must be positive integers")
        if maximum_ttl_ms < 100:
            raise ValueError("maximum command TTL must allow the protocol minimum")
        if type(external_hold_seconds) is not int or not 1 <= external_hold_seconds <= 3_600:
            raise ValueError("external command hold must be between 1 and 3600 seconds")
        self._serial = serial
        self._store = store
        self._session = session
        self._device_key = device_key
        self._site_key = site_key
        self._maximum_ttl_ms = maximum_ttl_ms
        self._retry_after_ms = retry_after_ms
        self._query_after_ms = query_after_ms
        self._external_hold_seconds = external_hold_seconds
        self._local_recovery = local_recovery
        self._fallback_timer_epoch = "process:" + str(uuid4())
        self._timer_clock_errors: dict[str, str] = {}

    async def submit(
        self,
        command: PhysicalCommand,
        *,
        ttl_ms: int,
        origin: str = "external",
        local_actor: Mapping[str, Any] | None = None,
    ) -> CommandDispatch:
        command.validate()
        if type(ttl_ms) is not int or not 100 <= ttl_ms <= self._maximum_ttl_ms:
            raise ValueError("command TTL is outside configured policy")
        if origin not in {"external", "smart_rule"}:
            raise ValueError("unsupported command origin")
        # Only the existing rule runner supplies local authority here. Recovery
        # WRITE still needs its separate authentication/arbitration gate.
        if local_actor is not None and (
            origin != "smart_rule" or not isinstance(local_actor, Mapping)
            or local_actor.get("kind") != "smart_rule"
        ):
            raise CommandHandoffBlocked("unsupported local command actor")

        request = _request_payload(command)
        existing = self._store.command_record(command.command_uuid)
        inbox = self._store.mqtt_message_record(command.command_uuid)
        if ((inbox is not None and inbox["schema"] == COMMAND_SCHEMA)
                or (existing is not None and "fenced_source" in existing["payload"])):
            raise CommandHandoffBlocked("fenced command cannot enter payload-only dispatch")
        if existing is None:
            # Missing capabilities during handshake mean not ready, not an
            # invalid actuator. Existing ingress already defers this condition.
            self._session.require_active()
            self._session.validate_command(command)
            wire_fields = self._session.command_envelope(ttl_ms)
            wire_fields.update(_wire_request(command))
            payload: dict[str, Any] = {"request": request, "ttl_ms": ttl_ms, "wire_fields": wire_fields}
            if self._authority_scoped(command):
                head = self._authority_head(command)
                payload["authority_snapshot"] = {
                    "site_key": self._site_key, "device_key": self._device_key,
                    "change_uuid": None if head is None else head["change_uuid"],
                }
                if not self._legacy_authorized(command, origin, payload):
                    raise CommandAuthorityBlocked("payload-only command is excluded by actuator authority")
                if not callable(getattr(self._serial, "send_guarded", None)):
                    raise CommandHandoffBlocked("scoped command requires guarded physical writer")
            if origin == "smart_rule":
                _require_key(self._site_key, "site_key")
                registration = {
                    "schema": SCHEMA,
                    "device_key": self._device_key,
                    "command_uuid": command.command_uuid,
                    "actuator_key": command.actuator_key,
                    "command_key": command.operation.value,
                    "target_state": command.state,
                    "admitted_at": _timestamp(self._session.clock.now_utc().astimezone(timezone.utc)),
                    "ttl_ms": ttl_ms,
                    "physical_session": {
                        "boot_id": wire_fields["boot_id"],
                        "edge_session": wire_fields["edge_session"],
                        "uptime_ms": self._session.current_uptime_ms(),
                    },
                    "actor": dict(local_actor) if local_actor is not None else None,
                }
                # Existing inbox hashes/stores the entire payload atomically.
                # No second table, actor backfill or mutable last-intent lookup.
                payload["local_registration"] = registration
                payload["local_intent_hash"] = intent_hash(registration)
                # Site is the authenticated HTTP path, not part of the shared
                # body/hash. Preserve it too, rather than retargeting history.
                payload["local_site_key"] = self._site_key
            with self._store.transaction():
                record = self._store.register_command(
                    command.command_uuid,
                    payload,
                    origin=origin,
                    actuator_key=command.actuator_key,
                )
                if origin == "external" and not self._authority_scoped(command):
                    now = self._session.clock.now_utc().astimezone(timezone.utc)
                    self._store.record_external_hold(
                        command.actuator_key or "*",
                        command.command_uuid,
                        hold_until=_timestamp(
                            now + timedelta(seconds=self._external_hold_seconds)
                        ),
                        updated_at=_timestamp(now),
                    )
        else:
            record = existing
            payload = record["payload"]
            if (
                payload.get("request") != request
                or payload.get("ttl_ms") != ttl_ms
                or record.get("origin") != origin
            ):
                raise CommandHandoffBlocked("command idempotency conflict")
            wire_fields = dict(payload["wire_fields"])
            registration = payload.get("local_registration")
            if registration is not None:
                if (
                    local_actor is None
                    or registration.get("device_key") != self._device_key
                    or payload.get("local_site_key") != self._site_key
                    or payload.get("local_intent_hash") != intent_hash(registration)
                    or payload["local_intent_hash"] != intent_hash({
                        **registration, "actor": dict(local_actor),
                    })
                ):
                    raise CommandHandoffBlocked("local command provenance conflict")
            elif local_actor is not None:
                # Old records remain explicitly unprovenanced. Never attribute
                # them using today's rule, user, credential or device settings.
                raise CommandHandoffBlocked("cannot backfill local command provenance")

        status = str(record["status"])
        if status in {"completed", "failed", "expired"}:
            return CommandDispatch(command.command_uuid, status, False)
        self._session.require_active()
        if (
            wire_fields.get("edge_session") != self._session.edge_session
            or wire_fields.get("boot_id") != self._session.boot_id
        ):
            raise CommandHandoffBlocked(
                "automatic command replay across physical sessions is forbidden"
            )

        current_uptime = self._session.current_uptime_ms()
        deadline = int(wire_fields["expires_uptime_ms"])
        if current_uptime is None:
            self._session.require_active()
            raise StoreError("Arduino uptime is unavailable")
        attempt_state = self._store.command_attempt_state(command.command_uuid)
        attempts = int(attempt_state["dispatch_count"])
        if status == "accepted":
            result = record.get("result")
            try:
                accepted_uptime = int(result["uptime_ms"])
            except (KeyError, TypeError, ValueError) as error:
                raise StoreError("accepted command lacks valid durable uptime evidence") from error
            wait_ms = self._query_after_ms
            if command.operation is CommandOperation.RUN_FOR:
                wait_ms += command.duration_ms or 0
            if not _elapsed(current_uptime, accepted_uptime, wait_ms):
                return CommandDispatch(command.command_uuid, status, False)
        if status == "accepted" or (attempts and (_deadline_reached(current_uptime, deadline) or attempts >= 3)):
            # Expiry limits acceptance, not execution. An uncertain write may
            # have reached Arduino: query evidence, never invent a terminal.
            return await self._query(command.command_uuid, status, wire_fields, current_uptime, attempt_state)
        if _deadline_reached(current_uptime, deadline):
            result = {"code": "COMMAND_EXPIRED_LOCAL", "uptime_ms": current_uptime}
            with self._store.transaction():
                self._store.transition_command(command.command_uuid, "expired", result)
                self._store.append_journal("command.expired", result, aggregate_id=command.command_uuid)
                self._store.enqueue_outbox(
                    "command_result",
                    {"command_uuid": command.command_uuid, "status": "expired", **result},
                    f"command:{command.command_uuid}:expired",
                )
            return CommandDispatch(command.command_uuid, "expired", False)
        if not self._legacy_authorized(command, origin, payload):
            if attempts:
                return await self._query(command.command_uuid, status, wire_fields, current_uptime, attempt_state)
            raise CommandAuthorityBlocked("payload-only command is excluded by actuator authority")
        last_dispatch = attempt_state["last_dispatch_uptime_ms"]
        if attempts and last_dispatch is not None and not _elapsed(
            current_uptime, int(last_dispatch), self._retry_after_ms
        ):
            return CommandDispatch(command.command_uuid, status, False)
        # DEC-076 applies in the coordinator's dispatch path too: recovery must
        # not resend an older rule intent over a newer external intervention.
        # Keep its evidence unresolved; expiry/QUERY above still progress, and
        # neither the original intent nor its dispatch budget is rewritten.
        if origin == "smart_rule" and self._store.active_external_hold(
            command.actuator_key or "*",
            now=_timestamp(self._session.clock.now_utc().astimezone(timezone.utc)),
        ) is not None:
            return CommandDispatch(command.command_uuid, status, False)
        wire = self._session.codec.encode("COMMAND", self._session.next_seq(), wire_fields)
        if self._authority_scoped(command):
            guarded_send = getattr(self._serial, "send_guarded", None)
            if not callable(guarded_send):
                raise CommandHandoffBlocked("scoped command requires guarded physical writer")

            def admit() -> bool:
                with self._store.transaction():
                    latest = self._store.command_record(command.command_uuid)
                    if latest is None or latest["payload"] != payload:
                        raise StoreError("queued command lost its original durable payload")
                    state = self._store.command_attempt_state(command.command_uuid)
                    uptime = self._session.current_uptime_ms()
                    if latest["status"] != "received" or state["dispatch_count"] >= 3:
                        return False
                    if not self._legacy_authorized(command, origin, payload):
                        raise CommandAuthorityBlocked("actuator authority changed before physical write")
                    self._require_resolved_contradictions(command, local_only=True)
                    if origin == "smart_rule" and self._store.active_external_hold(
                        command.actuator_key,
                        now=_timestamp(self._session.clock.now_utc().astimezone(timezone.utc)),
                    ) is not None:
                        raise CommandAuthorityBlocked("external intervention precedes queued rule")
                    last = state["last_dispatch_uptime_ms"]
                    if last is not None and not _elapsed(uptime, int(last), self._retry_after_ms):
                        return False
                    if not state["dispatch_count"] and origin == "external":
                        now = self._session.clock.now_utc().astimezone(timezone.utc)
                        self._store.record_external_hold(command.actuator_key, command.command_uuid,
                            hold_until=_timestamp(now + timedelta(seconds=self._external_hold_seconds)),
                            updated_at=_timestamp(now))
                    self._store.append_journal("command.dispatch_attempt",
                        {"attempt": state["dispatch_count"] + 1, "uptime_ms": uptime},
                        aggregate_id=command.command_uuid)
                return True

            try:
                sent = await guarded_send(wire, before_write=admit)
            except CommandAuthorityBlocked:
                state = self._store.command_attempt_state(command.command_uuid)
                if state["dispatch_count"]:
                    return await self._query(command.command_uuid, status, wire_fields,
                                             self._session.current_uptime_ms(), state)
                raise
            if type(sent) is not bool:
                raise StoreError("guarded physical writer returned invalid evidence")
            if sent:
                self._store.append_journal("command.dispatched", {"status": status},
                                           aggregate_id=command.command_uuid)
            return CommandDispatch(command.command_uuid, status, sent)
        # Commit intent before the irreversible I/O boundary, including failed
        # or cancelled sends. Recovery must assume bytes could have escaped.
        self._store.append_journal(
            "command.dispatch_attempt",
            {"attempt": attempts + 1, "uptime_ms": current_uptime},
            aggregate_id=command.command_uuid,
        )
        await self._serial.send(wire)
        self._store.append_journal(
            "command.dispatched",
            {"status": status},
            aggregate_id=command.command_uuid,
        )
        return CommandDispatch(command.command_uuid, status, True)

    def _authority_scoped(self, command: PhysicalCommand) -> bool:
        # ALL_OFF remains the internal safety path; human ingress cannot map it.
        return (self._site_key is not None and self._device_key is not None
                and command.actuator_key in REVERSIBLE_ACTUATORS)

    def _authority_head(self, command: PhysicalCommand):
        return self._store.authority_head(self._site_key, self._device_key, command.actuator_key)

    def _legacy_authorized(self, command: PhysicalCommand, origin: str, payload: Mapping) -> bool:
        snapshot = payload.get("authority_snapshot")
        if snapshot is not None and (
            not isinstance(snapshot, Mapping)
            or set(snapshot) != {"site_key", "device_key", "change_uuid"}
            or snapshot["site_key"] != self._site_key or snapshot["device_key"] != self._device_key
        ):
            raise CommandHandoffBlocked("command authority scope cannot be rebound")
        if not self._authority_scoped(command):
            if snapshot is not None:
                raise CommandHandoffBlocked("scoped command cannot enter an unscoped coordinator")
            return True
        head = self._authority_head(command)
        if origin == "external":
            # Once authority is initialized, remote clients must retain v2's
            # original fence. A different UUID or later automatic head cannot
            # turn a v1 payload into an authorized remote command.
            return head is None and (snapshot is None or snapshot["change_uuid"] is None)
        generation = None if head is None else head["change_uuid"]
        return ((head is None or head["mode"] == "automatic")
                and (None if snapshot is None else snapshot["change_uuid"]) == generation)

    async def submit_calendar(
        self, definition: Mapping[str, Any], *, scheduled_for: str,
        authority_change_uuid: str, ttl_ms: int = 5_000,
    ) -> CommandDispatch:
        """Prepared reversible calendar ingress; no automatic runner or IPC entry."""
        from ..domain import automation_registration as calendar
        from ..domain import timed_automation_registration as timed_calendar
        from ..domain.automations import occurrence_id, parse_calendar_utc, validate_definition
        from .automation_planner import AutomationPlanner
        definition = json.loads(canonical_json(validate_definition(definition)))
        action = definition["action"]
        if action["action_key"] not in {"set_state", "run_for"} or action["actuator_key"] not in REVERSIBLE_ACTUATORS:
            raise CommandHandoffBlocked("calendar ingress only admits reversible state or timed actions")
        if type(ttl_ms) is not int or not 100 <= ttl_ms <= self._maximum_ttl_ms:
            raise ValueError("command TTL is outside configured policy")
        _require_key(self._site_key, "site_key")
        _require_key(self._device_key, "device_key")
        parse_calendar_utc(scheduled_for)
        execution_uuid = occurrence_id(definition["rule_uuid"], scheduled_for)
        identifier = calendar.command_id(execution_uuid)
        digest = hashlib.sha256(canonical_json(definition).encode("ascii")).hexdigest()
        timed = action['action_key'] == 'run_for'
        contract = timed_calendar if timed else calendar
        command = PhysicalCommand(identifier, CommandOperation.RUN_FOR if timed else CommandOperation.SET_STATE,
            actuator_key=action['actuator_key'], duration_ms=action['duration_seconds'] * 1000 if timed else None,
            state=None if timed else action['target_state'])
        command.validate()

        def duplicate(record):
            self._validate_calendar_record(record)
            original = record["payload"]["local_registration"]
            if (original["actor"]["definition_hash"] != digest
                    or original["authority_change_uuid"] != authority_change_uuid
                    or record["payload"]["automation_admission"]["requested_ttl_ms"] != ttl_ms):
                raise CommandHandoffBlocked("calendar original admission conflict")

        record = self._store.command_record(identifier)
        if record is not None:
            duplicate(record)
            return await self._query_calendar(record)
        if self._store.automation_policy_skip(execution_uuid) is not None:
            raise CommandAuthorityBlocked('calendar occurrence was already skipped by its original policy')
        if self._store.mqtt_message_record(identifier) is not None:
            raise CommandHandoffBlocked("remote UUID cannot become a calendar admission")
        head = self._authority_head(command)
        if head is None or head["mode"] != "automatic" or head["change_uuid"] != authority_change_uuid:
            raise CommandAuthorityBlocked("calendar requires its original automatic authority")
        self._session.require_active()
        self._session.validate_command(command)
        guarded_send = getattr(self._serial, "send_guarded", None)
        if not callable(guarded_send):
            raise CommandHandoffBlocked("calendar requires guarded physical writer")
        wire_fields = self._session.command_envelope(ttl_ms)
        wire_fields.update(_wire_request(command))

        def admit() -> bool:
            with self._store.transaction():
                current = self._store.command_record(identifier)
                if current is not None:
                    duplicate(current)
                    return False
                if self._store.automation_policy_skip(execution_uuid) is not None:
                    return False
                if self._store.mqtt_message_record(identifier) is not None:
                    raise CommandHandoffBlocked("remote UUID cannot become a calendar admission")
                state = self._store.automation_plan_state(definition["rule_uuid"])
                head = self._authority_head(command)
                if state is None or state["definition"] != definition:
                    raise CommandAuthorityBlocked("calendar definition changed while waiting")
                group = list(self._store.journal_events(
                    aggregate_id=f"automation-state:{self._site_key}:{self._device_key}:{command.actuator_key}:{scheduled_for}",
                    event_type="automations.state_admitted", limit=2))
                if group:
                    self._validate_calendar_group(group, command.actuator_key, scheduled_for)
                    raise CommandAuthorityBlocked("calendar state group already admitted")
                if self._store.automation_duration_conflict(site_key=self._site_key, device_key=self._device_key,
                        actuator_key=command.actuator_key, scheduled_for=scheduled_for) is not None:
                    raise CommandAuthorityBlocked('calendar group already resolved as duration conflict')
                now = self._session.clock.now_utc().astimezone(timezone.utc)
                planner = AutomationPlanner(store=self._store)
                def skip(proof=None):
                    planner.resolve_policy_skip_in_transaction(definition['rule_uuid'], site_key=self._site_key,
                        device_key=self._device_key, scheduled_for=scheduled_for, now=now, proof=proof)
                    return False
                if head is None:
                    raise CommandAuthorityBlocked('calendar original automatic authority is absent')
                if head['mode'] != 'automatic' or head['change_uuid'] != authority_change_uuid:
                    proof = ({'kind': 'local_priority', 'change_uuid': head['change_uuid']} if head['mode'] == 'local'
                        else {'kind': 'authority_changed', 'requested_change_uuid': authority_change_uuid,
                              'observed_change_uuid': head['change_uuid']})
                    return skip(proof)
                # Global/manual holds must not be hidden by a longer calendar hold.
                hold = (self._store.active_external_hold('*', now=_timestamp(now))
                        or self._store.active_external_hold(command.actuator_key, now=_timestamp(now)))
                if hold is not None:
                    previous = self._store.command_record(hold['command_uuid'])
                    if (hold['actuator_key'] != command.actuator_key or previous is None
                            or previous['origin'] != 'automation'
                            or previous['actuator_key'] != command.actuator_key):
                        return skip({'kind': 'external_hold', 'hold': hold})
                    self._validate_calendar_record(previous)
                own = planner.preview(definition['rule_uuid'], now=now)
                if own is not None and own[2].status == 'skipped' and own[2].scheduled_for == parse_calendar_utc(scheduled_for):
                    return skip()
                self._require_resolved_contradictions(command)
                self._session.require_active()
                self._session.validate_command(command)
                from ..domain.automation_planning import CalendarActionCandidate, arbitrate_calendar_actions
                candidates = []
                for other in self._store.automations():
                    if other["action"]["action_key"] not in {"set_state", "run_for"} or other["action"]["actuator_key"] != command.actuator_key:
                        continue
                    preview = planner.preview(other["rule_uuid"], now=now)
                    if preview is None:
                        continue
                    current_definition, _, step = preview
                    if step.status == "due" and step.scheduled_for == parse_calendar_utc(scheduled_for):
                        candidates.append(CalendarActionCandidate.from_definition(current_definition, scheduled_for))
                decisions = arbitrate_calendar_actions(candidates)
                selected = next((item for item in decisions if item.selected), None)
                if selected is None or selected.candidate.execution_uuid != execution_uuid:
                    raise CommandAuthorityBlocked("calendar is not the selected simultaneous state")
                plan = planner.plan_in_transaction(definition["rule_uuid"], now=now)
                occurrence = plan.occurrence
                if (plan.status != "due" or occurrence is None or occurrence["execution_uuid"] != execution_uuid
                        or occurrence["status_key"] != "recorded"):
                    raise CommandHandoffBlocked("calendar candidate is no longer the next due occurrence")
                uptime = self._session.current_uptime_ms()
                remaining = (int(wire_fields["expires_uptime_ms"]) - uptime) & 0xFFFFFFFF
                if not 100 <= remaining <= ttl_ms:
                    raise CommandHandoffBlocked("calendar original deadline elapsed while waiting")
                registration = {
                    "schema": contract.SCHEMA, "device_key": self._device_key, "command_uuid": identifier,
                    "actuator_key": command.actuator_key, "command_key": command.operation.value,
                    **({'duration_ms': command.duration_ms} if timed else {'target_state': command.state}),
                    "admitted_at": self._session.clock.now_utc().astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z"),
                    "ttl_ms": remaining, "physical_session": {"boot_id": wire_fields["boot_id"],
                        "edge_session": wire_fields["edge_session"], "uptime_ms": uptime},
                    "actor": {"kind": "automation", "rule_uuid": definition["rule_uuid"],
                        "rule_version": definition["version"], "execution_uuid": execution_uuid,
                        "scheduled_for": scheduled_for, "definition_hash": digest},
                    "authority_change_uuid": authority_change_uuid,
                }
                payload = {"request": _request_payload(command), "ttl_ms": remaining,
                    "wire_fields": wire_fields, "local_registration": registration,
                    "local_intent_hash": contract.intent_hash(registration), "local_site_key": self._site_key,
                    "automation_admission": {"snapshot_revision": occurrence["snapshot_revision"],
                                             "requested_ttl_ms": ttl_ms}}
                self._store.register_command(identifier, payload, origin="automation", actuator_key=command.actuator_key)
                self._store.append_journal("command.dispatch_attempt", {"attempt": 1, "uptime_ms": uptime},
                                           aggregate_id=identifier)
                decided = self._session.clock.now_utc().astimezone(timezone.utc)
                for decision in decisions:
                    if decision.selected:
                        continue
                    loser = planner.plan_in_transaction(decision.candidate.rule_uuid, now=now)
                    if (loser.status != "due" or loser.occurrence is None
                            or loser.occurrence["execution_uuid"] != decision.candidate.execution_uuid):
                        raise StoreError("calendar simultaneous candidate changed inside admission")
                    timed_loser = decision.candidate.action_key == 'run_for'
                    record_omission = (self._store.record_timed_automation_omission if timed_loser
                                       else self._store.record_automation_omission)
                    enqueue_omission = enqueue_original_timed_omission if timed_loser else enqueue_original_omission
                    record_omission(decision.candidate.execution_uuid,
                        winner_execution_uuid=execution_uuid, reason=decision.reason,
                        decided_at=decided.isoformat(timespec="microseconds").replace("+00:00", "Z"))
                    enqueue_omission(self._store, decision.candidate.execution_uuid,
                                              site_key=self._site_key, device_key=self._device_key)
                self._store.record_external_hold(command.actuator_key, identifier,
                    hold_until=_timestamp(decided + timedelta(seconds=self._external_hold_seconds)),
                    updated_at=_timestamp(decided))
                self._store.append_journal("automations.state_admitted", {
                    "site_key": self._site_key, "device_key": self._device_key,
                    "actuator_key": command.actuator_key, "scheduled_for": scheduled_for,
                    "execution_uuid": execution_uuid, "command_uuid": identifier,
                    "snapshot_revision": occurrence["snapshot_revision"],
                }, aggregate_id=f"automation-state:{self._site_key}:{self._device_key}:{command.actuator_key}:{scheduled_for}")
            return True

        wire = self._session.codec.encode("COMMAND", self._session.next_seq(), wire_fields)
        sent = await guarded_send(wire, before_write=admit)
        if type(sent) is not bool:
            raise StoreError("guarded physical writer returned invalid evidence")
        if sent:
            self._store.append_journal("command.dispatched", {"status": "received"}, aggregate_id=identifier)
        latest = self._store.command_record(identifier)
        if latest is None:
            if not sent and self._store.automation_policy_skip(execution_uuid) is not None:
                raise CommandAuthorityBlocked('calendar skipped by its original policy before physical admission')
            raise StoreError("calendar writer returned without durable admission")
        self._validate_calendar_record(latest)
        return CommandDispatch(identifier, latest["status"], sent)

    def _validate_calendar_group(self, events, actuator_key: str, scheduled_for: str) -> None:
        if len(events) != 1:
            raise StoreError("calendar state group has conflicting admissions")
        try:
            body = events[0]["payload"]
            record = self._store.command_record(body["command_uuid"])
            self._validate_calendar_record(record)
            original = record["payload"]["local_registration"]
            expected = {"site_key": self._site_key, "device_key": self._device_key,
                        "actuator_key": actuator_key, "scheduled_for": scheduled_for,
                        "execution_uuid": original["actor"]["execution_uuid"], "command_uuid": record["command_uuid"],
                        "snapshot_revision": record["payload"]["automation_admission"]["snapshot_revision"]}
            if (canonical_json(body) != canonical_json(expected)
                    or original["actuator_key"] != actuator_key or original["actor"]["scheduled_for"] != scheduled_for):
                raise StoreError("calendar state group differs from original admission")
        except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
            raise StoreError("calendar state group evidence is corrupt") from error

    def _validate_calendar_record(self, record) -> None:
        from ..domain import automation_registration as calendar
        from ..domain.automations import parse_calendar_utc
        from ..domain.local_recovery import parse_utc
        from ..domain.command_registration import contract_for
        try:
            payload = record["payload"]
            if (record["origin"] != "automation" or set(payload) != {"request", "ttl_ms", "wire_fields",
                    "local_registration", "local_intent_hash", "local_site_key", "automation_admission"}
                    or payload["local_site_key"] != self._site_key
                    or hashlib.sha256(canonical_json(payload).encode("ascii")).hexdigest() != record["payload_hash"]):
                raise ValueError("original calendar payload mismatch")
            original = payload["local_registration"]
            if original.get('schema') not in {calendar.SCHEMA, calendar.TIMED_SCHEMA}:
                raise ValueError('calendar admission requires its explicit contract')
            contract = contract_for(original)
            contract.validate_registration(original, expected_device_key=self._device_key)
            occurrence = self._store.automation_occurrence(original["actor"]["execution_uuid"])
            change = self._store.authority_change(original["authority_change_uuid"])
            publication = self._store.authority_publication(original["authority_change_uuid"])
            marker = payload["automation_admission"]
            if occurrence is None or change is None or publication is None:
                raise ValueError("original calendar evidence absent")
            timed = original['command_key'] == 'run_for'
            expected = PhysicalCommand(record['command_uuid'], CommandOperation.RUN_FOR if timed else CommandOperation.SET_STATE,
                actuator_key=record['actuator_key'], duration_ms=original['duration_ms'] if timed else None,
                state=None if timed else original['target_state'])
            original_action = {'action_key': original['command_key'], 'actuator_key': record['actuator_key'],
                **({'duration_seconds': original['duration_ms'] // 1000} if timed else {'target_state': original['target_state']})}
            wire = payload["wire_fields"]
            actor = original["actor"]
            if (set(marker) != {"snapshot_revision", "requested_ttl_ms"}
                    or marker["snapshot_revision"] != occurrence["snapshot_revision"]
                    or type(marker["requested_ttl_ms"]) is not int
                    or not original["ttl_ms"] <= marker["requested_ttl_ms"] <= 60_000
                    or occurrence["status_key"] != "recorded" or actor["rule_uuid"] != occurrence["rule_uuid"]
                    or actor["rule_version"] != occurrence["rule_version"] or actor["scheduled_for"] != occurrence["scheduled_for"]
                    or actor["definition_hash"] != hashlib.sha256(canonical_json(occurrence["definition"]).encode("ascii")).hexdigest()
                    or occurrence["definition"]["action"] != original_action
                    or parse_calendar_utc(original["admitted_at"]) < parse_calendar_utc(occurrence["recorded_at"])
                    or original["command_uuid"] != record["command_uuid"] or original["actuator_key"] != record["actuator_key"]
                    or payload["local_intent_hash"] != contract.intent_hash(original)
                    or payload["request"] != _request_payload(expected) or payload["ttl_ms"] != original["ttl_ms"]
                    or set(wire) != {"boot_id", "edge_session", "expires_uptime_ms", *_wire_request(expected)}
                    or any(wire[key] != value for key, value in _wire_request(expected).items())
                    or any(wire[key] != original["physical_session"][key] for key in ("boot_id", "edge_session"))
                    or int(wire["expires_uptime_ms"]) != ((original["physical_session"]["uptime_ms"] + original["ttl_ms"]) & 0xFFFFFFFF)
                    or publication["payload"] != change or change["mode"] != "automatic"
                    or change["site_key"] != self._site_key or change["device_key"] != self._device_key
                    or change["actuator_key"] != record["actuator_key"]
                    or parse_utc(change["occurred_at"]) > parse_calendar_utc(original["admitted_at"])
                    or self._store.command_attempt_count(record["command_uuid"]) != 1):
                raise ValueError("original calendar admission mismatch")
        except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
            raise StoreError("calendar admission lacks original durable evidence") from error

    async def _query_calendar(self, record) -> CommandDispatch:
        self._validate_calendar_record(record)
        status = record["status"]
        if status in {"completed", "failed", "expired"}:
            return CommandDispatch(record["command_uuid"], status, False)
        wire = record["payload"]["wire_fields"]
        if wire["boot_id"] != self._session.boot_id or wire["edge_session"] != self._session.edge_session:
            return CommandDispatch(record["command_uuid"], status, False)
        self._session.require_active()
        return await self._query(record["command_uuid"], status, wire,
            self._session.current_uptime_ms(), self._store.command_attempt_state(record["command_uuid"]))

    async def submit_local(
        self, command: PhysicalCommand, *, token: str, channel: object, ttl_ms: int = 5_000,
    ) -> CommandDispatch:
        """Internal owner entry only; composition and IPC WRITE remain unwired."""
        command.validate()
        if (command.operation is not CommandOperation.SET_STATE
                or command.actuator_key not in REVERSIBLE_ACTUATORS):
            raise CommandHandoffBlocked("local recovery only admits reversible set_state")
        if type(ttl_ms) is not int or not 100 <= ttl_ms <= self._maximum_ttl_ms:
            raise ValueError("command TTL is outside configured policy")
        _require_key(self._site_key, "site_key")
        _require_key(self._device_key, "device_key")
        if self._local_recovery is None:
            raise CommandHandoffBlocked("local recovery owner is unavailable")
        actor = self._local_recovery.authorize_command_for_owner(token, channel=channel)
        if self._store.mqtt_message_record(command.command_uuid) is not None:
            raise CommandHandoffBlocked("remote command UUID cannot become a local intervention")
        request = _request_payload(command)
        record = self._store.command_record(command.command_uuid)

        def check_duplicate(current):
            self._validate_local_record(current)
            if (current["payload"]["request"] != request
                    or current["payload"]["ttl_ms"] != ttl_ms
                    or current["payload"]["local_registration"]["actor"] != actor):
                raise CommandHandoffBlocked("local command idempotency conflict")

        if record is not None:
            check_duplicate(record)
            return await self._query_local(record)
        self._session.require_active()
        self._session.validate_command(command)
        guarded_send = getattr(self._serial, "send_guarded", None)
        if not callable(guarded_send):
            raise CommandHandoffBlocked("local command requires guarded physical writer")
        self._require_resolved_contradictions(command)
        wire_fields = self._session.command_envelope(ttl_ms)
        wire_fields.update(_wire_request(command))

        def admit() -> bool:
            nonlocal record
            current_actor = self._local_recovery.authorize_command_for_owner(token, channel=channel)
            if current_actor != actor:
                raise CommandHandoffBlocked("local recovery generation changed before admission")
            with self._store.transaction():
                record = self._store.command_record(command.command_uuid)
                if record is not None:
                    check_duplicate(record)
                    return False
                if self._store.mqtt_message_record(command.command_uuid) is not None:
                    raise CommandHandoffBlocked("remote command UUID cannot become a local intervention")
                self._require_resolved_contradictions(command)
                now = self._session.clock.now_utc().astimezone(timezone.utc)
                now_text = _timestamp(now)
                head = self._authority_head(command)
                if head is None:
                    head = self._initial_automatic_authority(command.actuator_key, now_text)
                change = {**head, "change_uuid": str(uuid4()),
                          "previous_change_uuid": head["change_uuid"], "mode": "local",
                          "reason": "local_command", "command_uuid": command.command_uuid,
                          "occurred_at": now_text, "hold_ms": LOCAL_HOLD_MS}
                registration = {
                    "schema": SCHEMA, "device_key": self._device_key,
                    "command_uuid": command.command_uuid, "actuator_key": command.actuator_key,
                    "command_key": "set_state", "target_state": command.state,
                    "admitted_at": now_text, "ttl_ms": ttl_ms,
                    "physical_session": {"boot_id": wire_fields["boot_id"],
                        "edge_session": wire_fields["edge_session"],
                        "uptime_ms": self._session.current_uptime_ms()}, "actor": actor,
                }
                payload = {"request": request, "ttl_ms": ttl_ms, "wire_fields": wire_fields,
                           "local_registration": registration, "local_intent_hash": intent_hash(registration),
                           "local_site_key": self._site_key, "local_authority": change["change_uuid"]}
                record = self._store.register_command(command.command_uuid, payload,
                    origin="local_recovery", actuator_key=command.actuator_key)
                self._store.record_authority_change(change)
                self._record_timer_anchor(change, LOCAL_HOLD_MS)
                self._store.record_external_hold(command.actuator_key, command.command_uuid,
                    hold_until=_timestamp(now + timedelta(milliseconds=LOCAL_HOLD_MS)), updated_at=now_text, replace=True)
                self._store.append_journal("command.dispatch_attempt",
                    {"attempt": 1, "uptime_ms": self._session.current_uptime_ms()},
                    aggregate_id=command.command_uuid)
            return True

        wire = self._session.codec.encode("COMMAND", self._session.next_seq(), wire_fields)
        sent = await guarded_send(wire, before_write=admit)
        if type(sent) is not bool:
            raise StoreError("guarded physical writer returned invalid evidence")
        if sent:
            self._store.append_journal("command.dispatched", {"status": "received"},
                                       aggregate_id=command.command_uuid)
        latest = self._store.command_record(command.command_uuid)
        if latest is None:
            raise StoreError("local writer returned without durable admission")
        self._validate_local_record(latest)
        return CommandDispatch(command.command_uuid, latest["status"], sent)

    def _require_resolved_contradictions(self, command: PhysicalCommand, *, local_only: bool = False) -> None:
        for other in self._store.pending_actuator_commands(command.actuator_key):
            if other["command_uuid"] == command.command_uuid:
                continue
            if not self._store.command_attempt_count(other["command_uuid"]):
                continue
            request = other["payload"].get("request", {})
            if local_only and other["origin"] != "local_recovery" and request.get("operation") != "all_off":
                continue
            if ((request.get("operation") == "set_state" and request.get("state") == command.state)
                    or (request.get("operation") == "all_off" and command.state == 0)):
                continue
            raise CommandAuthorityBlocked("contradictory command requires physical evidence first")

    def _validate_local_record(self, record) -> None:
        payload = record["payload"]
        if (record["origin"] != "local_recovery" or set(payload) != {
            "request", "ttl_ms", "wire_fields", "local_registration", "local_intent_hash",
            "local_site_key", "local_authority",
        } or payload["local_site_key"] != self._site_key
                or payload["local_intent_hash"] != intent_hash(payload["local_registration"])
                or hashlib.sha256(canonical_json(payload).encode("ascii")).hexdigest() != record["payload_hash"]):
            raise StoreError("local physical admission lacks original provenance")
        original = payload["local_registration"]
        expected = PhysicalCommand(record["command_uuid"], CommandOperation.SET_STATE,
                                   actuator_key=record["actuator_key"], state=original["target_state"])
        wire = payload["wire_fields"]
        publication = self._store.local_command_authority(record["command_uuid"])
        change = self._store.authority_change(payload["local_authority"])
        if (original["device_key"] != self._device_key or original["actor"]["kind"] != "local_recovery"
                or original["command_uuid"] != record["command_uuid"]
                or original["actuator_key"] != record["actuator_key"]
                or payload["request"] != _request_payload(expected) or payload["ttl_ms"] != original["ttl_ms"]
                or set(wire) != {"boot_id", "edge_session", "expires_uptime_ms", *_wire_request(expected)}
                or any(wire[key] != value for key, value in _wire_request(expected).items())
                or any(wire[key] != original["physical_session"][key] for key in ("boot_id", "edge_session"))
                or change is None or publication is None or publication["payload"] != change
                or change["command_uuid"] != record["command_uuid"] or change["site_key"] != self._site_key
                or change["device_key"] != self._device_key or change["actuator_key"] != record["actuator_key"]
                or change["occurred_at"] != original["admitted_at"]
                or self._store.command_attempt_count(record["command_uuid"]) != 1):
            raise StoreError("local physical admission differs from original authority")

    async def _query_local(self, record) -> CommandDispatch:
        self._validate_local_record(record)
        status = record["status"]
        if status in {"completed", "failed", "expired"}:
            return CommandDispatch(record["command_uuid"], status, False)
        wire = record["payload"]["wire_fields"]
        if wire["boot_id"] != self._session.boot_id or wire["edge_session"] != self._session.edge_session:
            return CommandDispatch(record["command_uuid"], status, False)
        self._session.require_active()
        return await self._query(record["command_uuid"], status, wire,
            self._session.current_uptime_ms(), self._store.command_attempt_state(record["command_uuid"]))

    def _clock_epoch(self) -> str:
        read = getattr(self._session.clock, "monotonic_epoch", None)
        epoch = read() if callable(read) else self._fallback_timer_epoch
        if not isinstance(epoch, str) or re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", epoch) is None:
            raise AuthorityClockUnavailable("local authority clock epoch is invalid")
        return epoch

    def _record_timer_anchor(self, change, remaining_ms: int) -> None:
        now_ms = self._session.clock.monotonic_ms()
        if type(now_ms) is not int or now_ms < 0:
            raise AuthorityClockUnavailable("local authority monotonic clock is invalid")
        self._store.append_journal("local.authority.timer", {
            "change_hash": change_hash(change), "clock_epoch": self._clock_epoch(),
            "started_ms": now_ms, "remaining_ms": remaining_ms,
        }, aggregate_id=change["change_uuid"])

    def _local_period_remaining(self, change, *, restore: bool) -> int | None:
        anchors = list(self._store.journal_events(aggregate_id=change["change_uuid"],
                                                 event_type="local.authority.timer", limit=1))
        epoch = self._clock_epoch()
        now_ms = self._session.clock.monotonic_ms()
        if type(now_ms) is not int or now_ms < 0:
            raise AuthorityClockUnavailable("local authority monotonic clock is invalid")
        if anchors:
            anchor = anchors[0]["payload"]
            if (set(anchor) != {"change_hash", "clock_epoch", "started_ms", "remaining_ms"}
                    or anchor["change_hash"] != change_hash(change)
                    or type(anchor["started_ms"]) is not int or anchor["started_ms"] < 0
                    or type(anchor["remaining_ms"]) is not int
                    or not 0 <= anchor["remaining_ms"] <= LOCAL_HOLD_MS
                    or not isinstance(anchor["clock_epoch"], str)):
                raise StoreError("local authority timer evidence is invalid")
            if anchor["clock_epoch"] == epoch:
                if now_ms < anchor["started_ms"]:
                    raise AuthorityClockUnavailable("local authority monotonic clock regressed")
                return max(0, anchor['remaining_ms'] - (now_ms - anchor['started_ms']))
        if not restore:
            return None
        # Another boot (or a proven pre-timer admission): restore only the
        # original UTC remainder once, then keep it independent of UTC jumps.
        admitted = datetime.fromisoformat(change["occurred_at"][:-1] + "+00:00")
        elapsed = self._session.clock.now_utc().astimezone(timezone.utc) - admitted
        if elapsed < timedelta(0):
            raise AuthorityClockUnavailable("local authority UTC clock predates its admission")
        remaining = max(0, LOCAL_HOLD_MS - elapsed // timedelta(milliseconds=1))
        self._record_timer_anchor(change, remaining)
        return remaining

    def _local_period_elapsed(self, change) -> bool:
        return self._local_period_remaining(change, restore=True) == 0

    def bind_local_recovery(self, access: LocalRecoveryAccess) -> None:
        if self._local_recovery is not None and self._local_recovery is not access:
            raise StoreError('local recovery owner cannot be replaced')
        self._local_recovery = access

    def local_command_document(self, command_uuid: str, *, token: str, channel: object):
        if self._local_recovery is None:
            raise CommandHandoffBlocked('local recovery owner unavailable')
        actor = self._local_recovery.authorize_command_for_owner(token, channel=channel)
        record = self._store.command_record(command_uuid)
        if record is None or record['origin'] != 'local_recovery' or 'local_authority' not in record['payload']:
            return None
        self._validate_local_record(record)
        if record['payload']['local_registration']['actor'] != actor:
            return None
        return {'command_uuid': command_uuid, 'actuator_key': record['actuator_key'],
                'requested_state': record['payload']['request']['state'], 'status': record['status']}

    def local_authority_document(self):
        result = []
        for actuator in sorted(REVERSIBLE_ACTUATORS):
            head = self._store.authority_head(self._site_key, self._device_key, actuator)
            mode, remaining, status = 'automatic', 0, 'not_required'
            if head is not None and head['mode'] == 'local':
                mode, remaining, status = 'local', None, 'unavailable'
                original = self._store.command_record(head['command_uuid'])
                if original is not None and original['payload'].get('local_authority') == head['change_uuid']:
                    self._validate_local_record(original)
                    try:
                        remaining = self._local_period_remaining(head, restore=False)
                    except AuthorityClockUnavailable:
                        pass
                    if remaining is not None:
                        status = 'verified'
            result.append({'actuator_key': actuator, 'mode': mode, 'remaining_ms': remaining, 'clock_status': status})
        return result

    def expire_local_authorities(self) -> tuple[str, ...]:
        """Existing owner tick; no transport, token, actuator write or new worker."""
        if self._site_key is None or self._device_key is None:
            return ()
        returned = []
        for actuator in sorted(REVERSIBLE_ACTUATORS):
            initial = self._store.authority_head(self._site_key, self._device_key, actuator)
            if initial is None or initial["mode"] != "local":
                self._timer_clock_errors.pop(actuator, None)
                continue
            original = self._store.command_record(initial["command_uuid"])
            if original is None or "local_authority" not in original["payload"]:
                continue
            with self._store.transaction():
                head = self._store.authority_head(self._site_key, self._device_key, actuator)
                if head is None or head["change_uuid"] != initial["change_uuid"]:
                    continue
                record = self._store.command_record(head["command_uuid"])
                if record is None or "local_authority" not in record["payload"]:
                    continue  # Never convert historical metadata into admission.
                self._validate_local_record(record)
                if record["payload"]["local_authority"] != head["change_uuid"]:
                    raise StoreError("local authority head differs from original admission")
                try:
                    elapsed = self._local_period_elapsed(head)
                except AuthorityClockUnavailable:
                    if self._timer_clock_errors.get(actuator) != head["change_uuid"]:
                        self._store.append_journal("local.authority.clock_unavailable", {
                            "change_uuid": head["change_uuid"], "code": "elapsed_time_unavailable",
                        }, aggregate_id=actuator)
                        self._timer_clock_errors[actuator] = head["change_uuid"]
                    continue
                self._timer_clock_errors.pop(actuator, None)
                if not elapsed:
                    continue
                change = {**head, "change_uuid": str(uuid4()), "previous_change_uuid": head["change_uuid"],
                          "mode": "automatic", "reason": "local_period_elapsed", "command_uuid": None,
                          "occurred_at": _timestamp(self._session.clock.now_utc().astimezone(timezone.utc)), "hold_ms": 0}
                self._store.record_authority_change(change)
                self._store.release_external_hold(actuator, head["command_uuid"])
                self._store.append_journal("local.authority.returned", {
                    "previous_change_uuid": head["change_uuid"], "change_uuid": change["change_uuid"],
                }, aggregate_id=actuator)
                returned.append(actuator)
        return tuple(returned)

    def _initial_automatic_authority(self, actuator_key: str, now_text: str):
        head = {"schema": AUTHORITY_SCHEMA, "site_key": self._site_key,
                "device_key": self._device_key, "actuator_key": actuator_key,
                "change_uuid": str(uuid4()), "previous_change_uuid": None,
                "mode": "automatic", "reason": "initialized", "command_uuid": None,
                "occurred_at": now_text, "hold_ms": 0}
        self._store.record_authority_change(head)
        return head

    def require_calendar_scope(self, *, site_key: str, device_key: str):
        _require_key(site_key, 'site_key')
        _require_key(device_key, 'device_key')
        if site_key != self._site_key or device_key != self._device_key:
            raise CommandHandoffBlocked('calendar scope differs from its owner')

    def prepare_calendar_authority(self, actuator_key: str, *, site_key: str, device_key: str):
        """Internal owner bootstrap; metadata alone grants no physical admission."""
        self.require_calendar_scope(site_key=site_key, device_key=device_key)
        if actuator_key not in REVERSIBLE_ACTUATORS:
            raise CommandHandoffBlocked('calendar authority cannot be prepared outside its owner scope')
        with self._store.transaction():
            head = self._store.authority_head(site_key, device_key, actuator_key)
            if head is None:
                head = self._initial_automatic_authority(actuator_key,
                    _timestamp(self._session.clock.now_utc().astimezone(timezone.utc)))
            return head

    def rule_generation(self, actuator_key: str) -> str | None:
        if self._site_key is None or self._device_key is None or actuator_key not in REVERSIBLE_ACTUATORS:
            return None
        head = self._store.authority_head(self._site_key, self._device_key, actuator_key)
        if head is not None and head["mode"] == "local":
            raise CommandAuthorityBlocked("local authority suppresses automatic rule")
        return None if head is None else head["change_uuid"]

    def rule_intent_is_current(self, command_uuid: str, generation: str | None) -> bool:
        record = self._store.command_record(command_uuid)
        if record is None or record["origin"] != "smart_rule" or record["status"] in {"failed", "expired"}:
            return False
        payload = record["payload"]
        snapshot = payload.get("authority_snapshot")
        if snapshot is None:
            return generation is None
        return (snapshot["site_key"] == self._site_key and snapshot["device_key"] == self._device_key
                and snapshot["change_uuid"] == generation)

    async def submit_fenced(self, message_id: str, *, ttl_ms: int = 5_000) -> CommandDispatch:
        """v2 handoff from the original durable MQTT/HTTPS inbox.

        Admission + first dispatch-attempt commit inside the one serial writer,
        after queueing and before I/O. Once attempted, a changed fence only
        permits QUERY; uncertainty cannot become a pre-dispatch rejection.
        """
        if type(ttl_ms) is not int or not 100 <= ttl_ms <= self._maximum_ttl_ms:
            raise ValueError("command TTL is outside configured policy")
        inbox, envelope, source = self._fenced_source(message_id)
        command = PhysicalCommand(message_id, CommandOperation.SET_STATE,
                                  actuator_key=envelope["payload"]["actuator_key"],
                                  state=envelope["payload"]["target_state"])
        command.validate()
        request = _request_payload(command)
        record = self._fenced_record(message_id, source, request)
        if inbox["status"] in {"rejected", "expired"}:
            if record is not None:
                raise StoreError("fenced terminal denial contradicts physical admission")
            return CommandDispatch(message_id, inbox["status"], False)
        if inbox["status"] not in {"received", "handed_off"}:
            raise StoreError("fenced inbox is not eligible for physical admission")
        if record is None and inbox["status"] == "handed_off":
            raise StoreError("fenced handoff lacks durable physical admission")
        if record is not None and record["status"] in {"completed", "failed", "expired"}:
            return CommandDispatch(message_id, record["status"], False)
        denial = self._fence_denial(inbox, envelope)
        if record is None and denial is not None:
            with self._store.transaction():
                return self._deny_fenced(inbox, envelope, denial)
        guarded_send = getattr(self._serial, "send_guarded", None)
        if not callable(guarded_send):
            raise CommandHandoffBlocked("fenced command requires guarded physical writer")
        self._session.require_active()
        self._session.validate_command(command)
        if record is None:
            wire_fields = self._session.command_envelope(ttl_ms)
            wire_fields.update(_wire_request(command))
            payload = {"request": request, "ttl_ms": ttl_ms,
                       "wire_fields": wire_fields, "fenced_source": source}
        else:
            payload = record["payload"]
            wire_fields = payload["wire_fields"]
        if (wire_fields["boot_id"] != self._session.boot_id
                or wire_fields["edge_session"] != self._session.edge_session):
            raise CommandHandoffBlocked("automatic command replay across physical sessions is forbidden")
        now_ms = self._session.current_uptime_ms()
        attempts = self._store.command_attempt_state(message_id)
        if record is not None:
            if record["status"] == "accepted":
                result = record.get("result") or {}
                try:
                    accepted_uptime = int(result["uptime_ms"])
                except (KeyError, TypeError, ValueError) as error:
                    raise StoreError("accepted command lacks valid durable uptime evidence") from error
                if not _elapsed(now_ms, accepted_uptime, self._query_after_ms):
                    return CommandDispatch(message_id, record["status"], False)
            if (record["status"] == "accepted" or denial is not None
                    or _deadline_reached(now_ms, int(wire_fields["expires_uptime_ms"]))
                    or attempts["dispatch_count"] >= 3):
                return await self._query(message_id, record["status"], wire_fields, now_ms, attempts)

        def admit() -> bool:
            nonlocal record
            with self._store.transaction():
                current_inbox, original, current_source = self._fenced_source(message_id)
                if current_source != source:
                    raise StoreError("fenced original source changed while awaiting physical writer")
                record = self._fenced_record(message_id, source, request)
                if current_inbox["status"] in {"rejected", "expired"}:
                    if record is not None:
                        raise StoreError("fenced denial contradicts physical admission")
                    return False
                if (current_inbox["status"] not in {"received", "handed_off"}
                        or (current_inbox["status"] == "handed_off" and record is None)):
                    raise StoreError("fenced inbox changed without physical admission")
                reason = self._fence_denial(current_inbox, original)
                if reason is not None:
                    if record is None:
                        self._deny_fenced(current_inbox, original, reason)
                    return False
                self._require_resolved_contradictions(command, local_only=True)
                state = self._store.command_attempt_state(message_id)
                uptime = self._session.current_uptime_ms()
                if record is not None:
                    if (record["status"] != "received" or record["payload"]["wire_fields"] != wire_fields
                            or state["dispatch_count"] >= 3):
                        return False
                    last = state["last_dispatch_uptime_ms"]
                    if last is not None and not _elapsed(uptime, last, self._retry_after_ms):
                        return False
                else:
                    record = self._store.register_command(message_id, payload, origin="external",
                                                          actuator_key=command.actuator_key)
                    now = self._session.clock.now_utc().astimezone(timezone.utc)
                    self._store.record_external_hold(command.actuator_key, message_id,
                        hold_until=_timestamp(now + timedelta(seconds=self._external_hold_seconds)),
                        updated_at=_timestamp(now))
                    # Crash after this commit is already ambiguous. Ingress
                    # recovery must not classify it as a pre-dispatch denial.
                    self._store.transition_mqtt_message(message_id, "handed_off")
                    self._store.append_journal("mqtt.command.handed_off", {
                        "message_id": message_id, "command_status": "received",
                        "serial_write_attempted": True,
                    }, aggregate_id=message_id)
                self._store.append_journal("command.dispatch_attempt",
                    {"attempt": state["dispatch_count"] + 1, "uptime_ms": uptime}, aggregate_id=message_id)
            # Disk commit may consume the remaining UTC validity. Keep its
            # conservative attempt evidence, but offer no bytes if it elapsed.
            return self._fence_denial(current_inbox, original) is None

        wire = self._session.codec.encode("COMMAND", self._session.next_seq(), wire_fields)
        sent = await guarded_send(wire, before_write=admit)
        if type(sent) is not bool:
            raise StoreError("guarded physical writer returned invalid evidence")
        if sent:
            self._store.append_journal("command.dispatched", {"status": "received"}, aggregate_id=message_id)
        latest = self._store.command_record(message_id)
        status = latest["status"] if latest is not None else self._store.mqtt_message_record(message_id)["status"]
        return CommandDispatch(message_id, status, sent)

    def _fenced_source(self, message_id):
        inbox = self._store.mqtt_message_record(message_id)
        if inbox is None or inbox["schema"] != COMMAND_SCHEMA:
            raise StoreError("fenced dispatch requires its original durable inbox")
        if hashlib.sha256(inbox["payload"]).hexdigest() != inbox["payload_hash"]:
            raise StoreError("fenced inbox original bytes failed their hash")
        try:
            envelope = decode_fenced_command(inbox["topic"], inbox["payload"])
        except (ValueError, TypeError, KeyError, ProtocolViolation) as error:
            raise StoreError("fenced inbox evidence is invalid") from error
        if (envelope["message_id"] != message_id or envelope["site_key"] != self._site_key
                or envelope["device_key"] != self._device_key or inbox["expires_at"] != envelope["expires_at"]):
            raise StoreError("fenced original identity does not match this coordinator")
        source = {key: envelope[key] for key in ("message_id", "site_key", "device_key", "authority_change_uuid")}
        source.update(topic=inbox["topic"], payload_hash=inbox["payload_hash"])
        return inbox, envelope, source

    def _fenced_record(self, message_id, source, request):
        record = self._store.command_record(message_id)
        if record is None:
            return None
        payload = record["payload"]
        wire = payload.get("wire_fields")
        expected = {"command_uuid": message_id, "operation": request["operation"],
                    "actuator_key": request["actuator_key"], "state": str(request["state"])}
        if (record["command_uuid"] != message_id or record["origin"] != "external"
                or record["actuator_key"] != request["actuator_key"]
                or set(payload) != {"request", "ttl_ms", "wire_fields", "fenced_source"}
                or type(payload.get("ttl_ms")) is not int or not 100 <= payload["ttl_ms"] <= self._maximum_ttl_ms
                or not isinstance(wire, Mapping)
                or set(wire) != {*expected, "boot_id", "edge_session", "expires_uptime_ms"}
                or any(wire[key] != value for key, value in expected.items())
                or payload.get("fenced_source") != source or payload.get("request") != request
                or hashlib.sha256(canonical_json(payload).encode("ascii")).hexdigest() != record["payload_hash"]
                or self._store.command_attempt_count(message_id) < 1):
            raise StoreError("fenced physical admission lacks its original dispatch evidence")
        return record

    def _fence_denial(self, inbox, envelope):
        try:
            authorize_fenced_command(inbox["topic"], envelope,
                current=self._store.authority_head(self._site_key, self._device_key, envelope["payload"]["actuator_key"]),
                now=self._session.clock.now_utc())
        except SyncContractError as error:
            if error.code not in {"mqtt.message_expired", "sync.authority_conflict"}:
                raise StoreError("fenced admission authority evidence is invalid") from error
            return error.code
        return None

    def _deny_fenced(self, inbox, envelope, code):
        # Caller owns the same transaction as the admission decision.
        message_id = envelope["message_id"]
        status = "expired" if code == "mqtt.message_expired" else "rejected"
        self._store.transition_mqtt_message(message_id, status)
        self._store.append_journal(f"mqtt.message.{status}", {
            "message_id": message_id, "code": code,
            "authority_change_uuid": envelope["authority_change_uuid"],
            "rejected_at": self._session.clock.now_utc().astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z"),
        }, aggregate_id=message_id)
        enqueue_original_rejection(self._store, {**inbox, "status": status},
                                   site_key=self._site_key, device_key=self._device_key)
        return CommandDispatch(message_id, status, False)

    async def _query(self, command_uuid, status, wire_fields, current_uptime, attempt_state):
        last_query = attempt_state["last_query_uptime_ms"]
        if last_query is not None and not _elapsed(current_uptime, int(last_query), self._query_after_ms):
            return CommandDispatch(command_uuid, status, False)
        query = {"boot_id": wire_fields["boot_id"], "edge_session": wire_fields["edge_session"],
                 "command_uuid": command_uuid, "target": "command"}
        self._store.append_journal("command.query_attempt",
            {"attempt": int(attempt_state["query_count"]) + 1, "uptime_ms": current_uptime}, aggregate_id=command_uuid)
        await self._serial.send(self._session.codec.encode("QUERY", self._session.next_seq(), query))
        return CommandDispatch(command_uuid, status, False)

    async def recover_pending(self, *, limit: int = 100) -> list[CommandDispatch]:
        """Advance durable commands using the same safe submit path."""
        results: list[CommandDispatch] = []
        for record in self._store.pending_commands(limit):
            if record["origin"] == "automation":
                results.append(await self._query_calendar(record))
                continue
            if record["origin"] == "local_recovery":
                results.append(await self._query_local(record))
                continue
            payload = record["payload"]
            request = payload["request"]
            command = PhysicalCommand(
                command_uuid=request["command_uuid"],
                operation=CommandOperation(request["operation"]),
                actuator_key=request.get("actuator_key"),
                duration_ms=request.get("duration_ms"),
                state=request.get("state"),
            )
            wire_fields = payload["wire_fields"]
            if (
                wire_fields.get("edge_session") != self._session.edge_session
                or wire_fields.get("boot_id") != self._session.boot_id
            ):
                # Pending evidence from an earlier physical session remains
                # ambiguous and syncable, but is never replayed automatically.
                results.append(CommandDispatch(command.command_uuid, str(record["status"]), False))
                continue
            try:
                results.append(
                    await self.submit_fenced(record["command_uuid"], ttl_ms=int(payload["ttl_ms"]))
                    if "fenced_source" in payload else
                    await self.submit(
                        command,
                        ttl_ms=int(payload["ttl_ms"]),
                        origin=str(record.get("origin", "external")),
                        local_actor=payload.get("local_registration", {}).get("actor"),
                    )
                )
            except CommandAuthorityBlocked:
                # An excluded actuator must not stop recovery of the others.
                # No shared rejection/ACK is invented for a legacy payload.
                results.append(CommandDispatch(command.command_uuid, str(record["status"]), False))
        return results


def _request_payload(command: PhysicalCommand) -> dict[str, Any]:
    payload = asdict(command)
    payload["operation"] = command.operation.value
    return {key: value for key, value in payload.items() if value is not None}


def _wire_request(command: PhysicalCommand) -> dict[str, str]:
    fields = {"command_uuid": command.command_uuid, "operation": command.operation.value}
    if command.actuator_key is not None:
        fields["actuator_key"] = command.actuator_key
    if command.duration_ms is not None:
        fields["duration_ms"] = str(command.duration_ms)
    if command.state is not None:
        fields["state"] = str(command.state)
    return fields


def _deadline_reached(now_ms: int, deadline_ms: int) -> bool:
    return ((now_ms - deadline_ms) & 0xFFFFFFFF) < 0x80000000


def _elapsed(now_ms: int, then_ms: int, interval_ms: int) -> bool:
    elapsed = (now_ms - then_ms) & 0xFFFFFFFF
    return elapsed < 0x80000000 and elapsed >= interval_ms


def _timestamp(value) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")
