"""Download and atomically install the authoritative Smart Rule snapshot."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone

from ..domain.errors import RemoteProtocolViolation, validate_remote_value
from ..domain.smart_rules import SmartRuleDefinition
from ..ports.central_api import CentralApi
from ..ports.event_store import EventStore


_REVISION_KEY = "sync.smart_rules.revision.v1"
_MAX_PAGES = 100
_MAX_RULES = 10_000


@dataclass(frozen=True)
class SmartRulePullResult:
    received: int
    revision: str
    changed: bool


class SmartRuleFeedCoordinator:
    def __init__(self, *, store: EventStore, central_api: CentralApi):
        self._store = store
        self._central_api = central_api
        self._pull_lock = asyncio.Lock()

    async def pull_once(self, *, now: datetime | None = None) -> SmartRulePullResult:
        clock = now or datetime.now(timezone.utc)
        if clock.tzinfo is None or clock.utcoffset() is None:
            raise ValueError("Smart Rule feed clock must be timezone-aware")
        async with self._pull_lock:
            known_revision = self._store.metadata(_REVISION_KEY)
            cursor: str | None = None
            snapshot_revision: str | None = None
            definitions: list[dict[str, object]] = []
            seen: set[str] = set()

            for page_number in range(_MAX_PAGES):
                page = await self._central_api.fetch_smart_rules(
                    cursor, known_revision if page_number == 0 else None
                )
                if page.not_modified:
                    if page_number != 0 or cursor is not None or known_revision is None:
                        raise RemoteProtocolViolation("invalid Smart Rule not-modified response")
                    return SmartRulePullResult(0, known_revision, False)
                if snapshot_revision is None:
                    snapshot_revision = page.revision
                elif page.revision != snapshot_revision:
                    raise RemoteProtocolViolation("Smart Rule snapshot revision changed during pagination")

                items = list(page.items)
                if len(items) > 100:
                    raise RemoteProtocolViolation("Smart Rule page exceeds the accepted limit")
                if not items and page.next_cursor is not None:
                    raise RemoteProtocolViolation("empty Smart Rule page cannot continue")
                if items and page.next_cursor == cursor:
                    raise RemoteProtocolViolation("Smart Rule page cursor did not advance")
                for item in items:
                    rule = validate_remote_value(SmartRuleDefinition.from_mapping, item)
                    if not rule.is_enabled:
                        raise RemoteProtocolViolation("Smart Rule feed contains a disabled rule")
                    if rule.rule_uuid in seen:
                        raise RemoteProtocolViolation("Smart Rule snapshot contains duplicate UUIDs")
                    seen.add(rule.rule_uuid)
                    definitions.append(rule.to_payload())
                if len(definitions) > _MAX_RULES:
                    raise RemoteProtocolViolation("Smart Rule snapshot exceeds the accepted limit")

                if page.next_cursor is None:
                    if snapshot_revision is None:
                        raise RemoteProtocolViolation("Smart Rule snapshot revision is absent")
                    timestamp = clock.isoformat(timespec="milliseconds").replace(
                        "+00:00", "Z"
                    )
                    self._store.replace_smart_rules(
                        definitions,
                        updated_at=timestamp,
                        revision=snapshot_revision,
                    )
                    self._store.append_journal(
                        "smart_rules.snapshot_applied",
                        {
                            "revision": snapshot_revision,
                            "rule_count": len(definitions),
                        },
                    )
                    return SmartRulePullResult(
                        len(definitions), snapshot_revision, snapshot_revision != known_revision
                    )
                cursor = page.next_cursor

            raise RemoteProtocolViolation("Smart Rule snapshot exceeds the page limit")
