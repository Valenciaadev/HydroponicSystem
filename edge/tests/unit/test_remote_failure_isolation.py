"""Remote intervention must not terminate healthy local ownership."""
import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from hydrobox_edge.adapters.simulation import FakeClock, FakeSerialTransport
from hydrobox_edge.backoff import ExponentialBackoff
from hydrobox_edge.domain.errors import AuthenticationError, ConflictAdapterError, PermanentAdapterError, ProtocolViolation, StoreError
from hydrobox_edge.health import ComponentState, HealthMonitor, RuntimeState
from hydrobox_edge.lifecycle import AdapterSupervisor
from hydrobox_edge.runtime import CatchUpWorker, SyncWorker


async def wait_for(predicate):
    for _ in range(100):
        if predicate():
            return
        await asyncio.sleep(0)
    raise AssertionError('remote component did not reach its observable boundary')


class RemoteFailureIsolationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.health = HealthMonitor(self.clock.now_utc)
        for component in ('store', 'serial', 'central_api'):
            self.health.update(component, ComponentState.ONLINE, 'ONLINE')
        self.stop = asyncio.Event()

    def supervisor(self, adapter, **options):
        return AdapterSupervisor(component='central_api', adapter=adapter,
            clock=self.clock, health=self.health,
            backoff=ExponentialBackoff(100, 400, 0, lambda: 0.5), **options)

    async def test_permanent_remote_setup_closes_once_before_waiting_without_reconnect(self):
        for cancel in (False, True):
            with self.subTest(cancel=cancel):
                self.stop = asyncio.Event()
                adapter = FakeSerialTransport(connect_failures=[PermanentAdapterError('sensitive setup detail')])
                task = asyncio.create_task(self.supervisor(adapter, isolate_permanent_failure=True).run(self.stop))
                await wait_for(lambda: adapter.close_calls == 1)
                self.assertFalse(task.done())
                self.assertEqual(adapter.connect_attempts, 1)
                self.assertFalse(adapter.connected)
                self.assertEqual(self.clock.sleep_calls, [])
                self.assertEqual(self.health.snapshot().state, RuntimeState.DEGRADED_REMOTE)
                self.assertTrue(self.health.snapshot().live)
                self.assertTrue(self.health.snapshot().ready)
                if cancel:
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await asyncio.wait_for(task, 1)
                else:
                    self.stop.set()
                    await asyncio.wait_for(task, 1)
                self.assertEqual(adapter.close_calls, 1)

    async def test_default_supervisor_remains_fatal_instead_of_silently_isolating_serial(self):
        adapter = FakeSerialTransport(connect_failures=[PermanentAdapterError('synthetic serial failure')])
        await self.supervisor(adapter).run(self.stop)
        self.assertEqual(adapter.close_calls, 1)
        self.assertFalse(self.stop.is_set())
        self.assertEqual(self.health.snapshot().components['central_api'].state, ComponentState.FAILED)

    async def test_failed_cleanup_is_still_a_fatal_ownership_failure(self):
        adapter = FakeSerialTransport(connect_failures=[PermanentAdapterError('synthetic remote failure')])
        adapter.close = AsyncMock(side_effect=RuntimeError('synthetic cleanup failure'))
        with self.assertRaises(RuntimeError):
            await self.supervisor(adapter, isolate_permanent_failure=True).run(self.stop)
        self.assertEqual(self.health.snapshot().components['central_api'].detail_code, 'CLEANUP_FAILED')

    async def test_auth_rejection_holds_sync_once_and_does_not_expose_error_or_hide_local_readiness(self):
        coordinator = SimpleNamespace(flush_once=AsyncMock(side_effect=AuthenticationError('SECRET synthetic token detail')))
        worker = SyncWorker(coordinator=coordinator, clock=self.clock, health=self.health)
        with self.assertLogs('hydrobox_edge.remote', level='ERROR') as logs:
            task = asyncio.create_task(worker.run(self.stop))
            await wait_for(lambda: 'sync' in self.health.snapshot().components)
            self.assertFalse(task.done())
            self.assertEqual(self.health.snapshot().components['sync'].detail_code, 'REMOTE_AUTH_REQUIRED')
            self.assertEqual(self.health.snapshot().state, RuntimeState.DEGRADED_REMOTE)
            self.assertTrue(self.health.snapshot().ready)
            # A different component connecting cannot conceal this held failure.
            self.health.update('central_api', ComponentState.ONLINE, 'ONLINE')
            self.assertEqual(self.health.snapshot().state, RuntimeState.DEGRADED_REMOTE)
            self.stop.set()
            await task
        coordinator.flush_once.assert_awaited_once()
        self.assertNotIn('SECRET', str(logs.output))
        self.assertEqual(self.clock.sleep_calls, [])

    async def test_permanent_feed_failure_is_visible_once_without_polling_or_cache_mutation(self):
        coordinator = SimpleNamespace(pull_once=AsyncMock(side_effect=PermanentAdapterError('SECRET endpoint details')))
        worker = CatchUpWorker(coordinator=coordinator, clock=self.clock, health=self.health, health_component='policy_feed',
            backoff=ExponentialBackoff(100, 400, 0, lambda: 0.5))
        with self.assertLogs('hydrobox_edge.remote', level='ERROR') as logs:
            task = asyncio.create_task(worker.run(self.stop))
            await wait_for(lambda: 'policy_feed' in self.health.snapshot().components)
            self.assertFalse(task.done())
            self.assertEqual(self.health.snapshot().state, RuntimeState.DEGRADED_REMOTE)
            self.assertTrue(self.health.snapshot().ready)
            self.stop.set()
            await task
        coordinator.pull_once.assert_awaited_once()
        self.assertNotIn('SECRET', str(logs.output))
        self.assertEqual(self.clock.sleep_calls, [])

    async def test_corruption_protocol_conflict_and_unexpected_bugs_are_not_swallowed(self):
        for error_type in (StoreError, ProtocolViolation, ConflictAdapterError, RuntimeError):
            for kind in ('sync', 'feed'):
                with self.subTest(error=error_type, worker=kind):
                    error = error_type('synthetic critical boundary')
                    if kind == 'sync':
                        coordinator = SimpleNamespace(flush_once=AsyncMock(side_effect=error))
                        worker = SyncWorker(coordinator=coordinator, clock=self.clock, health=self.health)
                    else:
                        coordinator = SimpleNamespace(pull_once=AsyncMock(side_effect=error))
                        worker = CatchUpWorker(coordinator=coordinator, clock=self.clock,
                            backoff=ExponentialBackoff(100, 400, 0, lambda: 0.5))
                    with self.assertRaises(error_type):
                        await worker.run(self.stop)

    def test_remote_isolation_must_not_be_enabled_by_coercion(self):
        for invalid in (1, 'true', None):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                self.supervisor(object(), isolate_permanent_failure=invalid)
