"""Permanent remote failures preserve the cached local owner; simulated I/O only."""
import asyncio
from datetime import datetime, timedelta, timezone
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from hydrobox_edge.bootstrap import bootstrap_resources
from hydrobox_edge.composition import compose_simulated_runtime
from hydrobox_edge.domain.automation_registration import command_id
from hydrobox_edge.domain.automations import occurrence_id, REVISION_KEY
from hydrobox_edge.domain.errors import AuthenticationError, PermanentAdapterError
from hydrobox_edge.health import RuntimeState
from . import test_runtime as runtime
from .test_automation_feed import rule


class RemoteFailureRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_remote_setup_or_auth_failure_preserves_cached_calendar_and_local_owner(self):
        for phase in ('connect', 'authenticated_requests'):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as directory:
                resources = bootstrap_resources(runtime.config_for(directory))
                now = datetime.now(timezone.utc)
                stamp = now.isoformat(timespec='microseconds').replace('+00:00', 'Z')
                due = (now+timedelta(seconds=1.3)).isoformat(timespec='microseconds').replace('+00:00', 'Z')
                definition = rule()
                definition['updated_at'] = stamp
                definition['schedule'] = dict(schedule_type='once', once_at=due, misfire_grace_seconds=30)
                resources.store.replace_automations([definition], updated_at=stamp, revision='a'*64, expected_revision=None)
                assembly = compose_simulated_runtime(resources)
                api = assembly.central_api
                blocked = AsyncMock(side_effect=AuthenticationError('SECRET synthetic auth detail'))
                patches = (patch.object(api, 'connect', side_effect=PermanentAdapterError('SECRET synthetic CA detail')),
                    patch.object(api, 'ingest_events', blocked), patch.object(api, 'register_control_authority', blocked),
                    patch.object(api, 'fetch_commands', blocked), patch.object(api, 'fetch_smart_rules', blocked))
                selected = patches[:1] if phase == 'connect' else patches[1:]
                for guard in selected:
                    guard.start()
                stop = asyncio.Event()
                running = asyncio.create_task(assembly.runtime.run(stop))
                try:
                    identifier = command_id(occurrence_id(definition['rule_uuid'], due))
                    await runtime.eventually(lambda: resources.store.command_record(identifier) is not None, timeout=5)
                    await runtime.eventually(lambda: resources.store.command_attempt_count(identifier) == 1)
                    self.assertFalse(running.done())
                    self.assertTrue(assembly.physical_link.ready)
                    self.assertEqual(resources.store.command_record(identifier)['status'], 'received')
                    self.assertEqual(resources.store.metadata(REVISION_KEY), 'a'*64)
                    self.assertEqual(list(resources.store.automations()), [definition])
                    await runtime.eventually(lambda: resources.health.snapshot().state == RuntimeState.DEGRADED_REMOTE)
                    self.assertTrue(resources.health.snapshot().live)
                    self.assertTrue(resources.health.snapshot().ready)
                    self.assertTrue(list(resources.store.pending_outbox(100)))
                    if phase == 'connect':
                        api.connect.assert_awaited_once()
                        self.assertEqual(api.close_calls, 1)
                        self.assertFalse(api.connected)
                    else:
                        await runtime.eventually(lambda: 'sync' in resources.health.snapshot().components)
                        self.assertEqual(resources.health.snapshot().components['sync'].detail_code, 'REMOTE_AUTH_REQUIRED')
                    head = resources.store.authority_head('site_test', 'edge_test', 'fan')
                    publication = resources.store.authority_publication(head['change_uuid'])
                    self.assertEqual(publication['status'], 'pending')
                    self.assertIsNone(publication['receipt'])
                finally:
                    stop.set()
                    try:
                        await asyncio.wait_for(running, 3)
                    finally:
                        for guard in reversed(selected):
                            guard.stop()
