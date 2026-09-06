"""Durable command handoff from domain requests to the physical session."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from ..adapters.serial.protocol_v1 import encode_frame
from ..domain.commands import PhysicalCommand
from ..domain.errors import StoreError
from ..ports.event_store import EventStore
from ..ports.serial_transport import SerialTransport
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
        serial: SerialTransport,
        store: EventStore,
        session: PhysicalSession,
        maximum_ttl_ms: int = 60_000,
    ):
        self._serial = serial
        self._store = store
        self._session = session
        self._maximum_ttl_ms = maximum_ttl_ms

    async def submit(self, command: PhysicalCommand, *, ttl_ms: int) -> CommandDispatch:
        command.validate()
        if type(ttl_ms) is not int or not 100 <= ttl_ms <= self._maximum_ttl_ms:
            raise ValueError("command TTL is outside configured policy")

        request = _request_payload(command)
        existing = self._store.command_record(command.command_uuid)
        if existing is None:
            self._session.validate_command(command)
            wire_fields = self._session.command_envelope(ttl_ms)
            wire_fields.update(_wire_request(command))
            payload: dict[str, Any] = {"request": request, "ttl_ms": ttl_ms, "wire_fields": wire_fields}
            record = self._store.register_command(command.command_uuid, payload)
        else:
            record = existing
            payload = record["payload"]
            if payload.get("request") != request or payload.get("ttl_ms") != ttl_ms:
                raise StoreError("command idempotency conflict")
            wire_fields = dict(payload["wire_fields"])

        status = str(record["status"])
        if status in {"completed", "failed", "expired"}:
            return CommandDispatch(command.command_uuid, status, False)
        self._session.require_active()
        if (
            wire_fields.get("edge_session") != self._session.edge_session
            or wire_fields.get("boot_id") != self._session.boot_id
        ):
            raise StoreError("automatic command replay across physical sessions is forbidden")

        current_uptime = self._session.current_uptime_ms()
        deadline = int(wire_fields["expires_uptime_ms"])
        if current_uptime is None:
            self._session.require_active()
            raise StoreError("Arduino uptime is unavailable")
        attempts = self._store.command_attempt_count(command.command_uuid)
        if status == "accepted" or (attempts and (_deadline_reached(current_uptime, deadline) or attempts >= 3)):
            # Expiry limits acceptance, not execution. An uncertain write may
            # have reached Arduino: query evidence, never invent a terminal.
            query = {
                "boot_id": wire_fields["boot_id"], "edge_session": wire_fields["edge_session"],
                "command_uuid": command.command_uuid, "target": "command",
            }
            await self._serial.send(encode_frame("QUERY", self._session.next_seq(), query))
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
        wire = encode_frame("COMMAND", self._session.next_seq(), wire_fields)
        # Commit intent before the irreversible I/O boundary, including failed
        # or cancelled sends. Recovery must assume bytes could have escaped.
        self._store.append_journal(
            "command.dispatch_attempt", {"attempt": attempts + 1}, aggregate_id=command.command_uuid
        )
        await self._serial.send(wire)
        self._store.append_journal(
            "command.dispatched",
            {"status": status},
            aggregate_id=command.command_uuid,
        )
        return CommandDispatch(command.command_uuid, status, True)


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
