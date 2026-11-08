"""Real SQLite/Sync facts under the existing writer and runtime cadence."""

import asyncio
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
import unittest
import threading
from unittest.mock import AsyncMock, Mock, PropertyMock, patch

from hydrobox_edge.adapters.serial.physical_link import PhysicalLink
from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec
from hydrobox_edge.adapters.simulation import FakeClock, FakeSerialTransport
from hydrobox_edge.adapters.systemd_retention_time import SystemdRetentionTimeGate
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.application.telemetry_maintenance import TelemetryRetentionMaintenance
from hydrobox_edge.composition import compose_simulated_runtime
from hydrobox_edge.domain.errors import RemoteProtocolViolation, StoreError, TransientAdapterError
from hydrobox_edge.runtime import SyncWorker
from hydrobox_edge.health import HealthMonitor
from tests.integration.test_telemetry_retention import TelemetryRetentionFixture, NOW, SCOPE, BOOT_ID
from tests.integration.test_runtime import config_for, eventually


class TelemetryMaintenanceTests(TelemetryRetentionFixture, unittest.IsolatedAsyncioTestCase):
    async def ready(self, **options):
        await self.batch(1)
        await self.batch(2, confirm=False)
        self.clock.advance_ms(round((NOW - self.clock.now_utc()).total_seconds() * 1000))
        self.stop = asyncio.Event()
        self.gate = SystemdRetentionTimeGate(self.clock)
        query = patch.object(self.gate, '_query', return_value=True)
        self.query = query.start()
        self.addCleanup(query.stop)
        self.writer = asyncio.Lock()
        self.write_calls = 0
        async def serialized(operation):
            self.write_calls += 1
            async with self.writer:
                return operation()
        self.maintenance = TelemetryRetentionMaintenance(store=self.store, **SCOPE,
            clock=self.clock, time_gate=self.gate, run_serialized=serialized, **options)

    def dump(self):
        return '\n'.join(self.store._connection.iterdump())

    async def test_due_page_retires_confirmed_payload_without_new_tasks_or_commands(self):
        await self.ready()
        tasks = set(asyncio.all_tasks())
        await self.maintenance.tick(self.stop)
        self.assertEqual(set(asyncio.all_tasks()), tasks)
        self.assertEqual(self.store.telemetry_batch_record(BOOT_ID, 1)['readings'], [])
        self.assertEqual(len(self.store.telemetry_batch_record(BOOT_ID, 2)['readings']), 6)
        self.assertEqual(list(self.store.journal_events(event_type='command.received')), [])
        self.assertTrue(self.store.integrity_check())
        await self.maintenance.tick(self.stop)
        self.assertEqual(self.query.call_count, 1)

    async def test_cursor_advances_over_pending_and_wraps_only_after_empty_page(self):
        await self.ready(page_size=1)
        await self.maintenance.tick(self.stop)
        self.assertEqual(self.maintenance._cursor, (BOOT_ID, 1))
        self.clock.advance_ms(10_000)
        await self.maintenance.tick(self.stop)
        self.assertEqual(self.maintenance._cursor, (BOOT_ID, 2))
        self.clock.advance_ms(10_000)
        await self.maintenance.tick(self.stop)
        self.assertIsNone(self.maintenance._cursor)
        self.assertEqual(len(self.store.telemetry_batch_record(BOOT_ID, 2)['readings']), 6)

    async def test_missing_ntp_then_recovery_preserves_data_and_logs_only_state_changes(self):
        await self.ready()
        before = self.dump()
        self.query.return_value = False
        with self.assertLogs('hydrobox_edge.retention', level='INFO') as logs:
            await self.maintenance.tick(self.stop)
            self.clock.advance_ms(10_000)
            await self.maintenance.tick(self.stop)
            self.assertEqual(self.dump(), before)
            self.assertEqual(self.write_calls, 0)
            self.query.return_value = True
            self.clock.advance_ms(10_000)
            await self.maintenance.tick(self.stop)
        self.assertEqual(len(logs.output), 2)
        self.assertIn('clock_unavailable', logs.output[0])
        self.assertIn('clock_recovered', logs.output[1])

    async def assert_delayed_writer_retains(self, change):
        await self.ready()
        before = self.dump()
        async def delayed(operation):
            if change == 'aged':
                self.clock.advance_ms(1001)
            elif change == 'jump':
                self.clock._now += timedelta(days=365)
            else:
                self.stop.set()
            return operation()
        self.maintenance._run_serialized = delayed
        await self.maintenance.tick(self.stop)
        self.assertEqual(self.dump(), before)
        self.assertIsNone(self.maintenance._cursor)

    async def test_waiting_writer_does_not_reuse_aged_observation(self):
        await self.assert_delayed_writer_retains('aged')

    async def test_waiting_writer_does_not_reuse_observation_after_clock_step(self):
        await self.assert_delayed_writer_retains('jump')

    async def test_stop_before_writer_retains_all_facts(self):
        await self.assert_delayed_writer_retains('stop')

    async def test_stop_during_probe_and_cancel_before_writer_preserve_all_facts(self):
        await self.ready()
        before = self.dump()
        async def stopped():
            self.stop.set()
            return True
        with patch.object(self.gate, 'probe', side_effect=stopped):
            await self.maintenance.tick(self.stop)
        self.assertEqual(self.write_calls, 0)
        self.assertEqual(self.dump(), before)
        self.stop.clear()
        self.clock.advance_ms(10_000)
        with patch.object(self.gate, 'probe', side_effect=asyncio.CancelledError()):
            with self.assertRaises(asyncio.CancelledError):
                await self.maintenance.tick(self.stop)
        self.assertEqual(self.write_calls, 0)
        self.assertEqual(self.dump(), before)

    async def test_store_failure_propagates_with_rollback_and_unchanged_cursor(self):
        await self.ready()
        before = self.dump()
        execute = self.store._execute
        def fail(statement, *args, **kwargs):
            if statement.startswith('DELETE FROM telemetry_samples'):
                raise StoreError('fixture DB failure')
            return execute(statement, *args, **kwargs)
        with patch.object(self.store, '_execute', side_effect=fail), self.assertRaises(StoreError):
            await self.maintenance.tick(self.stop)
        self.assertEqual(self.dump(), before)
        self.assertIsNone(self.maintenance._cursor)

    async def test_later_rule_pin_is_rechecked_inside_the_actual_writer(self):
        await self.ready()
        async def pin_before_write(operation):
            self.store.register_command('fixture-pin',
                {'actor': {'evidence_key': f'telemetry:{BOOT_ID}:1:0'}}, origin='smart_rule')
            return operation()
        self.maintenance._run_serialized = pin_before_write
        await self.maintenance.tick(self.stop)
        self.assertEqual(len(self.store.telemetry_batch_record(BOOT_ID, 1)['readings']), 6)

    async def test_restart_keeps_retired_marker_and_requires_a_new_clock_probe(self):
        await self.ready()
        await self.maintenance.tick(self.stop)
        self.store.close()
        self.store.open()
        restarted_gate = SystemdRetentionTimeGate(self.clock)
        self.assertIsNone(restarted_gate.current_utc())
        self.assertEqual(self.store.telemetry_batch_record(BOOT_ID, 1)['readings'], [])
        self.assertTrue(self.store.integrity_check())

    async def test_actual_runtime_cleans_without_command_or_extra_component(self):
        await self.ready()
        config = replace(config_for(self.directory.name), site_id=SCOPE['site_key'],
            device_id=SCOPE['device_key'], database_path=self.path)
        resources = SimpleNamespace(config=config, store=self.store,
            health=HealthMonitor(), close=self.store.close)
        started, release = threading.Event(), threading.Event()
        def slow_probe():
            started.set()
            release.wait(2)
            return True
        with patch.object(SystemdRetentionTimeGate, '_query', side_effect=slow_probe), patch(
                'hydrobox_edge.composition.TelemetryRetentionMaintenance',
                side_effect=lambda **kwargs: TelemetryRetentionMaintenance(**kwargs, interval_ms=1000)):
            assembly = compose_simulated_runtime(resources)
            running = asyncio.create_task(assembly.runtime.run(self.stop))
            try:
                self.assertTrue(await asyncio.to_thread(started.wait, 1))
                # Probe is blocked; serial handshake/recovery still makes progress.
                await eventually(lambda: assembly.physical_link.ready)
                self.assertFalse(running.done())
                self.assertEqual(len(self.store.telemetry_batch_record(BOOT_ID, 1)['readings']), 6)
                release.set()
                await eventually(lambda: not self.store.telemetry_batch_record(BOOT_ID, 1)['readings'], timeout=4)
                from hydrobox_edge.adapters.serial.protocol_v1 import decode_frame
                self.assertEqual([wire for wire in assembly.physical_link.transport.sent
                                  if decode_frame(wire).message_type in {'COMMAND', 'QUERY'}], [])
                names = next(self.store.journal_events(event_type='runtime.started'))['payload']['components']
                self.assertEqual(set(names), {'serial', 'command-recovery', 'smart-rules', 'mqtt-recovery',
                    'central-api', 'sync', 'catch-up', 'smart-rule-feed'})
                self.assertTrue(self.store.integrity_check())
            finally:
                release.set()
                self.stop.set()
                await asyncio.wait_for(running, 3)

    async def test_bounds_reject_unbounded_pages_and_tight_intervals(self):
        await self.ready()
        for key, values in (('page_size', (0, 5, True, '4')), ('interval_ms', (0, 999, True, 1000.0))):
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    TelemetryRetentionMaintenance(store=self.store, **SCOPE, clock=self.clock,
                        time_gate=self.gate, run_serialized=AsyncMock(), **{key: value})


class MaintenanceRuntimeBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_sync_transient_or_invalid_remote_response_still_runs_maintenance(self):
        for error in (TransientAdapterError('offline'), RemoteProtocolViolation('bad response')):
            with self.subTest(error=type(error).__name__):
                stop = asyncio.Event()
                retention = SimpleNamespace(tick=AsyncMock(side_effect=lambda stop: stop.set()))
                sync = SimpleNamespace(flush_once=AsyncMock(side_effect=error), last_retry_attempts=0)
                await SyncWorker(coordinator=sync, clock=FakeClock(), retention=retention).run(stop)
                retention.tick.assert_awaited_once_with(stop)

    async def test_stop_and_critical_store_failure_do_not_start_housekeeping(self):
        for fail in (False, True):
            with self.subTest(fail=fail):
                stop = asyncio.Event()
                retention = SimpleNamespace(tick=AsyncMock())
                async def flush():
                    if fail:
                        raise StoreError('fixture corrupt store')
                    stop.set()
                    return SimpleNamespace(rejected=0, attempted=0)
                worker = SyncWorker(coordinator=SimpleNamespace(flush_once=flush), clock=FakeClock(), retention=retention)
                if fail:
                    with self.assertRaises(StoreError):
                        await worker.run(stop)
                else:
                    await worker.run(stop)
                retention.tick.assert_not_awaited()

    async def test_writer_prioritizes_existing_physical_work_and_callback_is_synchronous(self):
        clock = FakeClock()
        transport = FakeSerialTransport()
        session = PhysicalSession('11111111-1111-4111-8111-111111111111', clock=clock,
            codec=ProtocolV1Codec(), session_id_factory=lambda: '66666666-6666-4666-8666-666666666666')
        link = PhysicalLink(transport=transport, session=session, store=object())
        operation = Mock(side_effect=lambda: link._write_lock.locked())
        self.assertIsNone(await link.run_store_maintenance(operation))
        with patch.object(PhysicalLink, 'ready', new_callable=PropertyMock, return_value=True):
            await link._write_lock.acquire()
            self.assertIsNone(await link.run_store_maintenance(operation))
            link._write_lock.release()
            link._pending_sends = 1
            self.assertIsNone(await link.run_store_maintenance(operation))
            operation.assert_not_called()
            link._pending_sends = 0
            self.assertTrue(await link.run_store_maintenance(operation))
        self.assertFalse(link._write_lock.locked())
        self.assertEqual(transport.sent, [])
