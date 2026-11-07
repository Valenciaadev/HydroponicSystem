"""Download a full calendar snapshot before replacing the durable local copy."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone

from ..domain.automations import REVISION_KEY, validate_definition, validate_revision
from ..domain.errors import RemoteProtocolViolation, validate_remote_value, StoreError
from ..ports.central_api import CentralApi
from ..ports.clock import Clock
from ..ports.event_store import EventStore


def _receipt_time() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class AutomationPullResult:
    received: int
    revision: str
    changed: bool


class AutomationFeedCoordinator:
    def __init__(self, *, store: EventStore, central_api: CentralApi, clock: Clock | None = None):
        self._store = store
        self._central_api = central_api
        self._clock = clock
        self._pull_lock = asyncio.Lock()

    async def pull_once(self, *, now: datetime | None = None) -> AutomationPullResult:
        if now is not None and (not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None):
            raise ValueError("Automation feed clock must be timezone-aware")
        async with self._pull_lock:
            known_revision = self._store.metadata(REVISION_KEY)
            if known_revision is not None:
                validate_revision(known_revision)
            cursor = None
            snapshot_revision = None
            definitions = []
            last_uuid = ""
            cursors = set()
            for page_number in range(100):
                page = await self._central_api.fetch_automations(
                    cursor, known_revision if page_number == 0 else None
                )
                validate_remote_value(validate_revision, page.revision)
                items = list(page.items)
                if type(page.not_modified) is not bool:
                    raise RemoteProtocolViolation("invalid Automation not-modified flag")
                if page.not_modified:
                    if (page_number != 0 or known_revision is None or page.revision != known_revision
                            or items or page.next_cursor is not None):
                        raise RemoteProtocolViolation("invalid Automation not-modified response")
                    if self._store.metadata(REVISION_KEY) != known_revision:
                        raise StoreError("Automation snapshot changed during download")
                    return AutomationPullResult(0, known_revision, False)
                if snapshot_revision is None:
                    snapshot_revision = page.revision
                elif snapshot_revision != page.revision:
                    raise RemoteProtocolViolation("Automation snapshot revision changed during pagination")
                if len(items) > 100 or (not items and page.next_cursor is not None):
                    raise RemoteProtocolViolation("invalid Automation page size or empty continuation")
                for item in items:
                    definition = validate_remote_value(validate_definition, item)
                    if definition["rule_uuid"] <= last_uuid:
                        raise RemoteProtocolViolation("Automation snapshot order or identity is invalid")
                    last_uuid = definition["rule_uuid"]
                    definitions.append(definition)
                if page.next_cursor is None:
                    # Receipt is after the complete download, not before waiting
                    # on HTTP or the pull lock. Preserve the microsecond boundary.
                    clock = now if now is not None else self._clock.now_utc() if self._clock is not None else _receipt_time()
                    if not isinstance(clock, datetime) or clock.tzinfo is None or clock.utcoffset() is None:
                        raise ValueError('Automation receipt clock must be timezone-aware')
                    changed = self._store.replace_automations(
                        definitions,
                        updated_at=clock.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z"),
                        revision=snapshot_revision,
                        expected_revision=known_revision,
                    )
                    return AutomationPullResult(len(definitions), snapshot_revision, changed)
                if (type(page.next_cursor) is not str or not 1 <= len(page.next_cursor) <= 512
                        or page.next_cursor in cursors):
                    raise RemoteProtocolViolation("Automation snapshot cursor is invalid or repeated")
                cursors.add(page.next_cursor)
                cursor = page.next_cursor
            raise RemoteProtocolViolation("Automation snapshot exceeds the page limit")
