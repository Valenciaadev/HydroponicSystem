"""Central HTTPS API boundary with idempotent batches."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class SmartRulePage:
    items: Sequence[Mapping[str, Any]]
    next_cursor: str | None
    revision: str
    not_modified: bool = False


@dataclass(frozen=True)
class AutomationPage:
    items: Sequence[Mapping[str, Any]]
    next_cursor: str | None
    revision: str
    not_modified: bool = False


class CentralApi(Protocol):
    async def connect(self) -> None: ...

    async def wait_until_disconnected(self) -> None: ...

    async def sync_batch(self, items: Sequence[Mapping[str, Any]]) -> Sequence[str]: ...

    async def ingest_events(
        self, batch: Mapping[str, Any]
    ) -> Sequence[Mapping[str, Any]]: ...

    async def register_local_command(
        self, registration: Mapping[str, Any], *, site_key: str
    ) -> Mapping[str, Any]: ...

    async def register_control_authority(self, change: Mapping[str, Any]) -> Mapping[str, Any]: ...

    async def fetch_commands(self, cursor: str | None) -> tuple[Sequence[Mapping[str, Any]], str | None]: ...

    async def fetch_smart_rules(
        self, cursor: str | None, revision: str | None
    ) -> SmartRulePage: ...

    async def fetch_automations(
        self, cursor: str | None, revision: str | None
    ) -> AutomationPage: ...

    async def close(self) -> None: ...
