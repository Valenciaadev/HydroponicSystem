"""Validated values shared by camera control and media adapters."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from urllib.parse import urlparse


class CameraLifecycleState(str, Enum):
    DISABLED = "disabled"
    UNAVAILABLE = "unavailable"
    STARTING = "starting"
    READY = "ready"
    DEGRADED = "degraded"
    STOPPING = "stopping"


class CameraError(RuntimeError):
    """Base error whose message must not contain media credentials."""


class CameraConfigurationError(CameraError):
    pass


class TransientCameraError(CameraError):
    pass


class PermanentCameraError(CameraError):
    pass


@dataclass(frozen=True)
class CameraDemand:
    active_sessions: int
    publish_url: str | None = None
    access_token: str | None = None
    expires_at: datetime | None = None
    transport: str = "webrtc-whip"

    def __post_init__(self) -> None:
        if self.active_sessions < 0:
            raise CameraConfigurationError("active_sessions cannot be negative")
        if self.active_sessions == 0:
            if any((self.publish_url, self.access_token, self.expires_at)):
                raise CameraConfigurationError("idle demand cannot contain a publish grant")
            return
        if self.transport != "webrtc-whip":
            raise CameraConfigurationError("unsupported camera publish transport")
        parsed = urlparse(self.publish_url or "")
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise CameraConfigurationError("publish_url must be an HTTPS URL")
        if not self.access_token or len(self.access_token) < 16:
            raise CameraConfigurationError("publish grant is missing")
        if self.expires_at is None or self.expires_at.tzinfo is None:
            raise CameraConfigurationError("publish grant expiry must be timezone-aware")

    def is_active_at(self, now: datetime) -> bool:
        return (
            self.active_sessions > 0
            and self.expires_at is not None
            and now < self.expires_at
        )

    def same_grant(self, other: "CameraDemand | None") -> bool:
        if other is None:
            return False
        return (
            self.publish_url == other.publish_url
            and self.access_token == other.access_token
            and self.expires_at == other.expires_at
            and self.transport == other.transport
        )


@dataclass(frozen=True)
class EncodedFrame:
    sequence: int
    captured_at: datetime
    payload: bytes
    content_type: str = "video/h264"

    def __post_init__(self) -> None:
        if self.sequence < 0:
            raise ValueError("frame sequence cannot be negative")
        if self.captured_at.tzinfo is None:
            raise ValueError("frame timestamp must be timezone-aware")
        if not self.payload:
            raise ValueError("frame payload cannot be empty")
        if self.content_type not in {"video/h264", "video/vp8"}:
            raise ValueError("unsupported encoded frame type")
