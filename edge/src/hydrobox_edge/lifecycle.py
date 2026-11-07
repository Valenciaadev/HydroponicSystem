"""Cancelable adapter supervision with bounded retries and observable state."""

from __future__ import annotations

import asyncio
import math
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
        operation_timeout_seconds: float = 3.0,
        close_timeout_seconds: float = 3.0,
        isolate_permanent_failure: bool = False,
    ):
        if any(not math.isfinite(value) or value <= 0 for value in (operation_timeout_seconds, close_timeout_seconds)):
            raise ValueError("adapter timeouts must be finite and positive")
        if type(isolate_permanent_failure) is not bool:
            raise ValueError('permanent failure isolation must be explicit')
        self._isolate_permanent_failure = isolate_permanent_failure
        self._component = component
        self._adapter = adapter
        self._clock = clock
        self._health = health
        self._backoff = backoff
        self._after_connect = after_connect
        self._stable_window_ms = stable_window_ms
        self._operation_timeout_seconds = operation_timeout_seconds
        self._close_timeout_seconds = close_timeout_seconds

    async def run(self, stop: asyncio.Event) -> None:
        try:
            await self._run(stop)
        except asyncio.CancelledError:
            self._health.update(self._component, ComponentState.STOPPED, "CANCELLED")
            raise

    async def _run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            self._health.update(self._component, ComponentState.STARTING, "CONNECTING")
            connected_at: int | None = None
            permanent_failure = False
            try:
                if not await _operation_or_stop(self._adapter.connect(), stop, self._operation_timeout_seconds):
                    break
                if self._after_connect is not None:
                    if not await _operation_or_stop(self._after_connect(), stop, self._operation_timeout_seconds):
                        break
                connected_at = self._clock.monotonic_ms()
                self._health.update(self._component, ComponentState.ONLINE, "ONLINE")
                await _operation_or_stop(self._adapter.wait_until_disconnected(), stop)
            except PermanentAdapterError:
                self._health.update(self._component, ComponentState.FAILED, "PERMANENT_ERROR")
                if not self._isolate_permanent_failure:
                    return
                permanent_failure = True
            except TransientAdapterError:
                self._health.update(self._component, ComponentState.OFFLINE, "TRANSIENT_ERROR")
            except asyncio.TimeoutError:
                self._health.update(self._component, ComponentState.OFFLINE, "OPERATION_TIMEOUT")
            except asyncio.CancelledError:
                raise
            except Exception:
                self._health.update(self._component, ComponentState.FAILED, "UNEXPECTED_ERROR")
                raise
            finally:
                try:
                    # Own cleanup with the same cancellation-safe primitive as
                    # connect/wait; wait_for can lose a simultaneous cancel on 3.10.
                    await _operation_or_stop(self._adapter.close(), asyncio.Event(), self._close_timeout_seconds)
                except Exception:
                    # Never reconnect when cleanup failed: there may still be
                    # an owner of the transport. Surface the failure safely.
                    self._health.update(self._component, ComponentState.FAILED, "CLEANUP_FAILED")
                    raise

            if permanent_failure:
                # Cleanup completed first. Hold only this remote component;
                # no reconnect storm, credential fallback or local-owner exit.
                await stop.wait()
                break
            if stop.is_set():
                break
            if connected_at is not None:
                online_ms = self._clock.monotonic_ms() - connected_at
                if online_ms >= self._stable_window_ms:
                    self._backoff.reset()
                self._health.update(self._component, ComponentState.OFFLINE, "DISCONNECTED")
            delay_ms = self._backoff.next_delay_ms()
            await _operation_or_stop(self._clock.sleep(delay_ms / 1000.0), stop)
        self._health.update(self._component, ComponentState.STOPPED, "STOPPED")


async def _operation_or_stop(
    operation: Awaitable[None], stop: asyncio.Event, timeout: float | None = None
) -> bool:
    """Own and drain both children on success, stop, timeout, or cancellation.

    Adapters must implement cooperative cancellation and idempotent close.
    The timeout bounds cooperative I/O; it cannot kill blocking native code.
    """
    running = asyncio.ensure_future(operation)
    stopped = asyncio.create_task(stop.wait())
    tasks = {running, stopped}
    try:
        done, _ = await asyncio.wait(tasks, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
        if not done:
            raise asyncio.TimeoutError("adapter operation timed out")
        if stop.is_set():
            return False
        running.result()
        return True
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
