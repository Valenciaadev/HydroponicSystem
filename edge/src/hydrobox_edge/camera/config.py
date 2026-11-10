"""Fail-closed configuration for the optional isolated camera process."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping
import re

from hydrobox_edge.config import Environment, LocalReadConfig
from hydrobox_edge.domain.errors import ConfigurationError

from .domain import CameraConfigurationError


PREFIX = "HYDROBOX_CAMERA_"
_TRUE = frozenset({"1", "true", "yes", "on"})
_FALSE = frozenset({"0", "false", "no", "off"})


@dataclass(frozen=True)
class LocalPreviewConfig:
    socket_path: Path
    viewer_uids: frozenset[int]
    auth_socket_path: Path
    auth_server_uid: int

    def __post_init__(self):
        try:
            LocalReadConfig(self.socket_path, self.viewer_uids)
            LocalReadConfig(self.auth_socket_path, frozenset({self.auth_server_uid}))
            first, second = self.socket_path.parent, self.auth_socket_path.parent
            if first.is_relative_to(second) or second.is_relative_to(first):
                raise ConfigurationError('separate local camera service directories required')
        except (ConfigurationError, ValueError, UnicodeError):
            raise CameraConfigurationError('invalid local preview settings') from None

    @classmethod
    def from_environment(cls, values):
        fields = [values.get(PREFIX+name, '').strip() for name in
                  ('LOCAL_PREVIEW_SOCKET', 'LOCAL_VIEWER_UIDS', 'LOCAL_AUTH_SOCKET', 'LOCAL_AUTH_SERVER_UID')]
        if not any(fields):
            return None
        media, viewers, auth, uid = fields
        parts = viewers.split(',')
        if (not all(fields) or not 1 <= len(parts) <= 4 or len(set(parts)) != len(parts)
                or any(re.fullmatch(r'0|[1-9][0-9]{0,9}', value) is None for value in [*parts, uid])):
            raise CameraConfigurationError('local preview requires explicit MEDIA/auth endpoints and UIDs')
        return cls(Path(media), frozenset(map(int, parts)), Path(auth), int(uid))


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
    local_preview: LocalPreviewConfig | None = None
    capture_device: str | None = None
    capture_format: str = 'mjpeg'
    local_api_base_url: str | None = None
    local_api_ca_file: Path | None = None

    def __post_init__(self):
        if type(self.capture_format) is not str or self.capture_format not in {'mjpeg', 'nv12'}:
            raise CameraConfigurationError('camera capture format is unsupported')
        if self.local_api_base_url is not None:
            from .https_local_verifier import local_api_origin
            try:
                local_api_origin(self.local_api_base_url, self.site_id, self.device_id)
                if (not self.enabled or self.local_preview is None or self.adapter not in {'local', 'whip'}
                        or self.local_api_ca_file is not None and not self.local_api_ca_file.is_absolute()):
                    raise ValueError
            except (ValueError, TypeError, AttributeError):
                raise CameraConfigurationError('invalid local API authorization settings') from None
        elif self.local_api_ca_file is not None:
            raise CameraConfigurationError('local API CA requires an explicit API origin')

    @classmethod
    def from_environment(cls, source: Mapping[str, str]) -> "CameraConfig":
        enabled = _boolean(source, "ENABLED", False)
        environment_value = source.get(f"{PREFIX}ENVIRONMENT", "development").strip().lower()
        try:
            environment = Environment(environment_value)
        except ValueError as error:
            raise CameraConfigurationError("camera environment is unsupported") from error
        adapter = source.get(f"{PREFIX}ADAPTER", "disabled").strip().lower()
        if adapter not in {"disabled", "fake", "whip", "local"}:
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
        local_preview = LocalPreviewConfig.from_environment(source)
        capture_device = source.get(f'{PREFIX}CAPTURE_DEVICE', '').strip() or None
        if adapter == 'local':
            device = PurePosixPath(capture_device or '')
            if (not capture_device or not device.is_absolute() or device.parent != PurePosixPath('/dev/v4l/by-id')
                    or '..' in device.parts or '\0' in capture_device or '\\' in capture_device
                    or any(ord(character) < 32 for character in capture_device)
                    or len(capture_device) > 4096
                    or local_preview is None or any((api_base_url, api_ca_file, api_credential_file))):
                raise CameraConfigurationError('local camera requires explicit stable device and local-only endpoints')
        elif capture_device is not None:
            raise CameraConfigurationError('capture device is only configured for local preview')
        if local_preview is not None:
            if not enabled or any(re.fullmatch(r'[a-z][a-z0-9_-]{2,63}', key) is None for key in (site_id, device_id)):
                raise CameraConfigurationError('local preview requires an enabled camera and canonical site/device')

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
            local_preview=local_preview,
            capture_device=capture_device,
            capture_format=source.get(f'{PREFIX}CAPTURE_FORMAT', 'mjpeg').strip().lower(),
            local_api_base_url=source.get(f'{PREFIX}LOCAL_API_BASE_URL', '').strip() or None,
            local_api_ca_file=_path(source, 'LOCAL_API_CA_FILE'),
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
