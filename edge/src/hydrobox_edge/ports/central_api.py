"""Central HTTPS API boundary with idempotent batches."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol


class CentralApi(Protocol):
    async def connect(self) -> None: ...

    async def wait_until_disconnected(self) -> None: ...

    async def sync_batch(self, items: Sequence[Mapping[str, Any]]) -> Sequence[str]: ...

    async def ingest_events(
        self, batch: Mapping[str, Any]
    ) -> Sequence[Mapping[str, Any]]: ...

    async def fetch_commands(self, cursor: str | None) -> tuple[Sequence[Mapping[str, Any]], str | None]: ...

    async def close(self) -> None: ...
