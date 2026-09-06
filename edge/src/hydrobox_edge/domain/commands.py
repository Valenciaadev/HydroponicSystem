"""Command model independent from serial, MQTT, HTTP, and persistence."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re
from uuid import RFC_4122, UUID

from .errors import ProtocolViolation


class CommandOperation(str, Enum):
    ALL_OFF = "all_off"
    RUN_FOR = "run_for"
    SET_STATE = "set_state"


@dataclass(frozen=True)
class PhysicalCommand:
    command_uuid: str
    operation: CommandOperation
    actuator_key: str | None = None
    duration_ms: int | None = None
    state: int | None = None

    def validate(self) -> None:
        if not isinstance(self.operation, CommandOperation):
            raise ProtocolViolation("invalid command operation")
        try:
            parsed_uuid = UUID(self.command_uuid)
        except (ValueError, AttributeError) as error:
            raise ProtocolViolation("invalid command_uuid") from error
        if (
            str(parsed_uuid) != self.command_uuid
            or parsed_uuid.version not in {1, 2, 3, 4, 5}
            or parsed_uuid.variant != RFC_4122
        ):
            raise ProtocolViolation("invalid command_uuid")
        if self.operation is CommandOperation.ALL_OFF:
            if any(value is not None for value in (self.actuator_key, self.duration_ms, self.state)):
                raise ProtocolViolation("all_off cannot include actuator arguments")
            return
        if not isinstance(self.actuator_key, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", self.actuator_key):
            raise ProtocolViolation("actuator_key is required")
        if self.operation is CommandOperation.RUN_FOR:
            if type(self.duration_ms) is not int or not 1 <= self.duration_ms <= 86_400_000 or self.state is not None:
                raise ProtocolViolation("run_for requires positive duration_ms only")
        elif self.operation is CommandOperation.SET_STATE:
            if type(self.state) is not int or self.state not in (0, 1) or self.duration_ms is not None:
                raise ProtocolViolation("set_state requires state 0 or 1 only")
