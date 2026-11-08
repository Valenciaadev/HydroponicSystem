"""Bounded orchestration for independently supervised Edge components."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import logging
from typing import Protocol

from .bootstrap import EdgeResources
from .domain.errors import AuthenticationError, EdgeError, PermanentAdapterError, RateLimitedError, RemoteProtocolViolation, TransientAdapterError
from .domain.automation_planning import CalendarClockUnavailable
from .health import ComponentState, HealthMonitor
from .ports.clock import Clock


_SYNC_LOG = logging.getLogger("hydrobox_edge.sync")
_CALENDAR_LOG = logging.getLogger('hydrobox_edge.automations')
_REMOTE_LOG = logging.getLogger('hydrobox_edge.remote')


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
    def __init__(
        self,
        *,
        coordinator,
        clock: Clock,
        health: HealthMonitor | None = None,
        interval_ms: int = 250,
        retention=None,
    ):
        if type(interval_ms) is not int or interval_ms < 10:
            raise ValueError("sync interval must be at least 10 ms")
        self._coordinator = coordinator
        self._clock = clock
        self._health = health
        self._interval_ms = interval_ms
        self._retry_band = 0
        self._retention = retention

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                result = await self._coordinator.flush_once()
            except RemoteProtocolViolation:
                _remote_response_state(self._health, 'sync', invalid=True)
                self._observe_retry(self._coordinator.last_retry_attempts)
            except TransientAdapterError:
                self._observe_retry(self._coordinator.last_retry_attempts)
            except PermanentAdapterError as error:
                await _hold_remote_failure(stop, self._health, 'sync', error)
                return
            else:
                self._observe_result(result)
                if result.attempted:
                    _remote_response_state(self._health, 'sync', invalid=False)
            if self._retention is not None and not stop.is_set():
                await self._retention.tick(stop)
            await _sleep_or_stop(self._clock, stop, self._interval_ms)

    def _observe_retry(self, attempts: int) -> None:
        band = 2 if attempts >= 100 else 1 if attempts >= 10 else 0
        if band == 0:
            return
        if self._health is not None:
            state = ComponentState.FAILED if band == 2 else ComponentState.DEGRADED
            detail = "SYNC_RETRY_ERROR" if band == 2 else "SYNC_RETRYING"
            self._health.update("central_api", state, detail)
        if band > self._retry_band:
            log = _SYNC_LOG.error if band == 2 else _SYNC_LOG.warning
            log({"event": "sync.retry_threshold", "attempts": attempts})
        self._retry_band = max(self._retry_band, band)

    def _observe_result(self, result) -> None:
        if result.rejected:
            _SYNC_LOG.warning(
                {
                    "event": "sync.receipts_rejected",
                    "attempted": result.attempted,
                    "rejected": result.rejected,
                }
            )
        if result.attempted and self._retry_band:
            if self._health is not None:
                self._health.update("central_api", ComponentState.ONLINE, "ONLINE")
            _SYNC_LOG.info({"event": "sync.recovered"})
            self._retry_band = 0


class CatchUpWorker:
    def __init__(
        self, *, coordinator, clock: Clock, backoff, interval_ms: int = 1_000,
        health: HealthMonitor | None = None, health_component: str = 'central_feed',
    ):
        if type(interval_ms) is not int or interval_ms < 100:
            raise ValueError("catch-up interval must be at least 100 ms")
        self._coordinator = coordinator
        self._clock = clock
        self._backoff = backoff
        self._interval_ms = interval_ms
        self._health = health
        self._health_component = health_component

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            delay_ms = self._interval_ms
            try:
                await self._coordinator.pull_once(now=self._clock.now_utc())
                self._backoff.reset()
                _remote_response_state(self._health, self._health_component, invalid=False)
            except RemoteProtocolViolation:
                _remote_response_state(self._health, self._health_component, invalid=True)
                delay_ms = self._backoff.next_delay_ms()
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
            except PermanentAdapterError as error:
                await _hold_remote_failure(stop, self._health, self._health_component, error)
                return
            await _sleep_or_stop(self._clock, stop, delay_ms)


class CommandRecoveryWorker:
    def __init__(self, *, coordinator, link, clock: Clock, interval_ms: int = 250,
                 calendar_runner=None, calendar_interval_ms: int = 1000):
        if type(interval_ms) is not int or interval_ms < 10:
            raise ValueError("command recovery interval must be at least 10 ms")
        if type(calendar_interval_ms) is not int or calendar_interval_ms < 100:
            raise ValueError('calendar interval must be at least 100 ms')
        self._coordinator = coordinator
        self._link = link
        self._clock = clock
        self._interval_ms = interval_ms
        self._calendar_runner = calendar_runner
        self._calendar_interval_ms = calendar_interval_ms
        self._next_calendar_ms = None
        self._calendar_clock_blocked = False

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            self._coordinator.expire_local_authorities()
            if self._link.ready:
                try:
                    await self._coordinator.recover_pending()
                except TransientAdapterError:
                    pass
                else:
                    if (self._calendar_runner is not None and not stop.is_set()
                            and (self._next_calendar_ms is None or self._clock.monotonic_ms() >= self._next_calendar_ms)):
                        try:
                            await self._calendar_runner.tick()
                        except CalendarClockUnavailable:
                            if not self._calendar_clock_blocked:
                                _CALENDAR_LOG.warning({'event': 'automations.clock_unavailable'})
                            self._calendar_clock_blocked = True
                        else:
                            if self._calendar_clock_blocked:
                                _CALENDAR_LOG.info({'event': 'automations.clock_recovered'})
                            self._calendar_clock_blocked = False
                        finally:
                            self._next_calendar_ms = self._clock.monotonic_ms() + self._calendar_interval_ms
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


class SmartRuleWorker:
    def __init__(self, *, runner, clock: Clock, interval_ms: int = 1_000):
        if type(interval_ms) is not int or interval_ms < 100:
            raise ValueError("Smart Rule interval must be at least 100 ms")
        self._runner = runner
        self._clock = clock
        self._interval_ms = interval_ms

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                await self._runner.tick()
            except TransientAdapterError:
                pass
            await _sleep_or_stop(self._clock, stop, self._interval_ms)


def _remote_response_state(health: HealthMonitor | None, component: str, *, invalid: bool) -> None:
    previous = None if health is None else health.snapshot().components.get(component)
    was_invalid = previous is not None and previous.detail_code == 'REMOTE_RESPONSE_INVALID'
    if invalid:
        if health is not None:
            health.update(component, ComponentState.DEGRADED, 'REMOTE_RESPONSE_INVALID')
        if not was_invalid:
            _REMOTE_LOG.warning({'event': 'remote.response_invalid', 'component': component})
    elif was_invalid:
        health.update(component, ComponentState.ONLINE, 'ONLINE')
        _REMOTE_LOG.info({'event': 'remote.response_recovered', 'component': component})


async def _hold_remote_failure(stop: asyncio.Event, health: HealthMonitor | None, component: str, error: PermanentAdapterError) -> None:
    detail = 'REMOTE_AUTH_REQUIRED' if isinstance(error, AuthenticationError) else 'REMOTE_INTERVENTION_REQUIRED'
    if health is not None:
        health.update(component, ComponentState.FAILED, detail)
    _REMOTE_LOG.error({'event': 'remote.intervention_required', 'component': component, 'detail_code': detail})
    await stop.wait()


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
