"""Durable store boundary used by application coordinators."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager
from typing import Any, Protocol


class EventStore(Protocol):
    def open(self) -> None: ...

    def close(self) -> None: ...

    def integrity_check(self) -> bool: ...

    def transaction(self) -> AbstractContextManager[None]: ...

    def append_journal(
        self, event_type: str, payload: Mapping[str, Any], *, aggregate_id: str | None = None
    ) -> int: ...

    def enqueue_outbox(self, topic: str, payload: Mapping[str, Any], idempotency_key: str) -> int: ...

    def pending_outbox(self, limit: int) -> Iterator[Mapping[str, Any]]: ...
