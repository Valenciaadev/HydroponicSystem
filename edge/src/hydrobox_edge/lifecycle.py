"""Cancelable adapter supervision with bounded retries and observable state."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Protocol

from .backoff import ExponentialBackoff
from .domain.errors import PermanentAdapterError, TransientAdapterError
from .health import ComponentState, HealthMonitor
from .ports.clock import Clock


class ManagedAdapter(Protocol):
    async def connect(self) -> None: ...

    async def wait_until_disconnected(self) -> None: ...

    async def close(self) -> None: ...


class AdapterSupervisor:
    def __init__(
        self,
        *,
        component: str,
        adapter: ManagedAdapter,
        clock: Clock,
        health: HealthMonitor,
        backoff: ExponentialBackoff,
        after_connect: Callable[[], Awaitable[None]] | None = None,
        stable_window_ms: int = 5_000,
    ):
        self._component = component
        self._adapter = adapter
        self._clock = clock
        self._health = health
        self._backoff = backoff
        self._after_connect = after_connect
        self._stable_window_ms = stable_window_ms

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            self._health.update(self._component, ComponentState.STARTING, "CONNECTING")
            connected_at: int | None = None
            try:
                await self._adapter.connect()
                if self._after_connect is not None:
                    await self._after_connect()
                connected_at = self._clock.monotonic_ms()
                self._health.update(self._component, ComponentState.ONLINE, "ONLINE")
                await _wait_for_disconnect_or_stop(self._adapter, stop)
            except PermanentAdapterError:
                self._health.update(self._component, ComponentState.FAILED, "PERMANENT_ERROR")
                return
            except TransientAdapterError:
                self._health.update(self._component, ComponentState.OFFLINE, "TRANSIENT_ERROR")
            except asyncio.CancelledError:
                raise
            except Exception:
                self._health.update(self._component, ComponentState.FAILED, "UNEXPECTED_ERROR")
                raise
            finally:
                await self._adapter.close()

            if stop.is_set():
                break
            if connected_at is not None:
                online_ms = self._clock.monotonic_ms() - connected_at
                if online_ms >= self._stable_window_ms:
                    self._backoff.reset()
                self._health.update(self._component, ComponentState.OFFLINE, "DISCONNECTED")
            delay_ms = self._backoff.next_delay_ms()
            await _sleep_or_stop(self._clock, delay_ms / 1000.0, stop)
        self._health.update(self._component, ComponentState.STOPPED, "STOPPED")


async def _wait_for_disconnect_or_stop(adapter: ManagedAdapter, stop: asyncio.Event) -> None:
    disconnected = asyncio.create_task(adapter.wait_until_disconnected())
    stopped = asyncio.create_task(stop.wait())
    done, pending = await asyncio.wait({disconnected, stopped}, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    for task in done:
        task.result()


async def _sleep_or_stop(clock: Clock, seconds: float, stop: asyncio.Event) -> None:
    sleeping = asyncio.create_task(clock.sleep(seconds))
    stopped = asyncio.create_task(stop.wait())
    done, pending = await asyncio.wait({sleeping, stopped}, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    for task in done:
        task.result()
