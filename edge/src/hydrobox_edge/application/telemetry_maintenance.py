"""One small owner transaction per due Sync cycle; no extra worker or task."""

from __future__ import annotations

import asyncio
import logging

from .telemetry_retention import retire_telemetry_retention_page
from ..domain.sync_v1 import event_uuid_for


_LOG = logging.getLogger('hydrobox_edge.retention')


class TelemetryRetentionMaintenance:
    def __init__(self, *, store, site_key, device_key, clock, time_gate, run_serialized,
                 interval_ms: int = 10_000, page_size: int = 4):
        if type(interval_ms) is not int or interval_ms < 1000:
            raise ValueError('retention interval must be at least one second')
        if type(page_size) is not int or not 1 <= page_size <= 4:
            raise ValueError('retention maintenance page must be between one and four')
        event_uuid_for(site_key, device_key, 'retention-scope-validation')
        self._store, self._site, self._device = store, site_key, device_key
        self._clock, self._time_gate, self._run_serialized = clock, time_gate, run_serialized
        self._interval_ms, self._page_size = interval_ms, page_size
        self._next_ms = None
        self._cursor = None
        self._clock_blocked = False

    async def tick(self, stop: asyncio.Event) -> None:
        if stop.is_set() or (self._next_ms is not None and self._clock.monotonic_ms() < self._next_ms):
            return
        # Set before probing too: no tight retry loop when clock/systemd is absent.
        self._next_ms = self._clock.monotonic_ms() + self._interval_ms
        if not await self._time_gate.probe():
            self._observe_clock(False)
            return
        if stop.is_set():
            return

        def retire():
            now = self._time_gate.current_utc()
            if stop.is_set() or now is None:
                if now is None:
                    self._observe_clock(False)
                return None
            # No await between clock/pin checks, owner transaction and commit.
            return retire_telemetry_retention_page(self._store, site_key=self._site,
                device_key=self._device, now=now, limit=self._page_size, after=self._cursor)

        result = await self._run_serialized(retire)
        if result is not None:
            self._cursor = result.page.next_after
            self._observe_clock(True)
            if result.samples_removed:
                _LOG.debug({'event': 'retention.telemetry_retired', 'samples': result.samples_removed})

    def _observe_clock(self, available):
        if available and self._clock_blocked:
            _LOG.info({'event': 'retention.clock_recovered'})
        elif not available and not self._clock_blocked:
            _LOG.warning({'event': 'retention.clock_unavailable'})
        self._clock_blocked = not available
