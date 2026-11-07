"""Stable runtime error categories that adapters can translate into."""


class EdgeError(Exception):
    """Base class for expected Edge failures."""


class ConfigurationError(EdgeError, ValueError):
    """Configuration is missing, contradictory, or unsafe."""


class StoreError(EdgeError):
    """Durable local state is unavailable or inconsistent."""


class CommandHandoffBlocked(StoreError):
    """A durable command exists but cannot be handed to this physical session."""


class CommandAuthorityBlocked(CommandHandoffBlocked):
    """An unsent legacy/rule intent is excluded by current actuator authority."""


class AuthorityClockUnavailable(EdgeError):
    """Elapsed local authority cannot yet be proven from the current clock."""


class AdapterError(EdgeError):
    """Base class for transport failures."""


class TransientAdapterError(AdapterError):
    """A bounded retry may recover the adapter."""


class PermanentAdapterError(AdapterError):
    """Auth, policy, or configuration requires intervention."""


class AuthenticationError(PermanentAdapterError):
    """Remote credentials or authorization were rejected."""


class ConflictAdapterError(AdapterError):
    """An idempotency key or version maps to contradictory content."""


class RateLimitedError(TransientAdapterError):
    """The remote endpoint requested a bounded retry."""

    def __init__(self, message: str, *, retry_after_seconds: int | None = None):
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class ProtocolViolation(AdapterError):
    """An external frame or payload violates its accepted contract."""


class RemoteProtocolViolation(ProtocolViolation, TransientAdapterError):
    """Reject an invalid remote response and retry without changing local facts."""


def validate_remote_value(validator, *args, **kwargs):
    """Use ONLY after receiving a remote value, never for local state/requests."""
    try:
        return validator(*args, **kwargs)
    except ProtocolViolation as error:
        raise RemoteProtocolViolation('https.remote_response_invalid') from error
