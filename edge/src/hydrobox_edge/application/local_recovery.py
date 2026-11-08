"""Owner-local read-only recovery service, independent of its IPC adapter.

The transport must authenticate OS peers and supply a unique, server-owned
channel object. A client must never choose that object. Credential installation
is a trusted owner operation, NOT an exposed password-reset endpoint.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import timedelta
from functools import partial
import hashlib
import secrets
from uuid import UUID, uuid4

from ..domain.errors import StoreError
from ..domain.local_recovery import (
    ABSOLUTE_MS, COOLDOWN_MS, IDLE_MS, MAX_FAILURES, MAX_SESSIONS, WINDOW_SECONDS,
    RecoveryBusy, RecoveryConflict, RecoveryCredential, RecoveryDenied, RecoveryError, RecoveryGrant,
    RecoveryGuard, RecoveryPrincipal, RecoveryThrottled, RecoveryUnavailable,
    RecoveryProvisionReceipt, parse_utc, password_bytes, utc_text,
)
from ..ports.clock import Clock
from ..ports.local_recovery import RecoveryHasher, RecoveryStore


@dataclass
class _Attempt:
    channel: object
    active: bool = True
    session_key: str | None = field(default=None, repr=False)


@dataclass
class _Session:
    principal: RecoveryPrincipal
    generation: str
    channel: object = field(repr=False)
    created_ms: int
    last_ms: int


@dataclass(frozen=True)
class _CameraReadReference:
    owner: object = field(repr=False)
    session_key: str = field(repr=False)
    channel: object = field(repr=False)


@dataclass(frozen=True)
class _CameraReadBudget:
    principal: RecoveryPrincipal
    remaining_ms: int
    expires_at_ms: int


class LocalRecoveryAccess:
    def __init__(self, *, store: RecoveryStore, clock: Clock, hasher: RecoveryHasher):
        self._store, self._clock = store, clock
        self._hasher = hasher
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="local-recovery")
        self._pending: asyncio.Task | None = None
        self._attempt: _Attempt | None = None
        self._sessions: dict[str, _Session] = {}
        self._cooldown: tuple[str, str, int] | None = None
        self._closed = False

    def _state(self):
        try:
            state = self._store.recovery_state()
        except (StoreError, ValueError, TypeError):
            raise RecoveryUnavailable() from None
        if state is None:
            raise RecoveryUnavailable()
        return state

    def install_credential_for_owner(self, credential: RecoveryCredential) -> None:
        """Trusted composition/admin call only; OS authorization is NOT implemented here."""
        if self._closed:
            raise RecoveryUnavailable()
        try:
            with self._store.transaction():
                self._replace_credential(credential)
        except (StoreError, ValueError, TypeError):
            raise RecoveryUnavailable() from None
        self._sessions.clear()
        self._cooldown = None

    def _replace_credential(self, credential: RecoveryCredential) -> None:
        # Caller owns the transaction and clears sessions only AFTER commit.
        self._store.replace_recovery_credential(credential, changed_at=utc_text(self._clock.now_utc()))
        self._audit("rotated", credential)

    def _provision_state(self, expected_generation: str | None) -> RecoveryCredential | None:
        try:
            state = self._store.recovery_state()
        except (StoreError, ValueError, TypeError):
            raise RecoveryUnavailable() from None
        current = state[0] if state is not None else None
        if (current.generation if current else None) != expected_generation:
            raise RecoveryConflict()
        return current

    def provision_generation_for_owner(self) -> str | None:
        """Non-secret status, only for an OS-authorized administrative adapter."""
        if self._closed:
            raise RecoveryUnavailable()
        try:
            state = self._store.recovery_state()
            return state[0].generation if state is not None else None
        except (StoreError, ValueError, TypeError):
            raise RecoveryUnavailable() from None

    async def provision_for_owner(
        self, password: str, *, expected_generation: str | None,
    ) -> RecoveryProvisionReceipt:
        """Trusted owner ONLY; the future adapter must authorize the OS admin.

        No exposed RPC/CLI. Cancellation of the requester does not abort an
        admitted operation; shutdown still drains it before closing the store.
        """
        if self._closed:
            raise RecoveryUnavailable()
        if self._pending is not None and not self._pending.done():
            raise RecoveryBusy()
        password_bytes(password)  # bounded validation before any admission/hash
        if expected_generation is not None:
            try:
                if not isinstance(expected_generation, str) or str(UUID(expected_generation)) != expected_generation:
                    raise ValueError
            except (ValueError, TypeError, AttributeError):
                raise ValueError("invalid expected recovery generation") from None
        operation_uuid = str(uuid4())
        try:
            with self._store.transaction():
                previous = self._provision_state(expected_generation)
                self._store.append_journal("local.recovery.provision.started",
                    {"operation_uuid": operation_uuid, "expected_generation": expected_generation},
                    aggregate_id=previous.principal_uuid if previous else operation_uuid)
        except (StoreError, ValueError, TypeError):
            raise RecoveryUnavailable() from None
        task = asyncio.create_task(self._provision(password, previous, operation_uuid))
        self._pending, self._attempt = task, None
        task.add_done_callback(self._consume_result)
        return await asyncio.shield(task)

    async def _provision(self, password, previous, operation_uuid) -> RecoveryProvisionReceipt:
        try:
            credential = await asyncio.get_running_loop().run_in_executor(
                self._executor, partial(self._hasher.create, password,
                    principal_uuid=previous.principal_uuid if previous else None))
        except Exception:
            raise RecoveryUnavailable() from None
        if self._closed:
            raise RecoveryUnavailable()
        if not isinstance(credential, RecoveryCredential):
            raise RecoveryUnavailable()
        receipt = RecoveryProvisionReceipt(credential.principal_uuid, credential.generation, operation_uuid)
        try:
            with self._store.transaction():
                self._provision_state(previous.generation if previous else None)
                self._replace_credential(credential)
                self._store.append_journal("local.recovery.provision.completed",
                    {"operation_uuid": operation_uuid, "principal_uuid": receipt.principal_uuid,
                     "generation": receipt.generation}, aggregate_id=receipt.principal_uuid)
        except (StoreError, ValueError, TypeError):
            raise RecoveryUnavailable() from None
        self._sessions.clear()
        self._cooldown = None
        return receipt

    def _audit(self, outcome: str, credential: RecoveryCredential) -> None:
        self._store.append_journal(
            "local.recovery." + outcome,
            {"principal_uuid": credential.principal_uuid, "generation": credential.generation},
            aggregate_id=credential.principal_uuid,
        )

    def _check_cooldown(self, credential: RecoveryCredential, guard: RecoveryGuard) -> None:
        if guard.blocked_until is None:
            return
        key = (credential.generation, guard.blocked_until)
        now_ms = self._clock.monotonic_ms()
        if self._cooldown is None or self._cooldown[:2] != key:
            remaining = int((parse_utc(guard.blocked_until) - self._clock.now_utc()).total_seconds() * 1000)
            self._cooldown = (*key, now_ms + min(COOLDOWN_MS, max(0, remaining)))
        remaining = self._cooldown[2] - now_ms
        if remaining > 0:
            raise RecoveryThrottled(remaining)

    async def login(self, password: str, *, channel: object) -> RecoveryGrant:
        if self._closed or channel is None:
            raise RecoveryUnavailable()
        if self._pending is not None and not self._pending.done():
            raise RecoveryBusy()
        credential, guard = self._state()
        self._check_cooldown(credential, guard)
        self._prune_sessions()
        if len(self._sessions) >= MAX_SESSIONS:
            raise RecoveryBusy()
        now = self._clock.now_utc()
        # Reserve BEFORE hashing: disconnect/crash must not erase a failed attempt.
        failures = tuple(
            stamp for stamp in guard.failures
            if (now - parse_utc(stamp)).total_seconds() < WINDOW_SECONDS
        )[-(MAX_FAILURES - 1):] + (utc_text(now),)
        blocked = utc_text(now + timedelta(milliseconds=COOLDOWN_MS)) if len(failures) >= MAX_FAILURES else None
        reserved = RecoveryGuard(failures, blocked)
        try:
            with self._store.transaction():
                self._store.save_recovery_guard(credential.generation, reserved)
                self._audit("started", credential)
        except (StoreError, ValueError, TypeError):
            raise RecoveryUnavailable() from None
        if blocked is not None:
            self._cooldown = (credential.generation, blocked, self._clock.monotonic_ms() + COOLDOWN_MS)
        attempt = _Attempt(channel)
        self._attempt = attempt
        task = asyncio.create_task(self._verify(password, credential, attempt))
        self._pending = task
        task.add_done_callback(self._consume_result)
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            attempt.active = False
            if attempt.session_key is not None:
                self._sessions.pop(attempt.session_key, None)
            raise

    def _consume_result(self, task: asyncio.Task) -> None:
        if not task.cancelled():
            task.exception()  # consume a detached caller's error, without logging secrets
        if self._pending is task:
            self._pending = None
            self._attempt = None

    async def _verify(self, password: str, credential: RecoveryCredential, attempt: _Attempt) -> RecoveryGrant:
        try:
            valid = await asyncio.get_running_loop().run_in_executor(
                self._executor, self._hasher.verify, password, credential,
            )
        except Exception:
            # KDF/provider failures are unavailable, never an invalid-password fallback.
            raise RecoveryUnavailable() from None
        current, _ = self._state()
        if current.generation != credential.generation or self._closed or not attempt.active:
            raise RecoveryDenied()
        if valid is not True:
            try:
                with self._store.transaction():
                    self._audit("denied", credential)
            except StoreError:
                raise RecoveryUnavailable() from None
            raise RecoveryDenied()
        token = secrets.token_hex(32)
        principal = RecoveryPrincipal(credential.principal_uuid)
        now_ms = self._clock.monotonic_ms()
        try:
            with self._store.transaction():
                self._store.save_recovery_guard(credential.generation, RecoveryGuard())
                self._audit("authenticated", credential)
        except StoreError:
            raise RecoveryUnavailable() from None
        self._cooldown = None
        attempt.session_key = self._token_key(token)
        self._sessions[attempt.session_key] = _Session(
            principal, credential.generation, attempt.channel, now_ms, now_ms,
        )
        return RecoveryGrant(principal, token)

    @staticmethod
    def _token_key(token: str) -> str:
        if (not isinstance(token, str) or len(token) != 64
                or any(char not in "0123456789abcdef" for char in token)):
            raise RecoveryDenied()
        return hashlib.sha256(token.encode("ascii")).hexdigest()

    def _prune_sessions(self) -> None:
        now_ms = self._clock.monotonic_ms()
        for key, session in tuple(self._sessions.items()):
            if (now_ms < session.last_ms or now_ms < session.created_ms
                    or now_ms - session.created_ms >= ABSOLUTE_MS
                    or now_ms - session.last_ms >= IDLE_MS):
                del self._sessions[key]

    def authorize_read(self, token: str, *, channel: object) -> RecoveryPrincipal:
        if self._closed:
            raise RecoveryDenied()
        self._prune_sessions()
        key = self._token_key(token)
        return self._authorize_session_key(key, channel=channel)

    def _authorize_session_key(self, key, *, channel):
        session = self._sessions.get(key)
        if session is None or session.channel is not channel:
            raise RecoveryDenied()
        credential, _ = self._state()
        if credential.generation != session.generation:
            del self._sessions[key]
            raise RecoveryDenied()
        session.last_ms = self._clock.monotonic_ms()
        return session.principal

    def camera_reference_for_owner(self, token: str, *, channel: object) -> object:
        """Opaque owner-only read reference; never a wire DTO or control token."""
        self.authorize_read(token, channel=channel)
        return _CameraReadReference(self, self._token_key(token), channel)

    def authorize_camera_reference_for_owner(self, reference: object):
        """Revalidate the ORIGINAL session/channel and cap a future media lease.

        Only Core owns the reference; no human bearer/password crosses into the
        camera process. Reading is activity, not renewal of the absolute limit.
        """
        if (self._closed or type(reference) is not _CameraReadReference
                or reference.owner is not self):
            raise RecoveryDenied()
        self._prune_sessions()
        principal = self._authorize_session_key(reference.session_key, channel=reference.channel)
        session = self._sessions[reference.session_key]
        remaining = ABSOLUTE_MS - (self._clock.monotonic_ms() - session.created_ms)
        # A slow credential-state query can itself cross the absolute boundary.
        if remaining <= 0:
            del self._sessions[reference.session_key]
            raise RecoveryDenied()
        return _CameraReadBudget(principal, remaining, session.created_ms + ABSOLUTE_MS)

    def authorize_command_for_owner(self, token: str, *, channel: object) -> dict[str, str]:
        """Internal admission proof; does not widen the read-only IPC grant.

        The command owner must call this again at its physical write boundary.
        Neither the actor nor credential generation comes from a client DTO.
        """
        principal = self.authorize_read(token, channel=channel)
        session = self._sessions[self._token_key(token)]
        return {"kind": "local_recovery", "principal_uuid": principal.principal_uuid,
                "generation": session.generation}

    def close_channel(self, channel: object) -> None:
        if self._attempt is not None and self._attempt.channel is channel:
            self._attempt.active = False
        for key, session in tuple(self._sessions.items()):
            if session.channel is channel:
                del self._sessions[key]

    async def aclose(self) -> None:
        self._closed = True
        self._sessions.clear()
        if self._attempt is not None:
            self._attempt.active = False
        try:
            if self._pending is not None:
                try:
                    await asyncio.shield(self._pending)
                except RecoveryError:
                    pass
        finally:
            self._executor.shutdown(wait=False)
