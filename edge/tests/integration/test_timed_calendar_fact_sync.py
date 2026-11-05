"""Timed history on the existing Sync; metadata never admits a physical command."""
from copy import deepcopy
import hashlib
import json
from unittest.mock import MagicMock, patch
import unittest

from hydrobox_edge.application.command_coordinator import CommandCoordinator
from hydrobox_edge.domain import automation_registration as calendar
from hydrobox_edge.domain.automations import occurrence_id
from hydrobox_edge.domain.errors import CommandHandoffBlocked, StoreError
from hydrobox_edge.domain.sync_v1 import canonical_json
from . import test_calendar_command_sync as base
from .test_control_authority_sync import change, SITE, DEVICE
from .test_automation_feed import rule


class TimedCalendarFactSyncTests(unittest.IsolatedAsyncioTestCase):
    register = base.CalendarCommandSyncTests.register
    sync = base.CalendarCommandSyncTests.sync

    async def asyncSetUp(self):
        await base.CalendarCommandSyncTests.asyncSetUp(self)

    async def asyncTearDown(self):
        await base.CalendarCommandSyncTests.asyncTearDown(self)

    def prepare(self):
        definition = rule()
        definition['action'] = {'action_key': 'run_for', 'actuator_key': 'fan', 'duration_seconds': 15}
        fixture = base.ROOT / 'protocol/local-command/v3/golden_registrations.json'
        intent = deepcopy(json.loads(fixture.read_bytes())['valid'][0]['registration'])
        intent.update(duration_ms=15000, admitted_at=base.ADMITTED, authority_change_uuid=change()['change_uuid'])
        intent['actor'].update(rule_uuid=definition['rule_uuid'], rule_version=definition['version'],
            scheduled_for=base.DUE, execution_uuid=occurrence_id(definition['rule_uuid'], base.DUE),
            definition_hash=hashlib.sha256(canonical_json(definition).encode('ascii')).hexdigest())
        intent['command_uuid'] = calendar.command_id(intent['actor']['execution_uuid'])
        payload = {'local_registration': intent, 'local_intent_hash': calendar.timed_intent_hash(intent),
            'local_site_key': SITE, 'request': {'command_uuid': intent['command_uuid'], 'operation': 'run_for',
            'actuator_key': 'fan', 'duration_ms': 15000, 'state': None}}
        self.store.replace_automations([definition], updated_at='2026-11-03T12:00:00.000000Z',
                                      revision='a' * 64, expected_revision=None)
        with self.store.transaction():
            self.store.record_automation_occurrence(definition['rule_uuid'], 1,
                scheduled_for=base.DUE, recorded_at=base.ADMITTED)
            self.store.record_authority_change(change())
        return payload, definition

    async def test_timed_metadata_survives_restart_but_cannot_be_admitted_physically(self):
        payload, definition = self.prepare()
        self.register(payload)
        self.store.close()
        self.store.open()
        identifier = payload['request']['command_uuid']
        self.assertEqual(self.store.command_record(identifier)['payload'], payload)
        self.assertEqual(list(self.store.pending_commands(100)), [])
        self.assertEqual(list(self.store.pending_actuator_commands('fan')), [])
        self.assertEqual(self.store.command_attempt_count(identifier), 0)
        serial, session = MagicMock(spec=[]), MagicMock(spec=[])
        coordinator = CommandCoordinator(serial=serial, session=session, store=self.store, site_key=SITE, device_key=DEVICE)
        with self.assertRaises(CommandHandoffBlocked):
            await coordinator.submit_calendar(definition, scheduled_for=base.DUE,
                                               authority_change_uuid=change()['change_uuid'])
        self.assertEqual(serial.mock_calls, [])
        self.assertEqual(session.mock_calls, [])

    async def test_authority_then_timed_registration_share_existing_queue_and_receipts(self):
        payload, _ = self.prepare()
        self.register(payload)
        sync = self.sync()
        await sync.flush_once()
        self.assertEqual(self.api.registration_calls, [])
        await sync.flush_once()
        self.assertEqual(self.api.registration_calls[0], payload['local_registration'])
        published = self.store.local_command_registration(payload['request']['command_uuid'])
        calendar.validate_timed_receipt(published['receipt'], registration=payload['local_registration'])
        self.assertEqual(published['status'], 'sent')
        self.assertEqual(self.store.command_attempt_count(payload['request']['command_uuid']), 0)

    async def test_original_snapshot_and_strict_duration_are_required_before_persistence(self):
        payload, _ = self.prepare()
        changed = deepcopy(payload)
        changed['local_registration']['duration_ms'] = 16000
        changed['request']['duration_ms'] = 16000
        changed['local_intent_hash'] = calendar.timed_intent_hash(changed['local_registration'])
        variants = [changed, {**payload, 'local_intent_hash': '0' * 64},
            {**payload, 'request': {**payload['request'], 'duration_ms': 15000.0}},
            {**payload, 'request': {**payload['request'], 'state': 1}}]
        for value in variants:
            with self.subTest(payload=value), self.assertRaises(StoreError):
                self.register(value)
        self.assertIsNone(self.store.command_record(payload['request']['command_uuid']))
        self.register(payload)

    async def test_receipt_write_failure_retries_only_metadata_with_original_uuid(self):
        payload, _ = self.prepare()
        self.register(payload)
        sync = self.sync()
        await sync.flush_once()
        with patch.object(self.store, 'record_local_command_receipt', side_effect=StoreError('synthetic disk failure')):
            with self.assertRaises(StoreError):
                await sync.flush_once()
        identifier = payload['request']['command_uuid']
        self.assertIsNone(self.store.local_command_registration(identifier)['receipt'])
        self.store.close()
        self.store.open()
        await self.sync().flush_once()
        receipt = self.store.local_command_registration(identifier)['receipt']
        self.assertEqual(receipt['status'], 'duplicate')
        calendar.validate_timed_receipt(receipt, registration=payload['local_registration'])
        self.assertEqual(self.store.command_attempt_count(identifier), 0)
