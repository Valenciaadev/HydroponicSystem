"""Owner-only boundaries. No socket, peer authentication or provisioning CLI."""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Any, Mapping, Protocol

from ..domain.local_recovery import RecoveryCredential, RecoveryGuard


class RecoveryStore(Protocol):
    def transaction(self) -> AbstractContextManager[None]: ...

    def recovery_state(self) -> tuple[RecoveryCredential, RecoveryGuard] | None: ...

    def replace_recovery_credential(self, credential: RecoveryCredential, *, changed_at: str) -> None: ...

    def save_recovery_guard(self, generation: str, guard: RecoveryGuard) -> None: ...

    def append_journal(
        self, event_type: str, payload: Mapping[str, Any], *, aggregate_id: str | None = None,
    ) -> int: ...


class RecoveryHasher(Protocol):
    def create(self, password: str, *, principal_uuid: str | None = None) -> RecoveryCredential: ...

    def verify(self, password: str, credential: RecoveryCredential) -> bool: ...
