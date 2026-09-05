"""Injectable wall and monotonic clocks."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    def now_utc(self) -> datetime: ...

    def monotonic_ms(self) -> int: ...

    async def sleep(self, seconds: float) -> None: ...
