"""Read ports supplied by the existing Edge owner, never by an IPC client."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from ..domain.local_snapshot import LocalSnapshot


class LocalSnapshotSource(Protocol):
    def snapshot(self) -> LocalSnapshot: ...


class LocalPolicySource(Protocol):
    def local_policy_page(self, collection: str, *, after=None, revision=None) -> Mapping: ...


class PhysicalReadEvidence(Protocol):
    @property
    def ready(self) -> bool: ...

    def telemetry_freshness(self) -> Mapping: ...

    def reported_state_freshness(self) -> Mapping: ...
