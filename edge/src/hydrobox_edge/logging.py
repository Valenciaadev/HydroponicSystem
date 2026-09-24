"""Structured logging with bounded, recursive secret redaction."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging as stdlib_logging
import re
from typing import Any, Mapping


REDACTED = "<redacted>"
_SENSITIVE_NAMES = ("authorization", "certificate", "credential", "dsn", "key", "password", "secret", "token")
_LOGICAL_KEY_NAMES = {
    "action_key",
    "actuator_key",
    "crop_key",
    "device_key",
    "nutrient_key",
    "sensor_key",
    "site_key",
}
_INLINE_SECRET = re.compile(
    r"(?i)\b(authorization|credential|dsn|password|secret|token|(?:api|mqtt)[_-]?key)"
    r"\s*[:=]\s*([^\s,;]+)"
)


def redact(value: Any, *, key: str | None = None) -> Any:
    if (
        key is not None
        and key.lower() not in _LOGICAL_KEY_NAMES
        and any(fragment in key.lower() for fragment in _SENSITIVE_NAMES)
    ):
        return REDACTED
    if isinstance(value, Mapping):
        return {str(item_key): redact(item_value, key=str(item_key)) for item_key, item_value in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return _INLINE_SECRET.sub(lambda match: f"{match.group(1)}={REDACTED}", value)
    return value


class JsonFormatter(stdlib_logging.Formatter):
    """Minimal JSON formatter with a fixed low-cardinality envelope."""

    def format(self, record: stdlib_logging.LogRecord) -> str:
        message = record.msg if isinstance(record.msg, Mapping) else record.getMessage()
        envelope = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "severity": record.levelname,
            "logger": record.name,
        }
        if isinstance(message, Mapping):
            details = redact(message)
            envelope.update(
                {
                    key: value
                    for key, value in details.items()
                    if key not in {"timestamp", "severity", "logger"}
                }
            )
        else:
            envelope["message"] = redact(message)
        if record.exc_info:
            envelope["exception_type"] = record.exc_info[0].__name__
        return json.dumps(envelope, separators=(",", ":"), sort_keys=True)


class TextFormatter(stdlib_logging.Formatter):
    def format(self, record: stdlib_logging.LogRecord) -> str:
        if isinstance(record.msg, Mapping):
            redacted = redact(record.msg)
            message = " ".join(
                f"{key}={redacted[key]}" for key in sorted(redacted)
            )
        else:
            message = redact(record.getMessage())
        return f"{record.levelname} {record.name}: {message}"


def configure_logging(level: str, format_name: str) -> None:
    handler = stdlib_logging.StreamHandler()
    handler.setFormatter(JsonFormatter() if format_name == "json" else TextFormatter())
    root = stdlib_logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
