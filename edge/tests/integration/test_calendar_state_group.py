import asyncio
from copy import deepcopy
from unittest.mock import patch
import unittest

from hydrobox_edge.domain import automation_registration as calendar
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.errors import CommandAuthorityBlocked, StoreError
from . import test_calendar_physical_admission as base_module
from .test_automation_feed import rule
from .test_physical_link import eventually


class CalendarStateGroupTests(unittest.IsolatedAsyncioTestCase):
    coordinator_for = base_module.CalendarPhysicalAdmissionTests.coordinator_for
    frames = base_module.CalendarPhysicalAdmissionTests.frames
    start_writer_blocker = base_module.CalendarPhysicalAdmissionTests.start_writer_blocker
    intervene = base_module.CalendarPhysicalAdmissionTests.intervene
    submit = base_module.CalendarPhysicalAdmissionTests.submit
    record = base_module.CalendarPhysicalAdmissionTests.record
    commands = base_module.CalendarPhysicalAdmissionTests.commands
    assert_not_admitted = base_module.CalendarPhysicalAdmissionTests.assert_not_admitted
    queue = base_module.CalendarPhysicalAdmissionTests.queue
    release = base_module.CalendarPhysicalAdmissionTests.release

    async def asyncSetUp(self):
        await base_module.CalendarPhysicalAdmissionTests.asyncSetUp(self)

    async def asyncTearDown(self):
        await base_module.CalendarPhysicalAdmissionTests.asyncTearDown(self)

    def install_off(self, state=0):
        self.off = rule(2)
        self.off["schedule"] = deepcopy(self.definition["schedule"])
        self.off["updated_at"] = self.due
        self.off["action"]["target_state"] = state
        self.store.replace_automations([self.definition, self.off], updated_at=self.due,
                                      revision="b" * 64, expected_revision="a" * 64)
        self.off_execution = occurrence_id(self.off["rule_uuid"], self.due)
        self.off_uuid = calendar.command_id(self.off_execution)

    async def submit_off(self):
        return await self.coordinator.submit_calendar(self.off, scheduled_for=self.due,
                                                     authority_change_uuid=self.initial["change_uuid"])

    async def test_off_admission_atomically_consumes_on_without_fake_command_or_ack(self):
        self.install_off()
        with self.assertRaises(CommandAuthorityBlocked):
            await self.submit()
        self.assert_not_admitted()
        await self.submit_off()
        self.assertIsNone(self.record())
        self.assertIsNone(self.store.local_command_registration(self.uuid))
        self.assertEqual([frame.fields["state"] for frame in self.frames()], ["0"])
        self.assertIsNone(self.store.automation_cursor(self.definition["rule_uuid"]).next_due_at)
        self.assertIsNone(self.store.automation_cursor(self.off["rule_uuid"]).next_due_at)
        omission = self.store.automation_omission(self.execution_uuid)
        self.assertEqual(omission["reason"], "simultaneous_off")
        self.assertEqual(omission["winner_execution_uuid"], self.off_execution)
        self.assertEqual(omission["winner_command_uuid"], self.off_uuid)
        self.assertEqual(self.store.automation_occurrence(self.execution_uuid)["status_key"], "recorded")
        self.assertIsNone(self.store.reported_state("fan"))

    async def test_restart_pause_and_duplicate_never_revive_omitted_on(self):
        self.install_off()
        await self.submit_off()
        original = self.store.automation_omission(self.execution_uuid)
        self.store.replace_automations([self.definition], updated_at=self.due,
                                      revision="c" * 64, expected_revision="b" * 64)
        self.store.close()
        self.store.open()
        with self.assertRaises(CommandAuthorityBlocked):
            await self.submit()
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(self.store.automation_omission(self.execution_uuid), original)
        with self.store.transaction():
            duplicate = self.store.record_automation_omission(self.execution_uuid,
                winner_execution_uuid=self.off_execution, reason="simultaneous_off", decided_at=self.due)
        self.assertEqual(duplicate, original)
        with self.store.transaction(), self.assertRaises(StoreError):
            self.store.record_automation_omission(self.execution_uuid,
                winner_execution_uuid=self.off_execution, reason="redundant_state", decided_at=self.due)

    async def test_same_state_tie_sends_one_command_and_records_other_as_redundant(self):
        self.install_off(state=1)
        with self.assertRaises(CommandAuthorityBlocked):
            await self.submit_off()
        await self.submit()
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(self.store.automation_omission(self.off_execution)["reason"], "redundant_state")
        self.assertIsNone(self.store.command_record(self.off_uuid))

    async def test_new_off_while_on_waits_is_included_in_writer_arbitration(self):
        tasks = await self.queue()
        self.install_off()
        results = await self.release(tasks)
        self.assertIsInstance(results[-1], CommandAuthorityBlocked)
        self.assert_not_admitted()
        await self.submit_off()
        self.assertEqual([frame.fields["state"] for frame in self.frames() if frame.fields.get("command_uuid") == self.off_uuid], ["0"])
        self.assertEqual(self.store.automation_omission(self.execution_uuid)["reason"], "simultaneous_off")

    async def test_failure_at_omission_or_group_commit_rolls_back_whole_batch_before_io(self):
        self.install_off()
        for method in ("record_automation_omission", "append_journal"):
            original = getattr(self.store, method)
            def fail(*args, **kwargs):
                result = original(*args, **kwargs)
                if method != "append_journal" or args[0] == "automations.state_admitted":
                    raise StoreError("after arbitration fixture")
                return result
            with self.subTest(method=method), patch.object(self.store, method, side_effect=fail), self.assertRaises(StoreError):
                await self.submit_off()
            self.assert_not_admitted()
            self.assertIsNone(self.store.command_record(self.off_uuid))
            self.assertIsNone(self.store.automation_cursor(self.off["rule_uuid"]))
            self.assertIsNone(self.store.automation_occurrence(self.off_execution))
            self.assertIsNone(self.store.automation_omission(self.execution_uuid))
            self.assertEqual(list(self.store.journal_events(event_type="automations.state_admitted")), [])
        await self.submit_off()
        self.assertEqual(len(self.frames()), 1)

    async def test_committed_group_does_not_execute_again_after_new_catalog_at_same_instant(self):
        await self.submit()
        self.install_off()
        with self.assertRaises(CommandAuthorityBlocked):
            await self.submit_off()
        self.assertEqual(len(self.frames()), 1)
        self.assertIsNone(self.store.command_record(self.off_uuid))

    async def test_corrupt_group_binding_fails_before_another_write(self):
        import json
        from uuid import uuid4
        self.install_off()
        await self.submit_off()
        group = list(self.store.journal_events(event_type="automations.state_admitted"))[0]
        body = {**group["payload"], "command_uuid": str(uuid4())}
        self.store._execute("UPDATE journal SET payload_json=? WHERE id=?", (json.dumps(body), group["id"]))
        with self.assertRaises(StoreError):
            await self.submit()
        self.assertEqual(len(self.frames()), 1)
