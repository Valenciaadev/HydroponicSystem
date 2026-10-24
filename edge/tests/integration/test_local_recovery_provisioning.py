import asyncio
from dataclasses import asdict
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from uuid import uuid4

from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.local_recovery import LocalRecoveryAccess
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.domain.local_read_protocol import InvalidLocalRequest, decode_request
from hydrobox_edge.domain.local_recovery import (
    RecoveryBusy, RecoveryConflict, RecoveryDenied, RecoveryGuard, RecoveryUnavailable, utc_text,
)
from tests.integration.test_local_recovery_access import SyntheticHasher
from tests.unit.test_local_recovery import PASSWORD, credential


class SyntheticProvisionHasher(SyntheticHasher):
    def __init__(self):
        super().__init__()
        self.created = 0

    def create(self, password, *, principal_uuid=None):
        self.created += 1
        self.thread_ids.append(threading.get_ident())
        self.started.set()
        if not self.release.wait(5):
            raise RuntimeError("test worker was not released")
        if self.fail:
            raise RuntimeError("private-provider-detail")
        return credential(password, principal=principal_uuid or str(uuid4()))


class RecoveryProvisioningTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.clock = FakeClock()
        self.hasher = SyntheticProvisionHasher()
        self.access = LocalRecoveryAccess(store=self.store, clock=self.clock, hasher=self.hasher)
        self.tasks = []

    async def asyncTearDown(self):
        self.hasher.release.set()
        await self.access.aclose()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        self.store.close()
        self.directory.cleanup()

    async def provision(self, expected=None):
        return await self.access.provision_for_owner(PASSWORD, expected_generation=expected)

    def install(self):
        record = credential()
        self.access.install_credential_for_owner(record)
        return record

    async def blocked_provision(self, expected=None):
        self.hasher.release.clear()
        self.hasher.started.clear()
        task = asyncio.create_task(self.provision(expected))
        self.tasks.append(task)
        self.assertTrue(await asyncio.to_thread(self.hasher.started.wait, 3))
        return task

    async def test_first_install_returns_only_safe_receipt_and_survives_reopen(self):
        self.assertIsNone(self.store.recovery_state())
        receipt = await self.provision()
        record = self.store.recovery_state()[0]
        self.assertEqual(set(asdict(receipt)), {"principal_uuid", "generation", "operation_uuid"})
        self.assertEqual((receipt.principal_uuid, receipt.generation), (record.principal_uuid, record.generation))
        events = list(self.store.journal_events())
        self.assertEqual([e["event_type"] for e in events], [
            "local.recovery.provision.started", "local.recovery.rotated", "local.recovery.provision.completed"])
        for private in (PASSWORD, record.salt.decode(), record.verifier.hex()):
            self.assertNotIn(private, str(events) + repr(receipt))
        self.assertEqual(list(self.store.pending_outbox(10)), [])
        self.assertEqual(list(self.store.pending_commands(10)), [])
        self.store.close()
        self.store.open()
        self.assertEqual(self.store.recovery_state()[0], record)
        await self.access.login(PASSWORD, channel=object())

    async def test_rotation_preserves_principal_resets_guard_and_revokes_local_sessions_after_commit(self):
        before = self.install()
        channel = object()
        grant = await self.access.login(PASSWORD, channel=channel)
        with self.store.transaction():
            self.store.save_recovery_guard(before.generation, RecoveryGuard((utc_text(self.clock.now_utc()),)))
        receipt = await self.provision(before.generation)
        self.assertEqual(receipt.principal_uuid, before.principal_uuid)
        self.assertNotEqual(receipt.generation, before.generation)
        self.assertEqual(self.store.recovery_state()[1], RecoveryGuard())
        with self.assertRaises(RecoveryDenied):
            self.access.authorize_read(grant.token, channel=channel)
        self.assertEqual(list(self.store.pending_commands(10)), [])

    async def test_wrong_generation_or_second_initial_install_never_derives_or_admits(self):
        record = self.install()
        count = len(list(self.store.journal_events()))
        for expected in (None, str(uuid4())):
            with self.assertRaises(RecoveryConflict):
                await self.provision(expected)
        self.assertEqual(self.hasher.created, 0)
        self.assertEqual(len(list(self.store.journal_events())), count)
        self.assertEqual(self.store.recovery_state()[0], record)

    async def test_invalid_password_or_generation_rejects_before_admission(self):
        for password, expected in (("short", None), (PASSWORD, "bad-generation"),
                                   (PASSWORD, True), (PASSWORD, 5)):
            with self.assertRaises(ValueError):
                await self.access.provision_for_owner(password, expected_generation=expected)
        self.assertEqual(list(self.store.journal_events()), [])
        self.assertEqual(self.hasher.created, 0)

    async def test_shared_slot_rejects_login_and_other_provision_without_blocking_existing_read(self):
        record = self.install()
        channel = object()
        grant = await self.access.login(PASSWORD, channel=channel)
        task = await self.blocked_provision(record.generation)
        for _ in range(5):
            await asyncio.sleep(0)
            self.access.authorize_read(grant.token, channel=channel)
            self.assertEqual(self.store._transaction_depth, 0)
        with self.assertRaises(RecoveryBusy):
            await self.access.login(PASSWORD, channel=object())
        with self.assertRaises(RecoveryBusy):
            await self.provision(record.generation)
        self.assertNotEqual(self.hasher.thread_ids[-1], threading.get_ident())
        self.assertEqual(self.hasher.created, 1)
        self.assertFalse(task.done())
        self.hasher.release.set()
        await task

    async def test_pending_login_uses_same_slot_and_cannot_queue_provision(self):
        record = self.install()
        self.hasher.release.clear()
        task = asyncio.create_task(self.access.login(PASSWORD, channel=object()))
        self.tasks.append(task)
        self.assertTrue(await asyncio.to_thread(self.hasher.started.wait, 3))
        with self.assertRaises(RecoveryBusy):
            await self.provision(record.generation)
        self.assertEqual(self.hasher.created, 0)
        self.hasher.release.set()
        await task

    async def test_cancelled_requester_does_not_free_slot_or_abort_admitted_change(self):
        record = self.install()
        task = await self.blocked_provision(record.generation)
        internal = self.access._pending
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        with self.assertRaises(RecoveryBusy):
            await self.provision(record.generation)
        self.hasher.release.set()
        receipt = await internal
        self.assertEqual(receipt.generation, self.store.recovery_state()[0].generation)
        with self.assertRaises(RecoveryConflict):
            await self.provision(record.generation)  # no replay after lost receipt

    async def test_owner_shutdown_drains_derivation_without_late_commit(self):
        record = self.install()
        task = await self.blocked_provision(record.generation)
        closing = asyncio.create_task(self.access.aclose())
        self.tasks.append(closing)
        await asyncio.sleep(0)
        self.assertFalse(closing.done())
        self.store.integrity_check()
        with self.assertRaises(RecoveryUnavailable):
            await self.provision(record.generation)
        self.hasher.release.set()
        await closing
        with self.assertRaises(RecoveryUnavailable):
            await task
        self.assertEqual(self.store.recovery_state()[0], record)

    async def test_failed_admission_audit_never_hashes_or_creates_account(self):
        with patch.object(self.store, "append_journal", side_effect=StoreError("private-disk-detail")):
            with self.assertRaises(RecoveryUnavailable) as caught:
                await self.provision()
        self.assertNotIn("private-disk", str(caught.exception))
        self.assertEqual(self.hasher.created, 0)
        self.assertIsNone(self.store.recovery_state())

    async def test_completion_audit_failure_rolls_back_rotation_and_keeps_existing_session(self):
        record = self.install()
        channel = object()
        grant = await self.access.login(PASSWORD, channel=channel)
        with self.store.transaction():
            self.store.save_recovery_guard(record.generation, RecoveryGuard((utc_text(self.clock.now_utc()),)))
        before = self.store.recovery_state()
        original = self.store.append_journal
        def fail_completion(kind, *args, **kwargs):
            if kind.endswith("provision.completed"):
                raise StoreError("private-completion-error")
            return original(kind, *args, **kwargs)
        with patch.object(self.store, "append_journal", side_effect=fail_completion):
            with self.assertRaises(RecoveryUnavailable):
                await self.provision(record.generation)
        self.assertEqual(self.store.recovery_state(), before)
        self.access.authorize_read(grant.token, channel=channel)
        self.assertEqual([e["event_type"] for e in self.store.journal_events()].count("local.recovery.rotated"), 1)

    async def test_first_install_completion_failure_rolls_back_to_unprovisioned(self):
        original = self.store.append_journal
        def fail_completion(kind, *args, **kwargs):
            if kind.endswith("provision.completed"):
                raise StoreError("synthetic failure")
            return original(kind, *args, **kwargs)
        with patch.object(self.store, "append_journal", side_effect=fail_completion):
            with self.assertRaises(RecoveryUnavailable):
                await self.provision()
        self.assertIsNone(self.store.recovery_state())
        self.assertEqual([e["event_type"] for e in self.store.journal_events()], ["local.recovery.provision.started"])

    async def test_provider_failure_does_not_leak_details_or_lose_credential_or_slot(self):
        record = self.install()
        self.hasher.fail = True
        with self.assertRaises(RecoveryUnavailable) as caught:
            await self.provision(record.generation)
        self.assertNotIn("private-provider", str(caught.exception))
        self.assertEqual(self.store.recovery_state()[0], record)
        self.hasher.fail = False
        await self.provision(record.generation)

    async def test_generation_change_during_hash_prevents_stale_rotation(self):
        record = self.install()
        task = await self.blocked_provision(record.generation)
        replacement = credential(PASSWORD + "another-owner-rotation")
        self.access.install_credential_for_owner(replacement)
        self.hasher.release.set()
        with self.assertRaises(RecoveryConflict):
            await task
        self.assertEqual(self.store.recovery_state()[0], replacement)

    async def test_initial_install_race_preserves_credential_installed_by_owner(self):
        task = await self.blocked_provision()
        record = self.install()
        self.hasher.release.set()
        with self.assertRaises(RecoveryConflict):
            await task
        self.assertEqual(self.store.recovery_state()[0], record)

    async def test_invalid_provider_result_cannot_change_principal_or_reuse_generation(self):
        record = self.install()
        for result in (None, record, credential(principal=str(uuid4()))):
            with patch.object(self.hasher, "create", return_value=result):
                with self.assertRaises(RecoveryUnavailable):
                    await self.provision(record.generation)
            self.assertEqual(self.store.recovery_state()[0], record)

    async def test_corrupt_state_is_not_silently_reset_or_repaired(self):
        record = self.install()
        self.store._execute("UPDATE local_recovery SET failures_json='{}'")
        with self.assertRaises(RecoveryUnavailable):
            await self.provision(record.generation)
        self.assertEqual(self.hasher.created, 0)

    async def test_read_protocol_still_rejects_provision_and_reset_operations(self):
        for operation in ("provision", "rotate", "reset", "admin.status"):
            wire = (json.dumps({"v": 1, "id": "synthetic", "op": operation, "password": PASSWORD}) + "\n").encode()
            with self.assertRaises(InvalidLocalRequest):
                decode_request(wire)
