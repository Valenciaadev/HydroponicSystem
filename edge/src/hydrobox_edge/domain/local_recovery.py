"""Fixed local recovery credential and policy; never a central API identity."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import UUID

from .errors import EdgeError

PROFILE = "scrypt-64m-v1"
ABSOLUTE_MS = 8 * 60 * 60 * 1000
IDLE_MS = 30 * 60 * 1000
WINDOW_SECONDS = 5 * 60
COOLDOWN_MS = 30_000
MAX_FAILURES = 5
MAX_SESSIONS = 4


class RecoveryError(EdgeError):
    pass


class RecoveryDenied(RecoveryError):
    def __init__(self):
        super().__init__("local recovery authentication denied")


class RecoveryUnavailable(RecoveryError):
    def __init__(self):
        super().__init__("local recovery is unavailable")


class RecoveryBusy(RecoveryError):
    def __init__(self):
        super().__init__("local recovery verifier is busy")


class RecoveryConflict(RecoveryError):
    def __init__(self):
        super().__init__("local recovery credential generation changed")


class RecoveryThrottled(RecoveryError):
    def __init__(self, retry_after_ms: int):
        self.retry_after_ms = retry_after_ms
        super().__init__("wait before another local recovery attempt")


def utc_text(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("recovery time must be timezone aware")
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_utc(value: str) -> datetime:
    try:
        if (not isinstance(value, str) or not value.endswith("Z") or len(value) > 32
                or "T" not in value):
            raise ValueError
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
        if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError("invalid recovery timestamp") from None
    return parsed


def password_bytes(password: str) -> bytes:
    if not isinstance(password, str) or not 15 <= len(password) <= 128:
        raise ValueError("invalid recovery password length")
    try:
        encoded = password.encode("utf-8")
    except UnicodeError:
        raise ValueError("invalid recovery password encoding") from None
    if len(encoded) > 512:
        raise ValueError("invalid recovery password length")
    return encoded


@dataclass(frozen=True)
class RecoveryCredential:
    principal_uuid: str
    generation: str
    salt: bytes = field(repr=False)
    verifier: bytes = field(repr=False)
    profile: str = PROFILE

    def __post_init__(self):
        for value in (self.principal_uuid, self.generation):
            try:
                if not isinstance(value, str) or str(UUID(value)) != value:
                    raise ValueError
            except (ValueError, TypeError, AttributeError):
                raise ValueError("invalid recovery identity") from None
        if (self.profile != PROFILE or type(self.salt) is not bytes or len(self.salt) != 16
                or type(self.verifier) is not bytes or len(self.verifier) != 32):
            raise ValueError("invalid recovery credential format")


@dataclass(frozen=True)
class RecoveryGuard:
    failures: tuple[str, ...] = ()
    blocked_until: str | None = None

    def __post_init__(self):
        if type(self.failures) is not tuple or len(self.failures) > MAX_FAILURES:
            raise ValueError("invalid recovery attempt state")
        for value in self.failures:
            parse_utc(value)
        if self.blocked_until is not None:
            parse_utc(self.blocked_until)


@dataclass(frozen=True)
class RecoveryPrincipal:
    principal_uuid: str
    scopes: tuple[str, ...] = field(
        default=("sensors.read", "actuators.state.read"), init=False,
    )


@dataclass(frozen=True)
class RecoveryGrant:
    principal: RecoveryPrincipal
    token: str = field(repr=False)


@dataclass(frozen=True)
class RecoveryProvisionReceipt:
    principal_uuid: str
    generation: str
    operation_uuid: str
