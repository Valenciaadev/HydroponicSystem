"""Pure deterministic Smart Rule definitions and threshold semantics."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
import math
import re
from typing import Any, Mapping
from uuid import RFC_4122, UUID

from .errors import ProtocolViolation


_KEY_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,63}")
_ALLOWED_ACTUATOR_TYPES = frozenset({"water_pump", "light", "fan"})


@dataclass(frozen=True)
class SmartRuleDefinition:
    rule_uuid: str
    version: int
    sensor_key: str
    direction: str
    threshold: float
    hysteresis: float
    debounce_seconds: int
    cooldown_seconds: int
    freshness_seconds: int
    priority: int
    actuator_key: str
    actuator_type: str
    active_state: int
    inactive_state: int
    is_enabled: bool = True

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "SmartRuleDefinition":
        try:
            rule = cls(
                rule_uuid=value["rule_uuid"],
                version=value["version"],
                sensor_key=value["sensor_key"],
                direction=value.get("direction", value.get("direction_key")),
                threshold=value.get("threshold", value.get("threshold_value")),
                hysteresis=value["hysteresis"],
                debounce_seconds=value["debounce_seconds"],
                cooldown_seconds=value["cooldown_seconds"],
                freshness_seconds=value["freshness_seconds"],
                priority=value["priority"],
                actuator_key=value["actuator_key"],
                actuator_type=value["actuator_type"],
                active_state=value["active_state"],
                inactive_state=value["inactive_state"],
                is_enabled=value.get("is_enabled", True),
            )
        except (KeyError, TypeError) as error:
            raise ProtocolViolation("incomplete Smart Rule definition") from error
        rule.validate()
        return rule

    def validate(self) -> None:
        try:
            parsed_uuid = UUID(self.rule_uuid)
        except (ValueError, AttributeError, TypeError) as error:
            raise ProtocolViolation("invalid Smart Rule UUID") from error
        if (
            str(parsed_uuid) != self.rule_uuid
            or parsed_uuid.variant != RFC_4122
            or parsed_uuid.version not in {1, 2, 3, 4, 5}
        ):
            raise ProtocolViolation("invalid Smart Rule UUID")
        if type(self.version) is not int or self.version < 1:
            raise ProtocolViolation("Smart Rule version must be positive")
        if not isinstance(self.sensor_key, str) or not _KEY_PATTERN.fullmatch(self.sensor_key):
            raise ProtocolViolation("invalid Smart Rule sensor_key")
        if not isinstance(self.actuator_key, str) or not _KEY_PATTERN.fullmatch(self.actuator_key):
            raise ProtocolViolation("invalid Smart Rule actuator_key")
        if self.actuator_type not in _ALLOWED_ACTUATOR_TYPES:
            raise ProtocolViolation("Smart Rules cannot control dosing actuators")
        if self.direction not in {"above", "below"}:
            raise ProtocolViolation("Smart Rule direction must be above or below")
        if not _finite(self.threshold) or not _finite(self.hysteresis) or self.hysteresis < 0:
            raise ProtocolViolation("invalid Smart Rule threshold or hysteresis")
        _bounded_integer(self.debounce_seconds, 0, 3_600, "debounce_seconds")
        _bounded_integer(self.cooldown_seconds, 0, 86_400, "cooldown_seconds")
        _bounded_integer(self.freshness_seconds, 1, 3_600, "freshness_seconds")
        _bounded_integer(self.priority, 0, 100, "priority")
        if type(self.active_state) is not int or type(self.inactive_state) is not int:
            raise ProtocolViolation("Smart Rule states must be integers")
        if {self.active_state, self.inactive_state} != {0, 1}:
            raise ProtocolViolation("Smart Rule states must be reversible 0 and 1")
        if type(self.is_enabled) is not bool:
            raise ProtocolViolation("Smart Rule is_enabled must be boolean")

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)

    def target_active(self, value: float, *, currently_active: bool) -> bool:
        if not _finite(value):
            raise ProtocolViolation("Smart Rule evidence value must be finite")
        if self.direction == "above":
            if currently_active:
                return value > self.threshold - self.hysteresis
            return value >= self.threshold
        if currently_active:
            return value < self.threshold + self.hysteresis
        return value <= self.threshold


@dataclass(frozen=True)
class TelemetryEvidence:
    evidence_key: str
    sensor_key: str
    status: str
    observed_at: datetime
    value: float | None

    def usable_for(self, rule: SmartRuleDefinition, now: datetime) -> tuple[bool, str]:
        if self.sensor_key != rule.sensor_key:
            return False, "sensor_mismatch"
        if self.status != "ok" or self.value is None or not _finite(self.value):
            return False, "telemetry_not_ok"
        if self.observed_at.tzinfo is None or now.tzinfo is None:
            return False, "timestamp_not_aware"
        age_seconds = (now - self.observed_at).total_seconds()
        if age_seconds < 0:
            return False, "future_telemetry"
        if age_seconds > rule.freshness_seconds:
            return False, "stale_telemetry"
        return True, "ok"


def _finite(value: Any) -> bool:
    return type(value) in {int, float} and not isinstance(value, bool) and math.isfinite(value)


def _bounded_integer(value: Any, minimum: int, maximum: int, name: str) -> None:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ProtocolViolation(f"invalid Smart Rule {name}")
