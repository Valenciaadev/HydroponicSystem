"""Transport-neutral ingress for logical commands originating in Desktop."""

from __future__ import annotations

from collections.abc import Mapping

from ..domain.commands import CommandOperation, PhysicalCommand
from ..domain.errors import ProtocolViolation
from .command_coordinator import CommandCoordinator, CommandDispatch


class DesktopCommandIngress:
    """Map one Desktop Core command into the durable Edge coordinator."""

    def __init__(self, coordinator: CommandCoordinator, *, ttl_ms: int = 5_000):
        if type(ttl_ms) is not int or ttl_ms < 100:
            raise ValueError("Desktop ingress ttl_ms must be at least 100")
        self._coordinator = coordinator
        self._ttl_ms = ttl_ms

    async def submit(self, payload: Mapping) -> CommandDispatch:
        command = _physical_command(payload)
        return await self._coordinator.submit(command, ttl_ms=self._ttl_ms)

    async def submit_fenced(self, message_id: str) -> CommandDispatch:
        # Only a durable inbox reference crosses this boundary, never a copy
        # of v2's payload stripped of its original scope/generation/expiry.
        return await self._coordinator.submit_fenced(message_id, ttl_ms=self._ttl_ms)


def _physical_command(payload: Mapping) -> PhysicalCommand:
    if not isinstance(payload, Mapping):
        raise ProtocolViolation("Desktop command payload must be a mapping")
    command_key = payload.get("command_key")
    common = {
        "command_uuid": payload.get("command_uuid"),
        "actuator_key": payload.get("actuator_key"),
    }
    if command_key == "set_state":
        if (
            type(payload.get("target_state")) is not int
            or payload.get("duration_ms") is not None
        ):
            raise ProtocolViolation("invalid Desktop set_state payload")
        command = PhysicalCommand(
            **common,
            operation=CommandOperation.SET_STATE,
            state=payload["target_state"],
        )
    elif command_key == "run_for":
        if (
            type(payload.get("duration_ms")) is not int
            or payload.get("target_state") is not None
        ):
            raise ProtocolViolation("invalid Desktop run_for payload")
        command = PhysicalCommand(
            **common,
            operation=CommandOperation.RUN_FOR,
            duration_ms=payload["duration_ms"],
        )
    else:
        raise ProtocolViolation("unsupported Desktop command_key")
    command.validate()
    return command
