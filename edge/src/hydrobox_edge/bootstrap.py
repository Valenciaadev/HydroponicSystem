"""Fail-closed construction of resources that are safe before I/O starts."""

from __future__ import annotations

from dataclasses import dataclass

from .adapters.sqlite import SQLiteEventStore
from .config import EdgeConfig
from .health import ComponentState, HealthMonitor
from .logging import configure_logging


@dataclass
class EdgeResources:
    config: EdgeConfig
    store: SQLiteEventStore
    health: HealthMonitor

    def close(self) -> None:
        self.health.begin_shutdown()
        self.store.close()


def bootstrap_resources(config: EdgeConfig) -> EdgeResources:
    """Open only the durable store; transports are built by the runtime later."""

    configure_logging(config.log_level, config.log_format)
    health = HealthMonitor()
    health.update("store", ComponentState.STARTING, "STORE_STARTING")
    store = SQLiteEventStore(config.database_path)
    store.open()
    health.update("store", ComponentState.ONLINE, "STORE_OK")
    health.update("serial", ComponentState.STARTING, "SERIAL_NOT_STARTED")
    health.update("remote", ComponentState.STARTING, "REMOTE_NOT_STARTED")
    return EdgeResources(config=config, store=store, health=health)
