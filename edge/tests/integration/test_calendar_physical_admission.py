"""Prepared calendar admission through the existing simulated physical writer."""
import asyncio
from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch
import unittest
from uuid import uuid4

from hydrobox_edge.application.automation_planner import AutomationPlanner
from hydrobox_edge.application.command_coordinator import CommandCoordinator
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.domain import automation_registration as calendar
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.errors import CommandAuthorityBlocked, CommandHandoffBlocked, StoreError, TransientAdapterError
from . import test_fenced_physical_admission as physical
from .test_automation_feed import rule
from .test_physical_link import eventually


class CalendarPhysicalAdmissionTests(unittest.IsolatedAsyncioTestCase):
    coordinator_for = physical.FencedPhysicalAdmissionTests.coordinator_for
    frames = physical.FencedPhysicalAdmissionTests.frames
    start_writer_blocker = physical.FencedPhysicalAdmissionTests.start_writer_blocker
    intervene = physical.FencedPhysicalAdmissionTests.intervene

    async def asyncSetUp(self):
        await physical.FencedPhysicalAdmissionTests.asyncSetUp(self)
        self.due = self.clock.now_utc().isoformat(timespec="microseconds").replace("+00:00", "Z")
        self.definition = rule()
        self.definition["schedule"] = {"schedule_type": "once", "once_at": self.due, "misfire_grace_seconds": 300}
        self.definition["updated_at"] = self.due
        self.store.replace_automations([self.definition], updated_at=self.due, revision="a" * 64, expected_revision=None)
        self.execution_uuid = occurrence_id(self.definition["rule_uuid"], self.due)
        self.uuid = calendar.command_id(self.execution_uuid)

    async def asyncTearDown(self):
        await physical.FencedPhysicalAdmissionTests.asyncTearDown(self)

    async def submit(self, **kwargs):
        return await self.coordinator.submit_calendar(self.definition, scheduled_for=self.due,
            authority_change_uuid=kwargs.pop("authority_change_uuid", self.initial["change_uuid"]), **kwargs)

    def record(self):
        return self.store.command_record(self.uuid)

    def commands(self):
        return [f for f in self.frames() if f.fields.get("command_uuid") == self.uuid]

    def assert_not_admitted(self):
        self.assertIsNone(self.record())
        self.assertIsNone(self.store.automation_cursor(self.definition["rule_uuid"]))
        self.assertIsNone(self.store.automation_occurrence(self.execution_uuid))
        self.assertEqual(self.commands(), [])

    def assert_policy_skipped(self, reason):
        self.assertIsNone(self.record())
        self.assertEqual(self.commands(), [])
        self.assertIsNone(self.store.automation_cursor(self.definition['rule_uuid']).next_due_at)
        self.assertEqual(self.store.automation_policy_skip(self.execution_uuid)['reason'], reason)
        self.assertIsNone(self.store.local_command_registration(self.uuid))

    async def queue(self):
        blocker = await self.start_writer_blocker()
        queued = asyncio.create_task(self.submit())
        await eventually(lambda: self.link._pending_sends == 2)
        return blocker, queued

    async def release(self, tasks):
        self.serial.release_commands.set()
        return await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), 2)

    async def test_cursor_occurrence_intent_outbox_and_attempt_commit_before_first_byte(self):
        send = self.serial.send
        async def inspect(wire):
            if physical.decode_frame(wire).message_type == "COMMAND":
                record = self.record()
                self.assertEqual(record["origin"], "automation")
                self.assertIsNotNone(self.store.automation_occurrence(self.execution_uuid))
                self.assertIsNone(self.store.automation_cursor(self.definition["rule_uuid"]).next_due_at)
                self.assertIsNotNone(self.store.local_command_registration(self.uuid))
                self.assertEqual(self.store.command_attempt_count(self.uuid), 1)
                self.assertEqual(record["payload"]["local_registration"]["authority_change_uuid"], self.initial["change_uuid"])
            await send(wire)
        with patch.object(self.serial, "send", side_effect=inspect):
            result = await self.submit()
        self.assertEqual((result.status, result.sent), ("received", True))
        self.assertEqual(len(self.commands()), 1)
        self.assertIsNone(self.store.reported_state("fan"))
        self.assertIsNone(self.store.local_command_registration(self.uuid)["receipt"])

    async def test_duplicates_and_restart_only_query_original_even_after_intervention(self):
        await self.submit()
        self.intervene()
        self.store.close()
        self.store.open()
        result = await self.submit()
        self.assertFalse(result.sent)
        self.assertEqual(len(self.commands()), 1)
        self.assertEqual(len(self.frames("QUERY")), 1)
        self.assertEqual(self.store.command_attempt_count(self.uuid), 1)
        await self.coordinator.recover_pending()
        self.assertEqual(len(self.commands()), 1)

    async def test_new_physical_session_keeps_original_evidence_without_query_or_command(self):
        await self.submit()
        original = self.record()
        session = PhysicalSession(str(uuid4()), clock=self.clock, codec=self.session.codec, session_id_factory=lambda: str(uuid4()))
        coordinator = CommandCoordinator(serial=self.link, store=self.store, session=session,
                                         site_key=physical.SITE, device_key=physical.DEVICE)
        result = await coordinator.recover_pending()
        self.assertEqual([(r.command_uuid, r.sent) for r in result], [(self.uuid, False)])
        self.assertEqual(self.record(), original)
        self.assertEqual(self.frames("QUERY"), [])
        self.assertEqual(len(self.commands()), 1)

    async def test_manual_authority_change_while_waiting_leaves_no_admission(self):
        tasks = await self.queue()
        self.intervene()
        results = await self.release(tasks)
        self.assertIsInstance(results[-1], CommandAuthorityBlocked)
        CalendarPhysicalAdmissionTests.assert_policy_skipped(self, 'local_priority')

    async def test_edit_while_waiting_leaves_no_admission_and_does_not_reset_cursor(self):
        tasks = await self.queue()
        changed = deepcopy(self.definition)
        changed["version"] = 2
        changed["action"]["target_state"] = 0
        self.store.replace_automations([changed], updated_at=self.due, revision="b" * 64, expected_revision="a" * 64)
        results = await self.release(tasks)
        self.assertIsInstance(results[-1], CommandAuthorityBlocked)
        self.assert_not_admitted()

    async def test_manual_hold_suppresses_calendar_without_borrowing_authority(self):
        now = self.clock.now_utc()
        with self.store.transaction():
            self.store.record_external_hold("fan", str(uuid4()),
                hold_until=(now + timedelta(seconds=300)).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                updated_at=now.isoformat(timespec="milliseconds").replace("+00:00", "Z"))
        with self.assertRaises(CommandAuthorityBlocked):
            await self.submit()
        CalendarPhysicalAdmissionTests.assert_policy_skipped(self, 'external_hold')

    async def test_each_persistence_boundary_rolls_back_cursor_reservation_and_attempt(self):
        for method in ("record_automation_occurrence", "save_automation_cursor", "register_command", "enqueue_outbox", "append_journal"):
            original = getattr(self.store, method)
            def fail(*args, **kwargs):
                result = original(*args, **kwargs)
                if method != "append_journal" or args[0] == "command.dispatch_attempt":
                    raise StoreError("injected after " + method)
                return result
            with self.subTest(method=method), patch.object(self.store, method, side_effect=fail):
                with self.assertRaises(StoreError):
                    await self.submit()
            self.assert_not_admitted()
            self.assertIsNone(self.store.local_command_registration(self.uuid))
            self.assertEqual(self.store.command_attempt_count(self.uuid), 0)
        await self.submit()
        self.assertEqual(len(self.commands()), 1)

    async def test_wait_reduces_remaining_ttl_and_never_renews_original_deadline(self):
        tasks = await self.queue()
        self.clock.advance_ms(150)
        results = await self.release(tasks)
        self.assertTrue(results[-1].sent)
        payload = self.record()["payload"]
        self.assertEqual(payload["automation_admission"]["requested_ttl_ms"], 5000)
        self.assertEqual(payload["local_registration"]["ttl_ms"], 5000 - self.session.uncertainty_ms - 150)
        self.assertEqual(payload["ttl_ms"], 5000 - self.session.uncertainty_ms - 150)
        self.assertEqual(len(self.commands()), 1)

    async def test_commit_consuming_deadline_keeps_attempt_but_only_query_afterwards(self):
        append = self.store.append_journal
        def consume(*args, **kwargs):
            result = append(*args, **kwargs)
            if args[0] == "command.dispatch_attempt":
                self.clock.advance_ms(150)
            return result
        with patch.object(self.store, "append_journal", side_effect=consume), self.assertRaises(TransientAdapterError):
            await self.submit(ttl_ms=200)
        self.assertEqual(self.commands(), [])
        self.assertEqual(self.store.command_attempt_count(self.uuid), 1)
        self.assertIsNotNone(self.store.automation_occurrence(self.execution_uuid))
        await self.coordinator.recover_pending()
        self.assertEqual(self.commands(), [])
        self.assertEqual(len(self.frames("QUERY")), 1)

    async def test_candidate_instant_cannot_skip_the_actual_next_occurrence(self):
        future = (self.clock.now_utc() + timedelta(days=1)).isoformat(timespec="microseconds").replace("+00:00", "Z")
        with self.assertRaises(CommandHandoffBlocked):
            await self.coordinator.submit_calendar(self.definition, scheduled_for=future,
                                                   authority_change_uuid=self.initial["change_uuid"])
        self.assert_not_admitted()

    async def test_metadata_reservation_without_admission_cannot_be_promoted_or_recovered(self):
        import hashlib
        from hydrobox_edge.domain.sync_v1 import canonical_json
        with self.store.transaction():
            AutomationPlanner(store=self.store).plan_in_transaction(self.definition["rule_uuid"], now=self.clock.now_utc())
            registration = {"schema": calendar.SCHEMA, "device_key": physical.DEVICE,
                "command_uuid": self.uuid, "actuator_key": "fan", "command_key": "set_state", "target_state": 1,
                "admitted_at": self.due, "ttl_ms": 4900,
                "physical_session": {"boot_id": self.session.boot_id, "edge_session": self.session.edge_session,
                                     "uptime_ms": self.session.current_uptime_ms()},
                "actor": {"kind": "automation", "rule_uuid": self.definition["rule_uuid"], "rule_version": 1,
                          "execution_uuid": self.execution_uuid, "scheduled_for": self.due,
                          "definition_hash": hashlib.sha256(canonical_json(self.definition).encode("ascii")).hexdigest()},
                "authority_change_uuid": self.initial["change_uuid"]}
            payload = {"request": {"command_uuid": self.uuid, "operation": "set_state", "actuator_key": "fan", "state": 1},
                       "local_registration": registration, "local_intent_hash": calendar.intent_hash(registration),
                       "local_site_key": physical.SITE}
            self.store.register_command(self.uuid, payload, origin="automation", actuator_key="fan")
        with self.assertRaises(StoreError):
            await self.submit()
        self.assertEqual(await self.coordinator.recover_pending(), [])
        self.assertEqual(self.commands(), [])
        self.assertEqual(self.frames("QUERY"), [])

    async def test_missing_attempt_proof_fails_before_query_without_replaying_command(self):
        await self.submit()
        self.store._execute("DELETE FROM journal WHERE aggregate_id=? AND event_type='command.dispatch_attempt'", (self.uuid,))
        with self.assertRaises(StoreError):
            await self.coordinator.recover_pending()
        self.assertEqual(len(self.commands()), 1)
        self.assertEqual(self.frames("QUERY"), [])

    async def test_duplicate_cannot_change_requested_ttl_or_original_authority(self):
        await self.submit()
        with self.assertRaises(CommandHandoffBlocked):
            await self.submit(ttl_ms=4000)
        with self.assertRaises(CommandHandoffBlocked):
            await self.submit(authority_change_uuid=str(uuid4()))
        self.assertEqual(len(self.commands()), 1)
        self.assertEqual(self.frames("QUERY"), [])

    async def test_unprotected_writer_and_unknown_generation_never_admit(self):
        from types import SimpleNamespace
        unguarded = self.coordinator_for(serial=SimpleNamespace())
        with self.assertRaises(CommandHandoffBlocked):
            await unguarded.submit_calendar(self.definition, scheduled_for=self.due,
                                            authority_change_uuid=self.initial["change_uuid"])
        with self.assertRaises(CommandAuthorityBlocked):
            await self.submit(authority_change_uuid=str(uuid4()))
        self.assert_not_admitted()

    async def test_resolved_duration_conflict_blocks_late_state_before_first_byte(self):
        timed = []
        for seconds in (30, 60):
            definition = deepcopy(self.definition)
            definition['rule_uuid'] = str(uuid4())
            definition['action'] = dict(action_key='run_for', actuator_key='fan', duration_seconds=seconds)
            timed.append(definition)
        self.store.replace_automations(timed, updated_at=self.due, revision='b' * 64, expected_revision='a' * 64)
        conflict = AutomationPlanner(store=self.store).resolve_duration_conflict(
            site_key=physical.SITE, device_key=physical.DEVICE, actuator_key='fan',
            scheduled_for=self.due, now=self.clock.now_utc())
        self.assertIsNotNone(conflict)
        off = deepcopy(self.definition)
        off['rule_uuid'] = str(uuid4())
        off['action'] = dict(action_key='set_state', actuator_key='fan', target_state=0)
        self.store.replace_automations([*timed, off], updated_at=self.due,
            revision='c' * 64, expected_revision='b' * 64)
        before = len(self.frames('COMMAND'))
        with self.assertRaises(CommandAuthorityBlocked):
            await self.coordinator.submit_calendar(off, scheduled_for=self.due,
                authority_change_uuid=self.initial['change_uuid'])
        self.assertEqual(len(self.frames('COMMAND')), before)
        self.assertIsNone(self.store.automation_occurrence(occurrence_id(off['rule_uuid'], self.due)))
        self.assertIsNone(self.store.automation_cursor(off['rule_uuid']))
        self.assertEqual(self.store.automation_duration_conflict(site_key=physical.SITE,
            device_key=physical.DEVICE, actuator_key='fan', scheduled_for=self.due), conflict)

    async def test_run_for_is_not_silently_converted_to_reversible_calendar_state(self):
        definition = deepcopy(self.definition)
        definition["action"] = {"action_key": "run_for", "actuator_key": "water_pump", "duration_seconds": 10}
        with self.assertRaises(CommandHandoffBlocked):
            await self.coordinator.submit_calendar(definition, scheduled_for=self.due,
                                                   authority_change_uuid=self.initial["change_uuid"])
        self.assert_not_admitted()
