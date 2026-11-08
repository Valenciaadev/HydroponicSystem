"""Housekeeping time checks do not authorize physical work or modify NTP."""

import asyncio
from datetime import timedelta, timezone
import subprocess
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.adapters.systemd_retention_time import SystemdRetentionTimeGate


class RetentionTimeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.gate = SystemdRetentionTimeGate(self.clock)

    def query(self, output=b'NTP=yes\nNTPSynchronized=yes\n', code=0):
        with patch('hydrobox_edge.adapters.systemd_retention_time.sys.platform', 'linux'), patch(
                'hydrobox_edge.adapters.systemd_retention_time.subprocess.run',
                return_value=SimpleNamespace(returncode=code, stdout=output)) as run:
            result = self.gate._query()
        return result, run

    def test_closed_shape_accepts_only_enabled_and_synchronized_and_read_only_command(self):
        accepted, run = self.query(b'NTPSynchronized=yes\nNTP=yes\n')
        self.assertTrue(accepted)
        command = run.call_args.args[0]
        self.assertEqual(command, ['/usr/bin/timedatectl', '--no-pager', 'show',
                                   '--property=NTP', '--property=NTPSynchronized'])
        self.assertEqual(run.call_args.kwargs['timeout'], 0.5)
        self.assertNotIn('shell', run.call_args.kwargs)
        for output in (b'', b'NTP=yes\n', b'NTP=no\nNTPSynchronized=yes\n',
                       b'NTP=yes\nNTPSynchronized=no\n', b'NTP=yes\nNTPSynchronized=yes\nNTP=yes\n',
                       b'NTP=yes\nNTPSynchronized=yes\nWARNING\n', b'x' * 129):
            with self.subTest(output=output):
                self.assertFalse(self.query(output)[0])
        self.assertFalse(self.query(code=1)[0])

    def test_unavailable_platform_command_and_timeout_retain_without_fallback(self):
        with patch('hydrobox_edge.adapters.systemd_retention_time.sys.platform', 'win32'), patch(
                'hydrobox_edge.adapters.systemd_retention_time.subprocess.run') as run:
            self.assertFalse(self.gate._query())
            run.assert_not_called()
        for error in (FileNotFoundError(), PermissionError(), subprocess.TimeoutExpired('fixture', .5)):
            with self.subTest(error=error), patch(
                    'hydrobox_edge.adapters.systemd_retention_time.sys.platform', 'linux'), patch(
                    'hydrobox_edge.adapters.systemd_retention_time.subprocess.run', side_effect=error):
                self.assertFalse(self.gate._query())

    async def test_snapshot_is_utc_short_lived_and_not_a_boot_persistent_grant(self):
        self.assertIsNone(self.gate.current_utc())
        with patch.object(self.gate, '_query', return_value=True):
            self.assertTrue(await self.gate.probe())
        self.assertEqual(self.gate.current_utc(), self.clock.now_utc() - timedelta(seconds=2))
        self.clock.advance_ms(1001)
        self.assertIsNone(self.gate.current_utc())
        self.assertIsNone(SystemdRetentionTimeGate(self.clock).current_utc())

    async def test_negative_ntp_result_revokes_previous_lease(self):
        with patch.object(self.gate, '_query', return_value=True):
            self.assertTrue(await self.gate.probe())
        with patch.object(self.gate, '_query', return_value=False):
            self.assertFalse(await self.gate.probe())
        self.assertIsNone(self.gate.current_utc())

    async def test_forward_backward_and_epoch_jumps_block_probe_then_require_new_stable_probe(self):
        for jump in (timedelta(days=365), timedelta(days=-365), None):
            with self.subTest(jump=jump):
                self.clock, self.gate = FakeClock(), None
                self.gate = SystemdRetentionTimeGate(self.clock)
                with patch.object(self.gate, '_query', return_value=True):
                    self.assertTrue(await self.gate.probe())
                    if jump is None:
                        self.clock._epoch = 'other-boot'
                    else:
                        self.clock._now += jump
                    self.assertFalse(await self.gate.probe())
                    self.assertIsNone(self.gate.current_utc())
                    self.clock.advance_ms(10_000)
                    self.assertTrue(await self.gate.probe())

    async def test_step_during_query_or_after_query_never_produces_retirement_time(self):
        def step():
            self.clock._now += timedelta(days=1)
            return True
        with patch.object(self.gate, '_query', side_effect=step):
            self.assertFalse(await self.gate.probe())
        with patch.object(self.gate, '_query', return_value=True):
            self.assertTrue(await self.gate.probe())
        self.clock._now += timedelta(days=1)
        self.assertIsNone(self.gate.current_utc())

    async def test_monotonic_regression_and_naive_clock_fail_closed(self):
        with patch.object(self.gate, '_query', return_value=True):
            self.assertTrue(await self.gate.probe())
            self.clock._monotonic_ms = -1
            self.assertIsNone(self.gate.current_utc())
            self.assertFalse(await self.gate.probe())
            self.clock._monotonic_ms = 0
            self.clock._now = self.clock._now.replace(tzinfo=None)
            self.assertFalse(await self.gate.probe())

    async def test_non_utc_clock_is_normalized_and_small_tolerance_is_retained(self):
        self.clock._now = self.clock._now.astimezone(timezone(timedelta(hours=-6)))
        with patch.object(self.gate, '_query', return_value=True):
            self.assertTrue(await self.gate.probe())
        self.clock._now += timedelta(seconds=1)
        self.assertEqual(self.gate.current_utc().tzinfo, timezone.utc)
        self.assertEqual(self.gate.current_utc(), self.clock.now_utc() - timedelta(seconds=2))

    async def test_repeated_cancellation_drains_native_query_and_never_leaves_a_time_grant(self):
        started, release, finished = threading.Event(), threading.Event(), threading.Event()
        def query():
            started.set()
            release.wait(2)
            finished.set()
            return True
        with patch.object(self.gate, '_query', side_effect=query):
            task = asyncio.create_task(self.gate.probe())
            try:
                self.assertTrue(await asyncio.to_thread(started.wait, 1))
                task.cancel()
                await asyncio.sleep(0)
                task.cancel()
                await asyncio.sleep(0)
                self.assertFalse(task.done())
                self.assertIsNone(self.gate.current_utc())
            finally:
                release.set()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertTrue(finished.is_set())
        self.assertIsNone(self.gate.current_utc())

    async def test_query_bug_is_not_reclassified_as_unavailable_clock(self):
        with patch.object(self.gate, '_query', side_effect=RuntimeError('fixture bug')):
            with self.assertRaises(RuntimeError):
                await self.gate.probe()
        self.assertIsNone(self.gate.current_utc())

    async def test_actual_native_subprocess_timeout_yields_to_other_local_work(self):
        native_run = subprocess.run
        def slow_query(*args, **kwargs):
            return native_run([sys.executable, '-c', 'import time; time.sleep(5)'], **kwargs)
        pulses = 0
        async def independent_local_work():
            nonlocal pulses
            while not running.done():
                pulses += 1
                await asyncio.sleep(0.005)
        with patch('hydrobox_edge.adapters.systemd_retention_time.sys.platform', 'linux'), patch(
                'hydrobox_edge.adapters.systemd_retention_time.subprocess.run', side_effect=slow_query):
            running = asyncio.create_task(self.gate.probe())
            peer = asyncio.create_task(independent_local_work())
            try:
                self.assertFalse(await asyncio.wait_for(running, 2))
            finally:
                await peer
        self.assertGreater(pulses, 1)
