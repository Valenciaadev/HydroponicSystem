"""Stable runtime error categories that adapters can translate into."""


class EdgeError(Exception):
    """Base class for expected Edge failures."""


class ConfigurationError(EdgeError, ValueError):
    """Configuration is missing, contradictory, or unsafe."""


class StoreError(EdgeError):
    """Durable local state is unavailable or inconsistent."""


class AdapterError(EdgeError):
    """Base class for transport failures."""


class TransientAdapterError(AdapterError):
    """A bounded retry may recover the adapter."""


class PermanentAdapterError(AdapterError):
    """Auth, policy, or configuration requires intervention."""


class ProtocolViolation(AdapterError):
    """An external frame or payload violates its accepted contract."""
