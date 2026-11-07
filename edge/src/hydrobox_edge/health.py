"""In-memory health aggregation without leaking paths or payloads."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Callable


class ComponentState(str, Enum):
    STARTING = "starting"
    ONLINE = "online"
    OFFLINE = "offline"
    DEGRADED = "degraded"
    FAILED = "failed"
    STOPPED = "stopped"


class RuntimeState(str, Enum):
    STARTING = "starting"
    READY = "ready"
    DEGRADED_REMOTE = "degraded_remote"
    DEGRADED_HARDWARE = "degraded_hardware"
    DEGRADED_STORAGE = "degraded_storage"
    STOPPING = "stopping"


@dataclass(frozen=True)
class ComponentHealth:
    state: ComponentState
    detail_code: str
    updated_at: datetime


@dataclass(frozen=True)
class HealthSnapshot:
    state: RuntimeState
    live: bool
    ready: bool
    generated_at: datetime
    components: dict[str, ComponentHealth]


class HealthMonitor:
    def __init__(self, now_utc: Callable[[], datetime] | None = None):
        self._now_utc = now_utc or (lambda: datetime.now(timezone.utc))
        self._components: dict[str, ComponentHealth] = {}
        self._stopping = False

    def update(self, component: str, state: ComponentState, detail_code: str) -> None:
        if not component or not detail_code:
            raise ValueError("component and detail_code are required")
        self._components[component] = ComponentHealth(state, detail_code, self._now_utc())

    def begin_shutdown(self) -> None:
        self._stopping = True

    def snapshot(self) -> HealthSnapshot:
        runtime_state, ready = self._derive_runtime_state()
        return HealthSnapshot(
            state=runtime_state,
            live=not self._stopping,
            ready=ready,
            generated_at=self._now_utc(),
            components=dict(self._components),
        )

    def _derive_runtime_state(self) -> tuple[RuntimeState, bool]:
        if self._stopping:
            return RuntimeState.STOPPING, False
        store = self._components.get("store")
        serial = self._components.get("serial")
        remote_components = [
            self._components[name]
            for name in ("message_bus", "central_api", "sync", "command_feed", "policy_feed", "central_feed")
            if name in self._components
        ]
        if not remote_components and "remote" in self._components:
            remote_components.append(self._components["remote"])
        if store is None or store.state is ComponentState.STARTING:
            return RuntimeState.STARTING, False
        if store.state is not ComponentState.ONLINE:
            return RuntimeState.DEGRADED_STORAGE, False
        if serial is None or serial.state is not ComponentState.ONLINE:
            return RuntimeState.DEGRADED_HARDWARE, False
        if not remote_components or any(
            component.state is not ComponentState.ONLINE
            for component in remote_components
        ):
            return RuntimeState.DEGRADED_REMOTE, True
        return RuntimeState.READY, True
