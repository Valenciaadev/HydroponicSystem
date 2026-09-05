"""Deterministic adapters used by DEV and tests only."""

from .clock import FakeClock, SystemClock

__all__ = ["FakeClock", "SystemClock"]
