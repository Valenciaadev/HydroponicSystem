"""Existing runtime cycles own calendar scheduling and policy downloads."""
import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.application.control_policy_feed import ControlPolicyFeedCoordinator
from hydrobox_edge.domain.automation_planning import CalendarClockUnavailable
from hydrobox_edge.domain.errors import RateLimitedError, RemoteProtocolViolation, StoreError, TransientAdapterError
from hydrobox_edge.runtime import CommandRecoveryWorker


class CalendarRuntimeWorkerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stop = asyncio.Event()
        self.clock = FakeClock()
        self.coordinator = SimpleNamespace(expire_local_authorities=Mock(), recover_pending=AsyncMock())
        self.runner = SimpleNamespace(tick=AsyncMock())
        self.link = SimpleNamespace(ready=True)

    def worker(self, **options):
        return CommandRecoveryWorker(coordinator=self.coordinator, link=self.link, clock=self.clock,
            calendar_runner=self.runner, **options)

    async def test_stop_during_recovery_does_not_start_calendar_tick(self):
        self.coordinator.recover_pending.side_effect = self.stop.set
        await self.worker().run(self.stop)
        self.runner.tick.assert_not_awaited()
        self.coordinator.expire_local_authorities.assert_called_once()

    async def test_slow_tick_is_not_replayed_or_overlapped_and_recovery_keeps_its_cadence(self):
        starts = []
        async def tick():
            starts.append(self.clock.monotonic_ms())
            if len(starts) == 1:
                self.clock.advance_ms(5000)
            else:
                self.stop.set()
        self.runner.tick.side_effect = tick
        await self.worker().run(self.stop)
        self.assertGreaterEqual(starts[1]-starts[0], 6000)
        self.assertEqual(len(starts), 2)
        self.assertGreaterEqual(self.coordinator.recover_pending.await_count, 5)

    async def test_missing_link_and_transient_recovery_never_start_new_calendar_work(self):
        self.link.ready = False
        sleep = self.clock.sleep
        async def stop_after_sleep(seconds):
            await sleep(seconds)
            self.stop.set()
        self.clock.sleep = stop_after_sleep
        await self.worker().run(self.stop)
        self.runner.tick.assert_not_awaited()
        self.coordinator.recover_pending.assert_not_awaited()
        self.stop.clear()
        self.link.ready = True
        self.coordinator.recover_pending.side_effect = TransientAdapterError('synthetic link outage')
        await self.worker().run(self.stop)
        self.runner.tick.assert_not_awaited()

    async def test_started_tick_drains_before_worker_finishes_without_an_extra_tick(self):
        entered, release = asyncio.Event(), asyncio.Event()
        async def tick():
            entered.set()
            await release.wait()
        self.runner.tick.side_effect = tick
        running = asyncio.create_task(self.worker().run(self.stop))
        await entered.wait()
        self.stop.set()
        await asyncio.sleep(0)
        self.assertFalse(running.done())
        release.set()
        await asyncio.wait_for(running, 1)
        self.runner.tick.assert_awaited_once()

    async def test_uncertain_calendar_clock_is_observable_without_stopping_other_local_work(self):
        calls = 0
        async def tick():
            nonlocal calls
            calls += 1
            if calls < 3:
                raise CalendarClockUnavailable('sensitive synthetic detail must not be logged')
            self.stop.set()
        self.runner.tick.side_effect = tick
        with self.assertLogs('hydrobox_edge.automations', level='INFO') as logs:
            await self.worker().run(self.stop)
        self.assertEqual(len(logs.output), 2)
        self.assertIn('clock_unavailable', logs.output[0])
        self.assertIn('clock_recovered', logs.output[1])
        self.assertNotIn('sensitive', str(logs.output))
        self.assertGreater(self.coordinator.recover_pending.await_count, calls)

    async def test_local_store_failure_is_not_hidden_as_a_network_or_clock_failure(self):
        self.runner.tick.side_effect = StoreError('synthetic corrupt original fact')
        with self.assertRaises(StoreError):
            await self.worker().run(self.stop)

    def test_calendar_interval_rejects_invalid_or_coerced_values(self):
        for interval in (None, True, 99, 1000.0, '1000'):
            with self.subTest(interval=interval), self.assertRaises(ValueError):
                self.worker(calendar_interval_ms=interval)


class ControlPolicyFeedTests(unittest.IsolatedAsyncioTestCase):
    async def test_transient_failure_of_either_feed_does_not_starve_the_other(self):
        for first_fails in (True, False):
            smart = SimpleNamespace(pull_once=AsyncMock())
            calendars = SimpleNamespace(pull_once=AsyncMock())
            (smart if first_fails else calendars).pull_once.side_effect = TransientAdapterError('synthetic endpoint outage')
            with self.assertRaises(TransientAdapterError):
                await ControlPolicyFeedCoordinator(smart_rules=smart, automations=calendars).pull_once(now='start marker')
            smart.pull_once.assert_awaited_once_with(now='start marker')
            calendars.pull_once.assert_awaited_once_with()

    async def test_greatest_explicit_retry_after_is_preserved_for_the_shared_feed_cycle(self):
        for first, second in ((30, 2), (2, 30), (None, 30), (30, None)):
            smart = SimpleNamespace(pull_once=AsyncMock(side_effect=RateLimitedError('throttled', retry_after_seconds=first)))
            calendars = SimpleNamespace(pull_once=AsyncMock(side_effect=RateLimitedError('throttled', retry_after_seconds=second)))
            with self.assertRaises(RateLimitedError) as caught:
                await ControlPolicyFeedCoordinator(smart_rules=smart, automations=calendars).pull_once()
            self.assertEqual(caught.exception.retry_after_seconds, 30)
            calendars.pull_once.assert_awaited_once()

    async def test_cancelled_download_never_starts_the_second_feed(self):
        smart = SimpleNamespace(pull_once=AsyncMock(side_effect=asyncio.CancelledError()))
        calendars = SimpleNamespace(pull_once=AsyncMock())
        with self.assertRaises(asyncio.CancelledError):
            await ControlPolicyFeedCoordinator(smart_rules=smart, automations=calendars).pull_once()
        calendars.pull_once.assert_not_awaited()

    async def test_invalid_response_is_not_hidden_by_another_disconnected_endpoint(self):
        for errors in ((TransientAdapterError('offline'), RemoteProtocolViolation('invalid')),
                       (RemoteProtocolViolation('invalid'), TransientAdapterError('offline'))):
            smart = SimpleNamespace(pull_once=AsyncMock(side_effect=errors[0]))
            calendars = SimpleNamespace(pull_once=AsyncMock(side_effect=errors[1]))
            with self.assertRaises(RemoteProtocolViolation):
                await ControlPolicyFeedCoordinator(smart_rules=smart, automations=calendars).pull_once()
