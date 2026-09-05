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

        await wait_for(lambda: serial.handshake_complete)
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


if __name__ == "__main__":
    unittest.main()
