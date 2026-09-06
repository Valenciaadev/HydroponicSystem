"""Resume bounded outbox batches after explicit central ingestion ACKs."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from ..domain.errors import ProtocolViolation
from ..ports.central_api import CentralApi
from ..ports.event_store import EventStore


@dataclass(frozen=True)
class SyncBatchResult:
    attempted: int
    accepted: int
    deferred: int


class SyncCoordinator:
    def __init__(self, *, store: EventStore, central_api: CentralApi):
        self._store = store
        self._central_api = central_api
        self._flush_lock = asyncio.Lock()

    async def flush_once(self, *, limit: int = 100) -> SyncBatchResult:
        async with self._flush_lock:
            return await self._flush_once(limit)

    async def _flush_once(self, limit: int) -> SyncBatchResult:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("sync batch limit must be between 1 and 1000")
        pending = list(self._store.pending_outbox(limit))
        if not pending:
            return SyncBatchResult(0, 0, 0)
        request = [
            {
                "idempotency_key": str(item["idempotency_key"]),
                "topic": str(item["topic"]),
                "payload": item["payload"],
                "created_at": str(item["created_at"]),
            }
            for item in pending
        ]
        with self._store.transaction():
            self._store.record_outbox_attempts([int(item["id"]) for item in pending])
        response = list(await self._central_api.sync_batch(request))
        requested = {str(item["idempotency_key"]): int(item["id"]) for item in pending}
        if (
            any(not isinstance(key, str) or not key for key in response)
            or len(set(response)) != len(response)
            or any(key not in requested for key in response)
        ):
            raise ProtocolViolation("central sync ACK does not match the submitted batch")
        with self._store.transaction():
            for key in response:
                self._store.mark_outbox_sent(requested[key])
        return SyncBatchResult(len(pending), len(response), len(pending) - len(response))
