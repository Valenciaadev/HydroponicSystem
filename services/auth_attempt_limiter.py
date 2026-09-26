"""Bounded in-memory throttling for local Desktop authentication gates."""

from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass
import hashlib
import math
from threading import RLock
import time
from typing import Callable


@dataclass(frozen=True)
class AttemptDecision:
    allowed: bool
    retry_after_seconds: int = 0


@dataclass
class _AttemptState:
    failures: deque[float]
    blocked_until: float = 0.0


class AuthAttemptLimiter:
    """Limit repeated failures without retaining plaintext account identifiers."""

    def __init__(
        self,
        *,
        max_attempts: int = 5,
        window_seconds: int = 300,
        lockout_seconds: int = 900,
        max_identities: int = 256,
        clock: Callable[[], float] = time.monotonic,
    ):
        if min(max_attempts, window_seconds, lockout_seconds, max_identities) <= 0:
            raise ValueError("Auth limiter values must be positive")
        self._max_attempts = max_attempts
        self._window_seconds = window_seconds
        self._lockout_seconds = lockout_seconds
        self._max_identities = max_identities
        self._clock = clock
        self._states: OrderedDict[str, _AttemptState] = OrderedDict()
        self._lock = RLock()

    def check(self, identity: object) -> AttemptDecision:
        now = self._clock()
        key = self._identity_key(identity)
        with self._lock:
            state = self._states.get(key)
            if state is None:
                return AttemptDecision(True)
            self._prune(state, now)
            if state.blocked_until > now:
                self._states.move_to_end(key)
                return AttemptDecision(
                    False,
                    max(1, math.ceil(state.blocked_until - now)),
                )
            if not state.failures:
                self._states.pop(key, None)
            return AttemptDecision(True)

    def record_failure(self, identity: object) -> AttemptDecision:
        now = self._clock()
        key = self._identity_key(identity)
        with self._lock:
            state = self._states.setdefault(key, _AttemptState(deque()))
            self._prune(state, now)
            if state.blocked_until > now:
                self._states.move_to_end(key)
                return AttemptDecision(
                    False,
                    max(1, math.ceil(state.blocked_until - now)),
                )
            state.failures.append(now)
            if len(state.failures) >= self._max_attempts:
                state.failures.clear()
                state.blocked_until = now + self._lockout_seconds
            self._states.move_to_end(key)
            self._evict_if_needed()
            return self.check(identity)

    def record_success(self, identity: object) -> None:
        with self._lock:
            self._states.pop(self._identity_key(identity), None)

    def reset(self) -> None:
        """Clear volatile state; intended for lifecycle cleanup and tests."""
        with self._lock:
            self._states.clear()

    def _prune(self, state: _AttemptState, now: float) -> None:
        cutoff = now - self._window_seconds
        while state.failures and state.failures[0] <= cutoff:
            state.failures.popleft()
        if state.blocked_until <= now:
            state.blocked_until = 0.0

    def _evict_if_needed(self) -> None:
        while len(self._states) > self._max_identities:
            self._states.popitem(last=False)

    @staticmethod
    def _identity_key(identity: object) -> str:
        normalized = str(identity or "").strip().casefold().encode("utf-8")
        return hashlib.sha256(normalized).hexdigest()
