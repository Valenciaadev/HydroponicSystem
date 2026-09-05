"""Bounded exponential backoff with injectable jitter."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class ExponentialBackoff:
    initial_ms: int
    maximum_ms: int
    jitter_ratio: float
    random_unit: Callable[[], float]
    _attempt: int = 0

    def next_delay_ms(self) -> int:
        base = min(self.maximum_ms, self.initial_ms * (2 ** min(self._attempt, 31)))
        self._attempt += 1
        unit = min(1.0, max(0.0, self.random_unit()))
        multiplier = 1.0 + self.jitter_ratio * ((unit * 2.0) - 1.0)
        return min(self.maximum_ms, max(0, round(base * multiplier)))

    def reset(self) -> None:
        self._attempt = 0
