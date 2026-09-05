import os
from dataclasses import dataclass, field

from config.environment import load_project_environment


load_project_environment()


CORE_DATABASE_NAME = "hydrobox"


class DatabaseConfigurationError(RuntimeError):
    """The local process does not have valid Core DB configuration."""


@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    port: int
    user: str
    password: str = field(repr=False)
    database: str = field(default=CORE_DATABASE_NAME, init=False)


def _required_value(environ, name, *, default=None):
    value = environ.get(name, default)
    value = str(value or "").strip()
    if not value:
        raise DatabaseConfigurationError(f"{name} no está configurada.")
    return value


def _database_port(environ):
    raw_value = environ.get("HYDROBOX_DB_PORT", "3306")
    try:
        port = int(raw_value)
    except (TypeError, ValueError) as error:
        raise DatabaseConfigurationError(
            "HYDROBOX_DB_PORT debe ser un entero válido."
        ) from error
    if not 1 <= port <= 65535:
        raise DatabaseConfigurationError(
            "HYDROBOX_DB_PORT debe estar entre 1 y 65535."
        )
    return port


def read_database_settings(environ=None):
    """Return validated settings for the canonical HydroBox Core only."""
    environ = os.environ if environ is None else environ
    return DatabaseSettings(
        host=_required_value(
            environ,
            "HYDROBOX_DB_HOST",
            default="127.0.0.1",
        ),
        port=_database_port(environ),
        user=_required_value(
            environ,
            "HYDROBOX_DB_USER",
            default="hydro",
        ),
        password=_required_value(environ, "HYDROBOX_DB_PASSWORD"),
    )
