import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from config.environment import load_project_environment


load_project_environment()


LOGGER_NAME = "hydrobox"
DEFAULT_LOG_LEVEL = "INFO"
VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
SENSITIVE_NAME_PARTS = (
    "ACCESS_CODE",
    "API_KEY",
    "CREDENTIAL",
    "PASSWORD",
    "PRIVATE_KEY",
    "SECRET",
    "TOKEN",
)


class LoggingConfigurationError(RuntimeError):
    """The process logging configuration is invalid."""


class RedactingFormatter(logging.Formatter):
    """Remove configured secret values from the final rendered record."""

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
        rendered = super().format(record)
        for secret in self._secret_values:
            rendered = rendered.replace(secret, "<secret>")
        return rendered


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
    secrets = _sensitive_values(environ)
    formatter = RedactingFormatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s",
        secret_values=secrets,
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


_package_logger = logging.getLogger(LOGGER_NAME)
if not _package_logger.handlers:
    _package_logger.addHandler(logging.NullHandler())
_package_logger.propagate = False
