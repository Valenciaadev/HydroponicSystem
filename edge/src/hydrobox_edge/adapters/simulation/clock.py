"""Clock implementations with no hardware or network side effects."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import time
from pathlib import Path
from uuid import UUID, uuid4


class SystemClock:
    def __init__(self):
        self._epoch = "process:" + str(uuid4())
        try:
            boot = Path('/proc/sys/kernel/random/boot_id').read_text(encoding='ascii').strip()
            if str(UUID(boot)) == boot:
                self._epoch = "boot:" + boot
        except (OSError, ValueError, UnicodeError):
            pass

    def monotonic_epoch(self) -> str:
        return self._epoch

    def now_utc(self) -> datetime:
        return datetime.now(timezone.utc)

    def monotonic_ms(self) -> int:
        return int(time.monotonic() * 1000)

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)


class FakeClock:
    def __init__(self, initial: datetime | None = None, *, epoch: str = "fake-boot"):
        self._now = initial or datetime(2026, 1, 1, tzinfo=timezone.utc)
        if self._now.tzinfo is None:
            raise ValueError("initial time must be timezone-aware")
        self._monotonic_ms = 0
        self._epoch = epoch
        self.sleep_calls: list[float] = []

    def now_utc(self) -> datetime:
        return self._now

    def monotonic_ms(self) -> int:
        return self._monotonic_ms

    def monotonic_epoch(self) -> str:
        return self._epoch

    async def sleep(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("sleep cannot be negative")
        self.sleep_calls.append(seconds)
        self.advance_ms(round(seconds * 1000))
        await asyncio.sleep(0)

    def advance_ms(self, milliseconds: int) -> None:
        if milliseconds < 0:
            raise ValueError("time cannot move backwards")
        self._monotonic_ms += milliseconds
        self._now += timedelta(milliseconds=milliseconds)
