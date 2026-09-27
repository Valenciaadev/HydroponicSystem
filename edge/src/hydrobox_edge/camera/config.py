"""Fail-closed configuration for the optional isolated camera process."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from hydrobox_edge.config import Environment

from .domain import CameraConfigurationError


PREFIX = "HYDROBOX_CAMERA_"
_TRUE = frozenset({"1", "true", "yes", "on"})
_FALSE = frozenset({"0", "false", "no", "off"})


@dataclass(frozen=True)
class CameraConfig:
    enabled: bool
    environment: Environment
    adapter: str
    site_id: str
    device_id: str
    poll_seconds: float
    api_request_timeout_seconds: float
    api_base_url: str | None
    api_ca_file: Path | None
    api_credential_file: Path | None

    @classmethod
    def from_environment(cls, source: Mapping[str, str]) -> "CameraConfig":
        enabled = _boolean(source, "ENABLED", False)
        environment_value = source.get(f"{PREFIX}ENVIRONMENT", "development").strip().lower()
        try:
            environment = Environment(environment_value)
        except ValueError as error:
            raise CameraConfigurationError("camera environment is unsupported") from error
        adapter = source.get(f"{PREFIX}ADAPTER", "disabled").strip().lower()
        if adapter not in {"disabled", "fake", "whip"}:
            raise CameraConfigurationError("camera adapter is unsupported")
        site_id = source.get(f"{PREFIX}SITE_ID", "").strip()
        device_id = source.get(f"{PREFIX}DEVICE_ID", "").strip()
        poll_seconds = _floating(source, "POLL_SECONDS", 2.0, 0.1, 60.0)
        api_request_timeout_seconds = _floating(
            source, "API_REQUEST_TIMEOUT_SECONDS", 5.0, 0.1, 30.0
        )
        api_base_url = source.get(f"{PREFIX}API_BASE_URL", "").strip() or None
        api_ca_file = _path(source, "API_CA_FILE")
        api_credential_file = _path(source, "API_CREDENTIAL_FILE")

        if enabled and (not site_id or not device_id):
            raise CameraConfigurationError("enabled camera requires site and device identity")
        if not enabled and adapter != "disabled":
            raise CameraConfigurationError("disabled camera requires disabled adapter")
        if enabled and adapter == "disabled":
            raise CameraConfigurationError("enabled camera requires an adapter")
        if adapter == "whip":
            if not api_base_url or not api_base_url.startswith("https://"):
                raise CameraConfigurationError("WHIP camera requires HTTPS API_BASE_URL")
            if api_ca_file is None or api_credential_file is None:
                raise CameraConfigurationError("WHIP camera requires CA and credential files")
        if environment is Environment.PRODUCTION and (not enabled or adapter != "whip"):
            raise CameraConfigurationError("production camera requires enabled WHIP adapter")
        if environment is Environment.PRODUCTION:
            for path in (api_ca_file, api_credential_file):
                if path is None or not path.is_absolute():
                    raise CameraConfigurationError("production camera paths must be absolute")

        return cls(
            enabled=enabled,
            environment=environment,
            adapter=adapter,
            site_id=site_id,
            device_id=device_id,
            poll_seconds=poll_seconds,
            api_request_timeout_seconds=api_request_timeout_seconds,
            api_base_url=api_base_url,
            api_ca_file=api_ca_file,
            api_credential_file=api_credential_file,
        )


def _boolean(source: Mapping[str, str], name: str, default: bool) -> bool:
    raw = source.get(f"{PREFIX}{name}")
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in _TRUE:
        return True
    if value in _FALSE:
        return False
    raise CameraConfigurationError(f"{PREFIX}{name} must be boolean")


def _floating(
    source: Mapping[str, str], name: str, default: float, minimum: float, maximum: float
) -> float:
    raw = source.get(f"{PREFIX}{name}", str(default)).strip()
    try:
        value = float(raw)
    except ValueError as error:
        raise CameraConfigurationError(f"{PREFIX}{name} must be numeric") from error
    if not minimum <= value <= maximum:
        raise CameraConfigurationError(f"{PREFIX}{name} is outside the safe range")
    return value


def _path(source: Mapping[str, str], name: str) -> Path | None:
    raw = source.get(f"{PREFIX}{name}", "").strip()
    return Path(raw).expanduser() if raw else None
