"""Typed, fail-closed Edge configuration loaded from an explicit mapping."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import os
from pathlib import Path
import re
from typing import Mapping
from urllib.parse import urlparse

from .domain.errors import ConfigurationError


PREFIX = "HYDROBOX_EDGE_"
_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_-]{2,63}$")
_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
_LOG_FORMATS = frozenset({"json", "text"})
_SERIAL_ADAPTERS = frozenset({"disabled", "fake", "pyserial"})
_MESSAGE_BUS_ADAPTERS = frozenset({"disabled", "fake", "mqtt"})
_CENTRAL_API_ADAPTERS = frozenset({"disabled", "fake", "https"})


class Environment(str, Enum):
    TEST = "test"
    DEVELOPMENT = "development"
    PRODUCTION = "production"


@dataclass(frozen=True)
class RetryConfig:
    initial_ms: int = 250
    maximum_ms: int = 30_000
    jitter_ratio: float = 0.2


@dataclass(frozen=True)
class LocalReadConfig:
    socket_path: Path
    allowed_uids: frozenset[int]

    def __post_init__(self):
        if (not isinstance(self.socket_path, Path) or not self.socket_path.is_absolute()
                or ".." in self.socket_path.parts or "\0" in str(self.socket_path)
                or len(os.fsencode(self.socket_path)) >= 108
                or type(self.allowed_uids) is not frozenset or not 1 <= len(self.allowed_uids) <= 4
                or any(type(uid) is not int or not 0 <= uid <= 0x7FFFFFFF for uid in self.allowed_uids)):
            raise ConfigurationError("invalid local read settings")

    @classmethod
    def from_environment(cls, values):
        path = values.get(f"{PREFIX}LOCAL_READ_SOCKET", "").strip()
        uids = values.get(f"{PREFIX}LOCAL_READ_ALLOWED_UIDS", "").strip()
        if not path and not uids:
            return None
        parts = uids.split(",")
        if (not path or not 1 <= len(parts) <= 4 or len(set(parts)) != len(parts)
                or any(not re.fullmatch(r"0|[1-9][0-9]{0,9}", uid) for uid in parts)):
            raise ConfigurationError("local read requires a socket and explicit UID allowlist")
        try:
            return cls(Path(path), frozenset(int(uid) for uid in parts))
        except (ValueError, UnicodeError):
            raise ConfigurationError("invalid local read settings") from None


@dataclass(frozen=True)
class LocalAdminConfig:
    socket_path: Path

    def __post_init__(self):
        # Same bounded filesystem path syntax, no configurable admin allowlist.
        LocalReadConfig(self.socket_path, frozenset({0}))

    @classmethod
    def from_environment(cls, values):
        path = values.get(f"{PREFIX}LOCAL_ADMIN_SOCKET", "").strip()
        return cls(Path(path)) if path else None


@dataclass(frozen=True)
class LocalCameraAuthConfig:
    socket_path: Path
    camera_uid: int

    def __post_init__(self):
        LocalReadConfig(self.socket_path, frozenset({self.camera_uid}))

    @classmethod
    def from_environment(cls, values):
        path = values.get(f'{PREFIX}LOCAL_CAMERA_AUTH_SOCKET', '').strip()
        uid = values.get(f'{PREFIX}LOCAL_CAMERA_SERVICE_UID', '').strip()
        if not path and not uid:
            return None
        if not path or re.fullmatch(r'0|[1-9][0-9]{0,9}', uid) is None:
            raise ConfigurationError('local camera authorization requires its own socket and service UID')
        return cls(Path(path), int(uid))


@dataclass(frozen=True)
class EdgeConfig:
    site_id: str
    device_id: str
    environment: Environment
    state_dir: Path
    database_path: Path
    serial_adapter: str
    message_bus_adapter: str
    central_api_adapter: str
    serial_port: str | None
    serial_baud: int
    mqtt_host: str | None
    mqtt_port: int
    mqtt_ca_file: Path | None
    mqtt_cert_file: Path | None
    mqtt_key_file: Path | None
    mqtt_connect_timeout_seconds: int
    mqtt_queue_limit: int
    api_base_url: str | None
    api_ca_file: Path | None
    api_credential_file: Path | None
    api_request_timeout_seconds: int
    log_level: str
    log_format: str
    retry: RetryConfig
    local_read: LocalReadConfig | None = None
    local_admin: LocalAdminConfig | None = None
    local_camera_auth: LocalCameraAuthConfig | None = None

    @classmethod
    def from_environment(cls, source: Mapping[str, str] | None = None) -> "EdgeConfig":
        values = os.environ if source is None else source

        site_id = _required(values, "SITE_ID")
        device_id = _required(values, "DEVICE_ID")
        for name, value in (("SITE_ID", site_id), ("DEVICE_ID", device_id)):
            if not _IDENTIFIER.fullmatch(value):
                raise ConfigurationError(f"{PREFIX}{name} has invalid syntax")

        environment = _enum(values, "ENVIRONMENT", Environment, default="development")
        state_dir = Path(_required(values, "STATE_DIR")).expanduser()
        if not state_dir.is_absolute():
            raise ConfigurationError(f"{PREFIX}STATE_DIR must be an absolute path")
        database_value = values.get(f"{PREFIX}DATABASE_PATH", "").strip()
        database_path = Path(database_value).expanduser() if database_value else state_dir / "edge.sqlite3"
        if not database_path.is_absolute():
            raise ConfigurationError(f"{PREFIX}DATABASE_PATH must be an absolute path")
        local_read = LocalReadConfig.from_environment(values)
        local_admin = LocalAdminConfig.from_environment(values)
        local_camera_auth = LocalCameraAuthConfig.from_environment(values)
        if local_camera_auth is not None:
            if local_read is None or local_camera_auth.camera_uid in local_read.allowed_uids:
                raise ConfigurationError('camera service must be separate from explicit local readers')
        for endpoint in (local_read, local_admin, local_camera_auth):
            if endpoint is None:
                continue
            # Lexical normalization only: --check-config never probes filesystem.
            private_paths = (Path(os.path.abspath(state_dir)), Path(os.path.abspath(database_path.parent)))
            if any(endpoint.socket_path.is_relative_to(path) for path in private_paths):
                raise ConfigurationError("local socket must be outside private state/database directories")
        endpoints = [e for e in (local_read, local_admin, local_camera_auth) if e is not None]
        for index, endpoint in enumerate(endpoints):
            for other in endpoints[index+1:]:
                parents = endpoint.socket_path.parent, other.socket_path.parent
                if parents[0].is_relative_to(parents[1]) or parents[1].is_relative_to(parents[0]):
                    raise ConfigurationError("local admin, reader and camera-auth directories must be separate")

        serial_adapter = _choice(values, "SERIAL_ADAPTER", _SERIAL_ADAPTERS, "fake")
        message_bus_adapter = _choice(values, "MESSAGE_BUS_ADAPTER", _MESSAGE_BUS_ADAPTERS, "fake")
        central_api_adapter = _choice(values, "CENTRAL_API_ADAPTER", _CENTRAL_API_ADAPTERS, "disabled")
        serial_port = values.get(f"{PREFIX}SERIAL_PORT", "").strip() or None
        serial_baud = _integer(values, "SERIAL_BAUD", 9600, minimum=1200, maximum=2_000_000)
        mqtt_host = values.get(f"{PREFIX}MQTT_HOST", "").strip() or None
        mqtt_port = _integer(values, "MQTT_PORT", 8883, minimum=1, maximum=65_535)
        mqtt_ca_file = _absolute_optional_path(values, "MQTT_CA_FILE")
        mqtt_cert_file = _absolute_optional_path(values, "MQTT_CERT_FILE")
        mqtt_key_file = _absolute_optional_path(values, "MQTT_KEY_FILE")
        mqtt_connect_timeout_seconds = _integer(
            values, "MQTT_CONNECT_TIMEOUT_SECONDS", 10, minimum=1, maximum=60
        )
        mqtt_queue_limit = _integer(
            values, "MQTT_QUEUE_LIMIT", 100, minimum=1, maximum=1000
        )
        api_base_url = values.get(f"{PREFIX}API_BASE_URL", "").strip() or None
        api_ca_file = _absolute_optional_path(values, "API_CA_FILE")
        api_credential_file = _absolute_optional_path(values, "API_CREDENTIAL_FILE")
        api_request_timeout_seconds = _integer(
            values, "API_REQUEST_TIMEOUT_SECONDS", 15, minimum=1, maximum=60
        )

        if serial_adapter == "pyserial" and serial_port is None:
            raise ConfigurationError(f"{PREFIX}SERIAL_PORT is required for pyserial")
        if serial_adapter != "pyserial" and serial_port is not None:
            raise ConfigurationError(f"{PREFIX}SERIAL_PORT is only valid for pyserial")
        if message_bus_adapter == "mqtt":
            if mqtt_host is None or None in (mqtt_ca_file, mqtt_cert_file, mqtt_key_file):
                raise ConfigurationError("mqtt requires host, CA, certificate, and key files")
        if central_api_adapter == "https":
            parsed_api_url = urlparse(api_base_url or "")
            if (
                parsed_api_url.scheme != "https"
                or not parsed_api_url.hostname
                or parsed_api_url.username is not None
                or parsed_api_url.password is not None
                or parsed_api_url.query
                or parsed_api_url.fragment
            ):
                raise ConfigurationError("https adapter requires a valid HTTPS API_BASE_URL")
            if api_ca_file is None or api_credential_file is None:
                raise ConfigurationError("https adapter requires CA and credential files")
        if environment is Environment.PRODUCTION:
            selected = {serial_adapter, message_bus_adapter, central_api_adapter}
            if "fake" in selected:
                raise ConfigurationError("production rejects fake adapters")
            if serial_adapter != "pyserial":
                raise ConfigurationError("production requires the pyserial adapter")
            if message_bus_adapter == central_api_adapter == "disabled":
                raise ConfigurationError("production requires at least one central transport")

        log_level = _choice(values, "LOG_LEVEL", _LOG_LEVELS, "INFO").upper()
        log_format = _choice(values, "LOG_FORMAT", _LOG_FORMATS, "text")
        retry = RetryConfig(
            initial_ms=_integer(values, "RETRY_INITIAL_MS", 250, minimum=10, maximum=60_000),
            maximum_ms=_integer(values, "RETRY_MAX_MS", 30_000, minimum=10, maximum=600_000),
            jitter_ratio=_floating(values, "RETRY_JITTER_RATIO", 0.2, minimum=0.0, maximum=1.0),
        )
        if retry.initial_ms > retry.maximum_ms:
            raise ConfigurationError("retry initial delay exceeds maximum delay")

        return cls(
            site_id=site_id,
            device_id=device_id,
            environment=environment,
            state_dir=state_dir,
            database_path=database_path,
            serial_adapter=serial_adapter,
            message_bus_adapter=message_bus_adapter,
            central_api_adapter=central_api_adapter,
            serial_port=serial_port,
            serial_baud=serial_baud,
            mqtt_host=mqtt_host,
            mqtt_port=mqtt_port,
            mqtt_ca_file=mqtt_ca_file,
            mqtt_cert_file=mqtt_cert_file,
            mqtt_key_file=mqtt_key_file,
            mqtt_connect_timeout_seconds=mqtt_connect_timeout_seconds,
            mqtt_queue_limit=mqtt_queue_limit,
            api_base_url=api_base_url,
            api_ca_file=api_ca_file,
            api_credential_file=api_credential_file,
            api_request_timeout_seconds=api_request_timeout_seconds,
            log_level=log_level,
            log_format=log_format,
            retry=retry,
            local_read=local_read,
            local_admin=local_admin,
            local_camera_auth=local_camera_auth,
        )


def _required(source: Mapping[str, str], name: str) -> str:
    value = source.get(f"{PREFIX}{name}", "").strip()
    if not value:
        raise ConfigurationError(f"{PREFIX}{name} is required")
    return value


def _choice(
    source: Mapping[str, str], name: str, allowed: frozenset[str], default: str
) -> str:
    value = source.get(f"{PREFIX}{name}", default).strip().lower()
    normalized_allowed = {item.lower() for item in allowed}
    if value not in normalized_allowed:
        raise ConfigurationError(f"{PREFIX}{name} has an unsupported value")
    return value


def _enum(
    source: Mapping[str, str], name: str, enum_type: type[Environment], *, default: str
) -> Environment:
    value = source.get(f"{PREFIX}{name}", default).strip().lower()
    try:
        return enum_type(value)
    except ValueError as error:
        raise ConfigurationError(f"{PREFIX}{name} has an unsupported value") from error


def _integer(
    source: Mapping[str, str], name: str, default: int, *, minimum: int, maximum: int
) -> int:
    raw = source.get(f"{PREFIX}{name}", str(default)).strip()
    try:
        value = int(raw, 10)
    except ValueError as error:
        raise ConfigurationError(f"{PREFIX}{name} must be an integer") from error
    if not minimum <= value <= maximum:
        raise ConfigurationError(f"{PREFIX}{name} is outside the safe range")
    return value


def _floating(
    source: Mapping[str, str], name: str, default: float, *, minimum: float, maximum: float
) -> float:
    raw = source.get(f"{PREFIX}{name}", str(default)).strip()
    try:
        value = float(raw)
    except ValueError as error:
        raise ConfigurationError(f"{PREFIX}{name} must be numeric") from error
    if not minimum <= value <= maximum:
        raise ConfigurationError(f"{PREFIX}{name} is outside the safe range")
    return value


def _absolute_optional_path(source: Mapping[str, str], name: str) -> Path | None:
    raw = source.get(f"{PREFIX}{name}", "").strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    if not path.is_absolute():
        raise ConfigurationError(f"{PREFIX}{name} must be an absolute path")
    return path
