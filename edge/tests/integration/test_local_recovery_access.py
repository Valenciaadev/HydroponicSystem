import asyncio
from datetime import timedelta
import hashlib
import hmac
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.simulation.clock import FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.local_recovery import LocalRecoveryAccess
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.domain.local_recovery import (
    ABSOLUTE_MS, COOLDOWN_MS, IDLE_MS, RecoveryBusy, RecoveryDenied,
    RecoveryThrottled, RecoveryUnavailable, password_bytes,
)
from tests.unit.test_local_recovery import PASSWORD, credential


class SyntheticHasher:
    def __init__(self):
        self.calls = 0
        self.thread_ids = []
        self.started = threading.Event()
        self.release = threading.Event()
        self.release.set()
        self.fail = False

    def verify(self, password, record):
        self.calls += 1
        self.thread_ids.append(threading.get_ident())
        self.started.set()
        if not self.release.wait(5):
            raise RuntimeError("test worker was not released")
        if self.fail:
            raise RuntimeError("synthetic-provider-secret")
        try:
            value = hashlib.sha256(password_bytes(password) + record.salt).digest()
        except ValueError:
            return False
        return hmac.compare_digest(value, record.verifier)


class LocalRecoveryAccessTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.clock = FakeClock()
        self.hasher = SyntheticHasher()
        self.access = LocalRecoveryAccess(store=self.store, clock=self.clock, hasher=self.hasher)
        self.record = credential()
        self.access.install_credential_for_owner(self.record)
        self.channel = object()

    async def asyncTearDown(self):
        self.hasher.release.set()
        await self.access.aclose()
        self.store.close()
        self.directory.cleanup()

    async def login(self, password=PASSWORD, channel=None):
        return await self.access.login(password, channel=self.channel if channel is None else channel)

    async def blocked_login(self):
        self.hasher.release.clear()
        task = asyncio.create_task(self.login())
        self.assertTrue(await asyncio.to_thread(self.hasher.started.wait, 3))
        return task

    async def test_login_has_read_only_scopes_no_secret_audit_or_outbox(self):
        grant = await self.login()
        self.assertEqual(len(grant.token), 64)
        self.assertEqual(grant.principal.scopes, ("sensors.read", "actuators.state.read"))
        self.assertEqual(self.access.authorize_read(grant.token, channel=self.channel), grant.principal)
        self.assertNotIn(grant.token, repr(grant))
        self.assertNotEqual(self.hasher.thread_ids[0], threading.get_ident())
        events = list(self.store.journal_events())
        self.assertEqual(events[-1]["event_type"], "local.recovery.authenticated")
        for private in (PASSWORD, grant.token, self.record.salt.decode(), self.record.verifier.hex()):
            self.assertNotIn(private, str(events))
        self.assertEqual(list(self.store.pending_outbox(10)), [])

    async def test_fifth_bad_password_throttles_exactly_30s_then_success_resets(self):
        for _ in range(5):
            with self.assertRaises(RecoveryDenied):
                await self.login(PASSWORD + "wrong")
        for advance, remaining in ((0, 30000), (29999, 1)):
            self.clock.advance_ms(advance)
            with self.assertRaises(RecoveryThrottled) as raised:
                await self.login()
            self.assertEqual(raised.exception.retry_after_ms, remaining)
        self.clock.advance_ms(1)
        await self.login()
        self.assertEqual(self.store.recovery_state()[1].failures, ())
        self.assertEqual(self.hasher.calls, 6)

    async def test_window_excludes_failures_exactly_five_minutes_old(self):
        for _ in range(4):
            with self.assertRaises(RecoveryDenied):
                await self.login(PASSWORD + "wrong")
        self.clock.advance_ms(300000)
        with self.assertRaises(RecoveryDenied):
            await self.login(PASSWORD + "wrong")
        self.assertEqual(len(self.store.recovery_state()[1].failures), 1)
        await self.login()

    async def test_cooldown_survives_restart_and_utc_rollback_without_permanent_lockout(self):
        for _ in range(5):
            with self.assertRaises(RecoveryDenied):
                await self.login(PASSWORD + "wrong")
        await self.access.aclose()
        self.store.close()
        self.store.open()
        self.clock._now -= timedelta(days=1)
        self.access = LocalRecoveryAccess(store=self.store, clock=self.clock, hasher=self.hasher)
        with self.assertRaises(RecoveryThrottled) as raised:
            await self.login()
        self.assertEqual(raised.exception.retry_after_ms, COOLDOWN_MS)
        self.clock._now -= timedelta(days=10)
        self.clock.advance_ms(COOLDOWN_MS)
        await self.login()

    async def test_idle_timeout_is_exact_and_bad_peer_does_not_keep_session_alive(self):
        grant = await self.login()
        self.clock.advance_ms(IDLE_MS - 1)
        with self.assertRaises(RecoveryDenied):
            self.access.authorize_read(grant.token, channel=object())
        self.clock.advance_ms(1)
        with self.assertRaises(RecoveryDenied):
            self.access.authorize_read(grant.token, channel=self.channel)

    async def test_automatic_reads_renew_idle_not_absolute_lifetime(self):
        grant = await self.login()
        elapsed = 0
        while elapsed + IDLE_MS - 1 < ABSOLUTE_MS:
            self.clock.advance_ms(IDLE_MS - 1)
            elapsed += IDLE_MS - 1
            self.access.authorize_read(grant.token, channel=self.channel)
        self.clock.advance_ms(ABSOLUTE_MS - elapsed)
        with self.assertRaises(RecoveryDenied):
            self.access.authorize_read(grant.token, channel=self.channel)

    async def test_utc_jump_does_not_expire_or_extend_monotonic_session(self):
        grant = await self.login()
        self.clock._now += timedelta(days=365)
        self.access.authorize_read(grant.token, channel=self.channel)
        self.clock._now -= timedelta(days=730)
        self.clock.advance_ms(IDLE_MS)
        with self.assertRaises(RecoveryDenied):
            self.access.authorize_read(grant.token, channel=self.channel)

    async def test_close_one_channel_keeps_other_viewer_and_restart_invalidates_tokens(self):
        first = await self.login()
        other = object()
        second = await self.login(channel=other)
        self.access.close_channel(self.channel)
        with self.assertRaises(RecoveryDenied):
            self.access.authorize_read(first.token, channel=self.channel)
        self.access.authorize_read(second.token, channel=other)
        await self.access.aclose()
        self.access = LocalRecoveryAccess(store=self.store, clock=self.clock, hasher=self.hasher)
        with self.assertRaises(RecoveryDenied):
            self.access.authorize_read(second.token, channel=other)

    async def test_capacity_is_bounded_without_evicting_existing_readers(self):
        grants = [await self.login(channel=object()) for _ in range(4)]
        with self.assertRaises(RecoveryBusy):
            await self.login()
        self.assertEqual(len(self.access._sessions), 4)
        self.assertEqual(len({grant.token for grant in grants}), 4)

    async def test_cancelled_caller_keeps_hash_slot_until_done_and_never_admits_session(self):
        task = await self.blocked_login()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        with self.assertRaises(RecoveryBusy):
            await self.login()
        internal = self.access._pending
        self.hasher.release.set()
        with self.assertRaises(RecoveryDenied):
            await internal
        self.assertEqual(self.access._sessions, {})
        self.assertEqual(len(self.store.recovery_state()[1].failures), 1)
        await self.login()

    async def test_cancel_at_delivery_discards_only_new_grant_not_another_viewer(self):
        other = object()
        existing = await self.login(channel=other)

        async def cancel_after_completion(task):
            await task
            raise asyncio.CancelledError()

        with patch("hydrobox_edge.application.local_recovery.asyncio.shield",
                   side_effect=cancel_after_completion):
            with self.assertRaises(asyncio.CancelledError):
                await self.login()
        self.assertEqual(len(self.access._sessions), 1)
        self.access.authorize_read(existing.token, channel=other)

    async def test_pending_hash_does_not_block_existing_read_or_event_loop(self):
        grant = await self.login()
        self.hasher.started.clear()
        task = await self.blocked_login()
        for _ in range(10):
            await asyncio.sleep(0)
            self.access.authorize_read(grant.token, channel=self.channel)
        self.assertFalse(task.done())
        self.hasher.release.set()
        await task

    async def test_rotation_while_hashing_and_channel_close_prevent_stale_grants(self):
        task = await self.blocked_login()
        self.access.install_credential_for_owner(credential(PASSWORD + "rotated"))
        self.hasher.release.set()
        with self.assertRaises(RecoveryDenied):
            await task
        self.hasher.started.clear()
        task = await self.blocked_login()
        self.access.close_channel(self.channel)
        self.hasher.release.set()
        with self.assertRaises(RecoveryDenied):
            await task
        self.assertEqual(self.access._sessions, {})

    async def test_close_drains_started_hash_without_grant_or_more_admissions(self):
        task = await self.blocked_login()
        closing = asyncio.create_task(self.access.aclose())
        await asyncio.sleep(0)
        self.assertFalse(closing.done())
        with self.assertRaises(RecoveryUnavailable):
            await self.login()
        self.hasher.release.set()
        await closing
        with self.assertRaises(RecoveryDenied):
            await task
        self.assertEqual(self.access._sessions, {})

    async def test_audit_failure_before_hash_rolls_back_attempt_and_does_not_derive(self):
        with patch.object(self.store, "append_journal", side_effect=StoreError("disk full")):
            with self.assertRaises(RecoveryUnavailable):
                await self.login()
        self.assertEqual(self.hasher.calls, 0)
        self.assertEqual(self.store.recovery_state()[1].failures, ())

    async def test_success_audit_failure_does_not_issue_session_or_clear_reserved_attempt(self):
        original = self.store.append_journal

        def fail_success(kind, *args, **kwargs):
            if kind.endswith("authenticated"):
                raise StoreError("disk full")
            return original(kind, *args, **kwargs)

        with patch.object(self.store, "append_journal", side_effect=fail_success):
            with self.assertRaises(RecoveryUnavailable):
                await self.login()
        self.assertEqual(self.access._sessions, {})
        self.assertEqual(len(self.store.recovery_state()[1].failures), 1)

    async def test_failed_rotation_preserves_active_session_and_credential(self):
        grant = await self.login()
        with patch.object(self.store, "append_journal", side_effect=StoreError("disk full")):
            with self.assertRaises(RecoveryUnavailable):
                self.access.install_credential_for_owner(credential(PASSWORD + "rotated"))
        self.assertEqual(self.store.recovery_state()[0], self.record)
        self.access.authorize_read(grant.token, channel=self.channel)

    async def test_provider_failure_is_unavailable_without_fallback_or_secret_leak(self):
        self.hasher.fail = True
        with self.assertRaises(RecoveryUnavailable) as raised:
            await self.login()
        self.assertNotIn("synthetic-provider-secret", str(raised.exception))
        self.assertEqual(self.hasher.calls, 1)
        self.assertEqual(self.access._sessions, {})
        self.assertEqual(len(self.store.recovery_state()[1].failures), 1)

    async def test_unprovisioned_store_never_creates_default_account(self):
        await self.access.aclose()
        self.store._execute("DELETE FROM local_recovery")
        self.access = LocalRecoveryAccess(store=self.store, clock=self.clock, hasher=self.hasher)
        with self.assertRaises(RecoveryUnavailable):
            await self.login()
        self.assertIsNone(self.store.recovery_state())
        self.assertEqual(self.hasher.calls, 0)

    async def test_corrupt_or_unavailable_store_denies_login_and_live_read_without_fallback(self):
        grant = await self.login()
        with patch.object(self.store, "recovery_state", side_effect=StoreError("unavailable")):
            with self.assertRaises(RecoveryUnavailable):
                await self.login()
            with self.assertRaises(RecoveryUnavailable):
                self.access.authorize_read(grant.token, channel=self.channel)
        self.store._execute("UPDATE local_recovery SET failures_json='{}'")
        with self.assertRaises(RecoveryUnavailable):
            await self.login()
        self.assertEqual(self.hasher.calls, 1)
