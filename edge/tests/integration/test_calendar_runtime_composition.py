"""Real Edge lifecycle with simulated API/serial, cached calendars and restart."""
import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

from hydrobox_edge.bootstrap import bootstrap_resources
from hydrobox_edge.composition import compose_simulated_runtime
from hydrobox_edge.domain.automation_registration import command_id
from hydrobox_edge.domain.automations import occurrence_id, REVISION_KEY
from hydrobox_edge.domain.errors import TransientAdapterError
from hydrobox_edge.adapters.serial.protocol_v1 import decode_frame
from . import test_runtime as runtime
from .test_automation_feed import rule
import tempfile


class CalendarRuntimeCompositionTests(unittest.IsolatedAsyncioTestCase):
    async def test_downloaded_calendar_runs_during_api_outage_and_restart_never_repeats_command(self):
        with tempfile.TemporaryDirectory() as directory:
            config = runtime.config_for(directory)
            resources = bootstrap_resources(config)
            assembly = compose_simulated_runtime(resources)
            now = datetime.now(timezone.utc)
            due = (now+timedelta(seconds=1.5)).isoformat(timespec='microseconds').replace('+00:00', 'Z')
            definition = rule()
            definition['updated_at'] = now.isoformat(timespec='microseconds').replace('+00:00', 'Z')
            definition['schedule'] = dict(schedule_type='once', once_at=due, misfire_grace_seconds=30)
            assembly.central_api.set_automations([definition], revision='a'*64)
            identifier = command_id(occurrence_id(definition['rule_uuid'], due))
            stop = asyncio.Event()
            running = asyncio.create_task(assembly.runtime.run(stop))
            try:
                await runtime.eventually(lambda: resources.store.metadata(REVISION_KEY) == 'a'*64)
                with patch.object(assembly.central_api, 'connect', side_effect=TransientAdapterError('synthetic offline server')):
                    await assembly.central_api.disconnect()
                    await runtime.eventually(lambda: resources.store.command_record(identifier) is not None, timeout=5)
                    await runtime.eventually(lambda: resources.store.command_attempt_count(identifier) == 1)
                    # This startup peer emits heartbeat/capabilities, never fake command ACK.
                    self.assertEqual(resources.store.command_record(identifier)['status'], 'received')
                    self.assertFalse(running.done())
                    self.assertFalse(assembly.central_api.connected)
                    self.assertEqual(resources.store.command_record(identifier)['origin'], 'automation')
                    self.assertEqual(resources.store.command_attempt_count(identifier), 1)
                    commands = [decode_frame(wire) for wire in assembly.physical_link.transport.sent if decode_frame(wire).message_type == 'COMMAND']
                    self.assertEqual(len(commands), 1)
                    components = next(resources.store.journal_events(event_type='runtime.started'))['payload']['components']
                    self.assertEqual(set(components), {'serial', 'command-recovery', 'smart-rules', 'mqtt-recovery',
                        'central-api', 'sync', 'catch-up', 'smart-rule-feed'})
            finally:
                stop.set()
                await asyncio.wait_for(running, 3)

            # A new owner/session sees the old decision with no API or desktop.
            resources = bootstrap_resources(replace(config, central_api_adapter='disabled'))
            assembly = compose_simulated_runtime(resources)
            stop = asyncio.Event()
            running = asyncio.create_task(assembly.runtime.run(stop))
            try:
                await runtime.eventually(lambda: assembly.physical_link.ready)
                await asyncio.sleep(1.2)
                self.assertFalse(running.done())
                self.assertEqual(resources.store.command_attempt_count(identifier), 1)
                self.assertEqual([wire for wire in assembly.physical_link.transport.sent if decode_frame(wire).message_type == 'COMMAND'], [])
                self.assertEqual(resources.store.metadata(REVISION_KEY), 'a'*64)
            finally:
                stop.set()
                await asyncio.wait_for(running, 3)
