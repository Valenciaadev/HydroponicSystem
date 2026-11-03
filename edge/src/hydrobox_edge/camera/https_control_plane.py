"""Authenticated HTTPS demand adapter for the isolated camera process."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import datetime
from http.client import HTTPException
import json
from pathlib import Path
import socket
import ssl
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPSHandler, OpenerDirector, Request, build_opener
from uuid import RFC_4122, UUID

from hydrobox_edge.config import Environment
from hydrobox_edge.security import InsecurePermissionsError, require_private_file

from .config import CameraConfig
from .domain import (
    CameraError,
    CameraDemand,
    PermanentCameraError,
    TransientCameraError,
)


_MAX_RESPONSE_BYTES = 65_536
_TRANSIENT_HTTP = frozenset({408, 425, 429, 500, 502, 503, 504})


class HttpsCameraControlPlane:
    """Fetch short-lived WHIP grants without persisting or logging credentials."""

    def __init__(self, config: CameraConfig, *, opener: OpenerDirector | None = None):
        if not config.enabled or config.adapter != "whip":
            raise ValueError("HTTPS camera control requires enabled WHIP configuration")
        if config.api_base_url is None or config.api_ca_file is None or config.api_credential_file is None:
            raise ValueError("HTTPS camera control configuration is incomplete")
        self._config = config
        self._base_url = config.api_base_url.rstrip("/")
        self._provided_opener = opener
        self._opener: OpenerDirector | None = None
        self._credential: str | None = None
        self._request_lock = asyncio.Lock()

    async def connect(self) -> None:
        if self._opener is not None:
            return
        credential = _read_credential(
            self._config.api_credential_file,
            require_private=self._config.environment is Environment.PRODUCTION,
        )
        opener = self._provided_opener
        if opener is None:
            if not self._config.api_ca_file.is_file():
                raise PermanentCameraError("camera_https.ca_file_unavailable")
            try:
                context = ssl.create_default_context(cafile=str(self._config.api_ca_file))
                context.check_hostname = True
                context.verify_mode = ssl.CERT_REQUIRED
                opener = build_opener(HTTPSHandler(context=context))
            except (OSError, ssl.SSLError) as error:
                raise PermanentCameraError("camera_https.tls_configuration_invalid") from error
        self._credential = credential
        self._opener = opener

    async def close(self) -> None:
        self._credential = None
        self._opener = None

    async def current_demand(self) -> CameraDemand:
        async with self._request_lock:
            if self._opener is None or self._credential is None:
                raise TransientCameraError("camera_https.not_connected")
            site = quote(self._config.site_id, safe="")
            request = Request(
                f"{self._base_url}/api/v1/sites/{site}/camera/demand",
                headers={
                    "Accept": "application/json",
                    "Authorization": f"Bearer {self._credential}",
                    "User-Agent": "hydrobox-edge-camera/1",
                },
                method="GET",
            )
            work = asyncio.create_task(asyncio.to_thread(self._request_blocking, request))
            try:
                document = await asyncio.shield(work)
            except asyncio.CancelledError:
                # Cancelling an asyncio wrapper cannot stop an HTTP thread.
                # Retain ownership until it returns, but never deliver its grant.
                while not work.done():
                    try:
                        await asyncio.shield(work)
                    except asyncio.CancelledError:
                        continue
                    except Exception:
                        break
                if not work.cancelled():
                    work.exception()
                raise
        return _parse_demand(document)

    def _request_blocking(self, request: Request) -> Mapping[str, object]:
        opener = self._opener
        if opener is None:
            raise TransientCameraError("camera_https.not_connected")
        try:
            with opener.open(
                request, timeout=self._config.api_request_timeout_seconds
            ) as response:
                if not 200 <= int(response.getcode()) < 300:
                    raise PermanentCameraError("camera_https.unexpected_status")
                if "application/json" not in str(response.headers.get("Content-Type", "")).lower():
                    raise PermanentCameraError("camera_https.response_not_json")
                raw = response.read(_MAX_RESPONSE_BYTES + 1)
        except HTTPError as error:
            _raise_http(error.code)
        except (TimeoutError, socket.timeout, HTTPException, URLError, OSError) as error:
            raise TransientCameraError("camera_https.transport_failure") from error
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise PermanentCameraError("camera_https.response_too_large")
        try:
            value = json.loads(raw.decode("utf-8"), parse_constant=_reject_json_constant)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
            raise PermanentCameraError("camera_https.invalid_json") from error
        if not isinstance(value, Mapping):
            raise PermanentCameraError("camera_https.invalid_envelope")
        return dict(value)


def _parse_demand(document: Mapping[str, object]) -> CameraDemand:
    if frozenset(document) != {"data", "meta"}:
        raise PermanentCameraError("camera_https.invalid_envelope")
    meta = document.get("meta")
    data = document.get("data")
    if (
        not isinstance(meta, Mapping)
        or frozenset(meta) != {"api_version", "request_id"}
        or meta.get("api_version") != "1"
        or not _is_uuid(meta.get("request_id"))
        or not isinstance(data, Mapping)
    ):
        raise PermanentCameraError("camera_https.invalid_envelope")
    active = data.get("active_sessions")
    if type(active) is not int or active < 0 or data.get("transport") != "webrtc-whip":
        raise PermanentCameraError("camera_https.invalid_demand")
    if active == 0:
        if frozenset(data) != {"active_sessions", "transport"}:
            raise PermanentCameraError("camera_https.invalid_idle_demand")
        return CameraDemand(active_sessions=0)
    if frozenset(data) != {
        "active_sessions", "transport", "publish_url", "access_token", "expires_at"
    }:
        raise PermanentCameraError("camera_https.invalid_active_demand")
    try:
        expires_at = _utc_timestamp(data["expires_at"])
        return CameraDemand(
            active_sessions=active,
            transport="webrtc-whip",
            publish_url=data["publish_url"] if isinstance(data["publish_url"], str) else None,
            access_token=data["access_token"] if isinstance(data["access_token"], str) else None,
            expires_at=expires_at,
        )
    except (CameraError, KeyError, TypeError, ValueError) as error:
        raise PermanentCameraError("camera_https.invalid_active_demand") from error


def _read_credential(path: Path, *, require_private: bool) -> str:
    if not path.is_file():
        raise PermanentCameraError("camera_https.credential_file_unavailable")
    if require_private:
        try:
            require_private_file(path)
        except InsecurePermissionsError as error:
            raise PermanentCameraError("camera_https.credential_file_permissions") from error
    try:
        credential = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as error:
        raise PermanentCameraError("camera_https.credential_file_unreadable") from error
    if not credential or len(credential) > 4096 or any(char.isspace() for char in credential):
        raise PermanentCameraError("camera_https.credential_invalid")
    return credential


def _raise_http(status: int) -> None:
    if status in _TRANSIENT_HTTP:
        raise TransientCameraError(f"camera_https.http_{status}")
    if status in {401, 403}:
        raise PermanentCameraError("camera_https.authentication_rejected")
    raise PermanentCameraError(f"camera_https.http_{status}")


def _utc_timestamp(value: object) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("timestamp is not UTC")
    parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    if parsed.utcoffset() is None:
        raise ValueError("timestamp is not aware")
    return parsed


def _is_uuid(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = UUID(value)
    except ValueError:
        return False
    return str(parsed) == value and parsed.variant == RFC_4122 and parsed.version in {1, 2, 3, 4, 5}


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant {value}")
