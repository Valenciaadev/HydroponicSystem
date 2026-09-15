"""Bounded orchestration for independently supervised Edge components."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Protocol

from .bootstrap import EdgeResources
from .domain.errors import EdgeError, RateLimitedError, TransientAdapterError
from .ports.clock import Clock


class RuntimeFailure(EdgeError):
    """A runtime component stopped unexpectedly or shutdown could not drain."""


class RuntimeComponent(Protocol):
    async def run(self, stop: asyncio.Event) -> None: ...


class EdgeRuntime:
    def __init__(
        self,
        *,
        resources: EdgeResources,
        components: Mapping[str, RuntimeComponent],
        shutdown_timeout_seconds: float = 3.0,
    ):
        if shutdown_timeout_seconds <= 0:
            raise ValueError("runtime shutdown timeout must be positive")
        self._resources = resources
        self._components = dict(components)
        self._shutdown_timeout = shutdown_timeout_seconds
        self._started = False

    async def run(self, stop: asyncio.Event) -> None:
        if self._started:
            raise RuntimeFailure("Edge runtime cannot be started twice")
        self._started = True
        try:
            self._resources.store.append_journal(
                "runtime.started", {"components": sorted(self._components)}
            )
        except BaseException:
            self._resources.close()
            raise
        tasks = {
            name: asyncio.create_task(component.run(stop), name=f"edge-{name}")
            for name, component in self._components.items()
        }
        stop_waiter = asyncio.create_task(stop.wait(), name="edge-stop-waiter")
        failure: BaseException | None = None
        try:
            done, _ = await asyncio.wait(
                {*tasks.values(), stop_waiter}, return_when=asyncio.FIRST_COMPLETED
            )
            if stop_waiter not in done:
                for name, task in tasks.items():
                    if task in done:
                        try:
                            task.result()
                        except BaseException as error:
                            failure = error
                        else:
                            failure = RuntimeFailure(
                                f"runtime component {name} stopped unexpectedly"
                            )
                        break
        except BaseException as error:
            failure = error
        finally:
            self._resources.health.begin_shutdown()
            stop.set()
            stop_waiter.cancel()
            await asyncio.gather(stop_waiter, return_exceptions=True)
            try:
                drained = await asyncio.wait_for(
                    asyncio.gather(*tasks.values(), return_exceptions=True),
                    timeout=self._shutdown_timeout,
                )
                if failure is None:
                    failure = next(
                        (
                            result for result in drained
                            if isinstance(result, BaseException)
                            and not isinstance(result, asyncio.CancelledError)
                        ),
                        None,
                    )
            except asyncio.TimeoutError:
                for task in tasks.values():
                    task.cancel()
                await asyncio.gather(*tasks.values(), return_exceptions=True)
                if failure is None:
                    failure = RuntimeFailure("runtime shutdown exceeded its deadline")
            try:
                self._resources.store.append_journal(
                    "runtime.stopped", {"clean": failure is None}
                )
            finally:
                self._resources.close()
        if failure is not None:
            raise failure


class SyncWorker:
    def __init__(self, *, coordinator, clock: Clock, interval_ms: int = 250):
        if type(interval_ms) is not int or interval_ms < 10:
            raise ValueError("sync interval must be at least 10 ms")
        self._coordinator = coordinator
        self._clock = clock
        self._interval_ms = interval_ms

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                await self._coordinator.flush_once()
            except TransientAdapterError:
                pass
            await _sleep_or_stop(self._clock, stop, self._interval_ms)


class CatchUpWorker:
    def __init__(
        self, *, coordinator, clock: Clock, backoff, interval_ms: int = 1_000
    ):
        if type(interval_ms) is not int or interval_ms < 100:
            raise ValueError("catch-up interval must be at least 100 ms")
        self._coordinator = coordinator
        self._clock = clock
        self._backoff = backoff
        self._interval_ms = interval_ms

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            delay_ms = self._interval_ms
            try:
                await self._coordinator.pull_once(now=self._clock.now_utc())
                self._backoff.reset()
            except RateLimitedError as error:
                delay_ms = (
                    self._backoff.next_delay_ms()
                    if error.retry_after_seconds is None
                    else min(
                        900_000,
                        max(self._interval_ms, error.retry_after_seconds * 1_000),
                    )
                )
            except TransientAdapterError:
                delay_ms = self._backoff.next_delay_ms()
            await _sleep_or_stop(self._clock, stop, delay_ms)


class CommandRecoveryWorker:
    def __init__(self, *, coordinator, link, clock: Clock, interval_ms: int = 250):
        if type(interval_ms) is not int or interval_ms < 10:
            raise ValueError("command recovery interval must be at least 10 ms")
        self._coordinator = coordinator
        self._link = link
        self._clock = clock
        self._interval_ms = interval_ms

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            if self._link.ready:
                try:
                    await self._coordinator.recover_pending()
                except TransientAdapterError:
                    pass
            await _sleep_or_stop(self._clock, stop, self._interval_ms)


class MqttRecoveryWorker:
    def __init__(self, *, ingress, clock: Clock, interval_ms: int = 250):
        if type(interval_ms) is not int or interval_ms < 10:
            raise ValueError("MQTT recovery interval must be at least 10 ms")
        self._ingress = ingress
        self._clock = clock
        self._interval_ms = interval_ms

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            await self._ingress.recover_pending()
            await _sleep_or_stop(self._clock, stop, self._interval_ms)


async def _sleep_or_stop(clock: Clock, stop: asyncio.Event, milliseconds: int) -> None:
    sleeping = asyncio.create_task(clock.sleep(milliseconds / 1000.0))
    stopping = asyncio.create_task(stop.wait())
    try:
        await asyncio.wait({sleeping, stopping}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in (sleeping, stopping):
            if not task.done():
                task.cancel()
        await asyncio.gather(sleeping, stopping, return_exceptions=True)
