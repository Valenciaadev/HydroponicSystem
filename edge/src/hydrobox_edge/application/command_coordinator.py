"""Durable command handoff from domain requests to the physical session."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import timedelta, timezone
from typing import Any

from ..domain.commands import CommandOperation, PhysicalCommand
from ..domain.errors import CommandHandoffBlocked, StoreError
from ..domain.local_command_registration import SCHEMA, intent_hash
from ..domain.sync_v1 import _require_key
from ..ports.event_store import EventStore
from ..ports.serial_transport import FrameSender
from .physical_session import PhysicalSession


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
        if existing is None:
            # Missing capabilities during handshake mean not ready, not an
            # invalid actuator. Existing ingress already defers this condition.
            self._session.require_active()
            self._session.validate_command(command)
            wire_fields = self._session.command_envelope(ttl_ms)
            wire_fields.update(_wire_request(command))
            payload: dict[str, Any] = {"request": request, "ttl_ms": ttl_ms, "wire_fields": wire_fields}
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
                if origin == "external":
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
            last_query = attempt_state["last_query_uptime_ms"]
            if last_query is not None and not _elapsed(current_uptime, int(last_query), self._query_after_ms):
                return CommandDispatch(command.command_uuid, status, False)
            query = {
                "boot_id": wire_fields["boot_id"], "edge_session": wire_fields["edge_session"],
                "command_uuid": command.command_uuid, "target": "command",
            }
            self._store.append_journal(
                "command.query_attempt",
                {"attempt": int(attempt_state["query_count"]) + 1, "uptime_ms": current_uptime},
                aggregate_id=command.command_uuid,
            )
            await self._serial.send(
                self._session.codec.encode("QUERY", self._session.next_seq(), query)
            )
            return CommandDispatch(command.command_uuid, status, False)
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

    async def recover_pending(self, *, limit: int = 100) -> list[CommandDispatch]:
        """Advance durable commands using the same safe submit path."""
        results: list[CommandDispatch] = []
        for record in self._store.pending_commands(limit):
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
            results.append(
                await self.submit(
                    command,
                    ttl_ms=int(payload["ttl_ms"]),
                    origin=str(record.get("origin", "external")),
                    local_actor=payload.get("local_registration", {}).get("actor"),
                )
            )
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
