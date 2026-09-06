"""Telemetry model preserving the distinction between zero and missing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math

from .errors import ProtocolViolation


_SENSOR_UNITS = {
    "air_humidity": "percent",
    "air_temperature": "degC",
    "orp": "mV",
    "ph": "pH",
    "water_level": "cm",
    "water_temperature": "degC",
}


class TelemetryStatus(str, Enum):
    OK = "ok"
    MISSING = "missing"
    ERROR = "error"


@dataclass(frozen=True)
class TelemetrySample:
    sensor_key: str
    unit: str
    status: TelemetryStatus
    uptime_ms: int
    value: float | None = None
    error_code: str | None = None

    def validate(self) -> None:
        if _SENSOR_UNITS.get(self.sensor_key) != self.unit or not 0 <= self.uptime_ms <= 0xFFFFFFFF:
            raise ProtocolViolation("invalid telemetry identity or uptime")
        if self.status is TelemetryStatus.OK:
            if self.value is None or not math.isfinite(self.value) or self.error_code is not None:
                raise ProtocolViolation("ok telemetry requires a value only")
        elif self.value is not None or not self.error_code:
            raise ProtocolViolation("missing/error telemetry requires error_code and no value")
