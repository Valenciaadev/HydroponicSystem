"""Read-only, short-lived UTC gate for optional telemetry housekeeping only."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import subprocess
import sys

from ..ports.clock import Clock


class SystemdRetentionTimeGate:
    """Never alters Clock, NTP, crop scheduling or physical authorization.

    A successful query is not a permanent lease across clock steps or restarts.
    Missing systemd, desynchronization and query failures simply retain payloads.
    """

    def __init__(self, clock: Clock):
        self._clock = clock
        self._previous = None
        self._checked = None
        self._lock = asyncio.Lock()

    @staticmethod
    def _query() -> bool:
        if sys.platform != 'linux':
            return False
        try:
            result = subprocess.run(
                ['/usr/bin/timedatectl', '--no-pager', 'show',
                 '--property=NTP', '--property=NTPSynchronized'],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=0.5, check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
        if result.returncode != 0 or len(result.stdout) > 128:
            return False
        # Closed shape also rejects duplicate/missing properties and diagnostics.
        return sorted(result.stdout.splitlines()) == [b'NTP=yes', b'NTPSynchronized=yes']

    def _sample(self):
        now, monotonic, epoch = (self._clock.now_utc(), self._clock.monotonic_ms(),
                                 self._clock.monotonic_epoch())
        if (not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None
                or type(monotonic) is not int or monotonic < 0
                or not isinstance(epoch, str) or not epoch):
            return None
        return now.astimezone(timezone.utc), monotonic, epoch

    @staticmethod
    def _continuous(first, second):
        if first is None or second is None or first[2] != second[2]:
            return False
        elapsed = (second[1] - first[1]) / 1000.0
        return elapsed >= 0 and abs((second[0] - first[0]).total_seconds() - elapsed) <= 2

    async def probe(self) -> bool:
        async with self._lock:
            self._checked = None
            before = self._sample()
            task = asyncio.create_task(asyncio.to_thread(self._query))
            cancelled = False
            # subprocess.run kills/reaps its child on timeout. Drain its bounded
            # native operation even if shutdown cancels this caller repeatedly.
            while not task.done():
                try:
                    await asyncio.shield(task)
                except asyncio.CancelledError:
                    cancelled = True
            synchronized = task.result()
            if cancelled:
                raise asyncio.CancelledError
            after = self._sample()
            continuous = (self._continuous(before, after)
                          and (self._previous is None or self._continuous(self._previous, after)))
            self._previous = after if synchronized else None
            if synchronized and continuous:
                self._checked = after
                return True
            return False

    def current_utc(self) -> datetime | None:
        now = self._sample()
        if (self._checked is None or not self._continuous(self._checked, now)
                or not 0 <= now[1] - self._checked[1] <= 1000):
            self._checked = None
            return None
        # Retain the two-second clock-comparison tolerance at the 30-day boundary.
        return now[0] - timedelta(seconds=2)
