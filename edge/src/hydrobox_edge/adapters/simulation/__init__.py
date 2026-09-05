"""Deterministic adapters used by DEV and tests only."""

from .clock import FakeClock, SystemClock
from .message_bus import FakeMessageBus
from .serial import FakeSerialTransport

__all__ = ["FakeClock", "FakeMessageBus", "FakeSerialTransport", "SystemClock"]
