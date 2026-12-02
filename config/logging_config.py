import logging
import json
import os
import re
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from config.environment import load_project_environment


load_project_environment()


LOGGER_NAME = "hydrobox"
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_LOG_FORMAT = "text"
VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
VALID_LOG_FORMATS = {"json", "text"}
SENSITIVE_NAME_PARTS = (
    "ACCESS_CODE",
    "API_KEY",
    "AUTHORIZATION",
    "CERTIFICATE",
    "CREDENTIAL",
    "DSN",
    "PASSWORD",
    "PRIVATE_KEY",
    "SECRET",
    "TOKEN",
)
REDACTED = "<secret>"
INLINE_SECRET_PATTERN = re.compile(
    r"(?i)\b(authorization|credential|dsn|password|secret|token|(?:api|mqtt)[_-]?key)"
    r"\s*[:=]\s*([^\s,;]+)"
)
OPERATIONAL_FIELDS = {
    "accepted",
    "action_key",
    "alert_uuid",
    "attempted",
    "attempts",
    "batch_uuid",
    "causation_id",
    "claimed",
    "cleanup_exception_type",
    "command_uuid",
    "component",
    "correlation_id",
    "device_key",
    "dispatched",
    "duplicate",
    "duration_ms",
    "error_code",
    "event_uuid",
    "exception_type",
    "execution_uuid",
    "failed",
    "message_id",
    "notification_failed",
    "notified",
    "opened",
    "operation",
    "outcome",
    "rejected",
    "repeated",
    "resolved",
    "request_id",
    "site_key",
    "skipped",
    "status",
}


class LoggingConfigurationError(RuntimeError):
    """The process logging configuration is invalid."""


def _redact(value, *, secret_values=(), key=None):
    if key is not None and any(part in key.upper() for part in SENSITIVE_NAME_PARTS):
        return REDACTED
    if isinstance(value, Mapping):
        return {
            str(item_key): _redact(
                item_value,
                secret_values=secret_values,
                key=str(item_key),
            )
            for item_key, item_value in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact(item, secret_values=secret_values) for item in value]
    if isinstance(value, str):
        rendered = INLINE_SECRET_PATTERN.sub(
            lambda match: f"{match.group(1)}={REDACTED}",
            value,
        )
        for secret in secret_values:
            rendered = rendered.replace(secret, REDACTED)
        return rendered
    return value


class RedactingFormatter(logging.Formatter):
    """Render text events while removing named and configured secrets."""

    def __init__(self, *args, secret_values=(), **kwargs):
        super().__init__(*args, **kwargs)
        self._secret_values = tuple(
            sorted(
                {str(value) for value in secret_values if value},
                key=len,
                reverse=True,
            )
        )

    def format(self, record):
        if isinstance(record.msg, Mapping):
            event = _redact(record.msg, secret_values=self._secret_values)
            message = " ".join(
                f"{key}={event[key]}" for key in sorted(event)
            )
            rendered = (
                f"{self.formatTime(record, self.datefmt)} "
                f"{record.levelname} {record.name}: {message}"
            )
        else:
            rendered = super().format(record)
        return _redact(rendered, secret_values=self._secret_values)


class JsonRedactingFormatter(logging.Formatter):
    """Emit a flat JSON envelope suitable for correlation and ingestion."""

    def __init__(self, *, secret_values=()):
        super().__init__()
        self._secret_values = tuple(
            sorted(
                {str(value) for value in secret_values if value},
                key=len,
                reverse=True,
            )
        )

    def format(self, record):
        envelope = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                timezone.utc,
            ).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "severity": record.levelname,
            "logger": record.name,
        }
        if isinstance(record.msg, Mapping):
            details = _redact(record.msg, secret_values=self._secret_values)
            envelope.update(
                {
                    key: value
                    for key, value in details.items()
                    if key not in {"timestamp", "severity", "logger"}
                }
            )
        else:
            envelope["message"] = _redact(
                record.getMessage(),
                secret_values=self._secret_values,
            )
        if record.exc_info:
            envelope["exception_type"] = record.exc_info[0].__name__
        return json.dumps(envelope, separators=(",", ":"), sort_keys=True)


def _sensitive_values(environ):
    return [
        value
        for name, value in environ.items()
        if value
        and any(part in name.upper() for part in SENSITIVE_NAME_PARTS)
    ]


def _log_level(environ):
    level_name = environ.get(
        "HYDROBOX_LOG_LEVEL",
        DEFAULT_LOG_LEVEL,
    ).strip().upper()
    if level_name not in VALID_LOG_LEVELS:
        raise LoggingConfigurationError(
            "HYDROBOX_LOG_LEVEL debe ser DEBUG, INFO, WARNING, "
            "ERROR o CRITICAL."
        )
    return getattr(logging, level_name)


def _log_format(environ):
    format_name = environ.get(
        "HYDROBOX_LOG_FORMAT",
        DEFAULT_LOG_FORMAT,
    ).strip().lower()
    if format_name not in VALID_LOG_FORMATS:
        raise LoggingConfigurationError(
            "HYDROBOX_LOG_FORMAT debe ser text o json."
        )
    return format_name


def default_log_directory(environ=None):
    environ = os.environ if environ is None else environ
    configured = str(environ.get("HYDROBOX_LOG_DIR", "")).strip()
    if configured:
        return Path(configured).expanduser()

    if os.name == "nt" and environ.get("LOCALAPPDATA"):
        return Path(environ["LOCALAPPDATA"]) / "HydroBox" / "logs"
    if environ.get("XDG_STATE_HOME"):
        return Path(environ["XDG_STATE_HOME"]) / "hydrobox" / "logs"
    return Path.home() / ".local" / "state" / "hydrobox" / "logs"


def _reset_logger(logger):
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    logger.propagate = False
    setattr(logger, "_hydrobox_configured", False)


def configure_logging(
    environ=None,
    *,
    log_directory=None,
    stream=None,
    enable_file=True,
    force=False,
):
    """Configure the isolated HydroBox logger and return it."""
    environ = os.environ if environ is None else environ
    logger = logging.getLogger(LOGGER_NAME)
    if getattr(logger, "_hydrobox_configured", False) and not force:
        return logger

    level = _log_level(environ)
    format_name = _log_format(environ)
    secrets = _sensitive_values(environ)
    formatter = (
        JsonRedactingFormatter(secret_values=secrets)
        if format_name == "json"
        else RedactingFormatter(
            "%(asctime)s %(levelname)s %(name)s: %(message)s",
            secret_values=secrets,
        )
    )

    _reset_logger(logger)
    logger.setLevel(level)

    console_handler = logging.StreamHandler(stream or sys.stderr)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if enable_file:
        directory = Path(
            log_directory or default_log_directory(environ)
        )
        try:
            directory.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                directory / "hydrobox-desktop.log",
                maxBytes=2_000_000,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except OSError as error:
            logger.warning(
                "No fue posible habilitar el archivo de log: %s",
                error,
            )

    setattr(logger, "_hydrobox_configured", True)
    logger.debug("Logging de HydroBox inicializado.")
    return logger


def get_logger(component):
    return logging.getLogger(f"{LOGGER_NAME}.{component}")


def log_event(logger, level, event, *, exc_info=False, **fields):
    """Write a bounded operational event without accepting arbitrary payloads."""
    if not isinstance(event, str) or not event.strip():
        raise ValueError("event debe ser un texto no vacío.")
    unsupported = set(fields) - OPERATIONAL_FIELDS
    if unsupported:
        raise ValueError(
            "Campos de observabilidad no soportados: "
            + ", ".join(sorted(unsupported))
        )
    if any(isinstance(value, (Mapping, list, tuple, set)) for value in fields.values()):
        raise ValueError("Los campos de observabilidad deben ser escalares.")
    logger.log(level, {"event": event, **fields}, exc_info=exc_info)


_package_logger = logging.getLogger(LOGGER_NAME)
if not _package_logger.handlers:
    _package_logger.addHandler(logging.NullHandler())
_package_logger.propagate = False
