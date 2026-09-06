"""Flush durable outbox items only after the message bus confirms publish."""

from __future__ import annotations

import json

from ..ports.event_store import EventStore
from ..ports.message_bus import MessageBus


class SyncCoordinator:
    def __init__(self, *, store: EventStore, message_bus: MessageBus):
        self._store = store
        self._message_bus = message_bus

    async def flush_once(self, *, limit: int = 100) -> int:
        sent = 0
        for item in self._store.pending_outbox(limit):
            payload = json.dumps(item["payload"], separators=(",", ":"), sort_keys=True).encode("ascii")
            await self._message_bus.publish(
                str(item["topic"]), payload, idempotency_key=str(item["idempotency_key"])
            )
            self._store.mark_outbox_sent(int(item["id"]))
            sent += 1
        return sent
