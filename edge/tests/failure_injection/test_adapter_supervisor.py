import asyncio
import unittest

from hydrobox_edge.adapters.simulation import FakeClock, FakeSerialTransport
from hydrobox_edge.backoff import ExponentialBackoff
from hydrobox_edge.domain.errors import PermanentAdapterError, TransientAdapterError
from hydrobox_edge.health import ComponentState, HealthMonitor
from hydrobox_edge.lifecycle import AdapterSupervisor


async def wait_for(predicate, attempts: int = 100) -> None:
    for _ in range(attempts):
        if predicate():
            return
        await asyncio.sleep(0)
    raise AssertionError("condition was not reached")


class PausingSerial(FakeSerialTransport):
    def __init__(self, phase):
        super().__init__()
        self.phase = phase
        self.started = asyncio.Event()
        self.drained = False

    async def pause(self, phase):
        if phase == self.phase:
            self.started.set()
            try:
                await asyncio.Event().wait()
            finally:
                self.drained = True

    async def connect(self):
        await super().connect()
        await self.pause("connect")

    async def handshake(self):
        await self.pause("handshake")
        await super().handshake()

    async def wait_until_disconnected(self):
        await self.pause("wait")
        await super().wait_until_disconnected()

    async def close(self):
        await super().close()
        await self.pause("close")


class PausingClock(FakeClock):
    def __init__(self):
        super().__init__()
        self.started = asyncio.Event()
        self.drained = False

    async def sleep(self, seconds):
        self.started.set()
        try:
            await asyncio.Event().wait()
        finally:
            self.drained = True


class AdapterSupervisorTests(unittest.IsolatedAsyncioTestCase):
    def build_supervisor(self, serial, clock, health):
        return AdapterSupervisor(
            component="serial",
            adapter=serial,
            clock=clock,
            health=health,
            backoff=ExponentialBackoff(100, 400, 0.0, lambda: 0.5),
            after_connect=serial.handshake,
            stable_window_ms=500,
        )

    async def test_transient_connect_failure_retries_then_shutdown_cleans_up(self) -> None:
        clock = FakeClock()
        health = HealthMonitor(clock.now_utc)
        serial = FakeSerialTransport(connect_failures=[TransientAdapterError("injected")])
        stop = asyncio.Event()
        task = asyncio.create_task(self.build_supervisor(serial, clock, health).run(stop))

        await wait_for(lambda: serial.handshake_complete and health.snapshot().components["serial"].state == ComponentState.ONLINE)
        self.assertEqual(serial.connect_attempts, 2)
        self.assertEqual(clock.sleep_calls, [0.1])
        self.assertEqual(health.snapshot().components["serial"].state, ComponentState.ONLINE)
        stop.set()
        await task
        self.assertFalse(serial.connected)
        self.assertEqual(health.snapshot().components["serial"].state, ComponentState.STOPPED)

    async def test_handshake_failure_closes_partial_connection_before_retry(self) -> None:
        clock = FakeClock()
        health = HealthMonitor(clock.now_utc)
        serial = FakeSerialTransport(handshake_failures=[TransientAdapterError("injected")])
        stop = asyncio.Event()
        task = asyncio.create_task(self.build_supervisor(serial, clock, health).run(stop))

        await wait_for(lambda: serial.handshake_complete)
        self.assertEqual(serial.connect_attempts, 2)
        self.assertGreaterEqual(serial.close_calls, 1)
        stop.set()
        await task

    async def test_permanent_failure_does_not_loop(self) -> None:
        clock = FakeClock()
        health = HealthMonitor(clock.now_utc)
        serial = FakeSerialTransport(connect_failures=[PermanentAdapterError("injected")])
        stop = asyncio.Event()

        await self.build_supervisor(serial, clock, health).run(stop)

        self.assertEqual(serial.connect_attempts, 1)
        self.assertEqual(clock.sleep_calls, [])
        self.assertEqual(health.snapshot().components["serial"].state, ComponentState.FAILED)

    async def test_disconnect_after_stable_window_reconnects(self) -> None:
        clock = FakeClock()
        health = HealthMonitor(clock.now_utc)
        serial = FakeSerialTransport()
        stop = asyncio.Event()
        task = asyncio.create_task(self.build_supervisor(serial, clock, health).run(stop))
        await wait_for(lambda: serial.handshake_complete)
        clock.advance_ms(500)
        await serial.disconnect()
        await wait_for(lambda: serial.connect_attempts == 2 and serial.handshake_complete)
        self.assertEqual(clock.sleep_calls, [0.1])
        stop.set()
        await task

    async def test_stop_and_cancel_drain_connect_handshake_and_disconnect_waiters(self) -> None:
        for phase in ("connect", "handshake", "wait"):
            for cancel in (False, True):
                with self.subTest(phase=phase, cancel=cancel):
                    clock = FakeClock()
                    health = HealthMonitor(clock.now_utc)
                    serial = PausingSerial(phase)
                    stop = asyncio.Event()
                    task = asyncio.create_task(self.build_supervisor(serial, clock, health).run(stop))
                    await asyncio.wait_for(serial.started.wait(), 1)
                    if cancel:
                        task.cancel()
                        with self.assertRaises(asyncio.CancelledError):
                            await asyncio.wait_for(task, 1)
                    else:
                        stop.set()
                        await asyncio.wait_for(task, 1)
                    self.assertTrue(serial.drained)
                    self.assertFalse(serial.connected)
                    self.assertEqual(serial.close_calls, 1)
                    self.assertEqual(health.snapshot().components["serial"].state, ComponentState.STOPPED)
                    self.assert_no_children()

    async def test_stop_and_cancel_drain_backoff_waiters(self) -> None:
        for cancel in (False, True):
            clock = PausingClock()
            health = HealthMonitor(clock.now_utc)
            serial = FakeSerialTransport(connect_failures=[TransientAdapterError("injected")])
            stop = asyncio.Event()
            task = asyncio.create_task(self.build_supervisor(serial, clock, health).run(stop))
            await asyncio.wait_for(clock.started.wait(), 1)
            if cancel:
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await asyncio.wait_for(task, 1)
            else:
                stop.set()
                await asyncio.wait_for(task, 1)
            self.assertTrue(clock.drained)
            self.assertFalse(serial.connected)
            self.assert_no_children()

    async def test_connect_and_handshake_timeout_clean_up_before_retry(self) -> None:
        for phase in ("connect", "handshake"):
            clock = PausingClock()
            health = HealthMonitor(clock.now_utc)
            serial = PausingSerial(phase)
            stop = asyncio.Event()
            supervisor = AdapterSupervisor(
                component="serial", adapter=serial, clock=clock, health=health,
                backoff=ExponentialBackoff(100, 400, 0.0, lambda: 0.5),
                after_connect=serial.handshake, operation_timeout_seconds=0.01,
            )
            task = asyncio.create_task(supervisor.run(stop))
            await asyncio.wait_for(clock.started.wait(), 1)
            self.assertTrue(serial.drained)
            self.assertFalse(serial.connected)
            self.assertEqual(serial.close_calls, 1)
            self.assertEqual(health.snapshot().components["serial"].detail_code, "OPERATION_TIMEOUT")
            stop.set()
            await asyncio.wait_for(task, 1)
            self.assert_no_children()

    async def test_close_timeout_fails_without_reconnect_or_orphan_task(self) -> None:
        clock = FakeClock()
        health = HealthMonitor(clock.now_utc)
        serial = PausingSerial("close")
        stop = asyncio.Event()
        supervisor = AdapterSupervisor(
            component="serial", adapter=serial, clock=clock, health=health,
            backoff=ExponentialBackoff(100, 400, 0.0, lambda: 0.5),
            after_connect=serial.handshake, close_timeout_seconds=0.01,
        )
        task = asyncio.create_task(supervisor.run(stop))
        await wait_for(lambda: serial.handshake_complete)
        stop.set()
        with self.assertRaises(asyncio.TimeoutError):
            await asyncio.wait_for(task, 1)
        self.assertTrue(serial.drained)
        self.assertEqual(serial.connect_attempts, 1)
        self.assertEqual(health.snapshot().components["serial"].state, ComponentState.FAILED)
        self.assert_no_children()

    def assert_no_children(self):
        self.assertEqual(
            [task for task in asyncio.all_tasks() if task is not asyncio.current_task() and not task.done()], []
        )


if __name__ == "__main__":
    unittest.main()
