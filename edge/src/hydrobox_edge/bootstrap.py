"""Fail-closed construction of resources that are safe before I/O starts."""

from __future__ import annotations

from dataclasses import dataclass

from .adapters.sqlite import SQLiteEventStore
from .config import EdgeConfig, Environment
from .domain.errors import ConfigurationError
from .health import ComponentState, HealthMonitor
from .instance_lock import ProcessLock
from .logging import configure_logging
from .security import InsecurePermissionsError, ensure_private_directory


@dataclass
class EdgeResources:
    config: EdgeConfig
    store: SQLiteEventStore
    health: HealthMonitor
    process_lock: ProcessLock
    _closed: bool = False

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.health.begin_shutdown()
        try:
            self.store.close()
        finally:
            self.process_lock.release()


def bootstrap_resources(config: EdgeConfig) -> EdgeResources:
    """Open only the durable store; transports are built by the runtime later."""

    configure_logging(config.log_level, config.log_format)
    private_state = (config.environment is Environment.PRODUCTION
                     or config.local_read is not None or config.local_admin is not None)
    if private_state:
        try:
            ensure_private_directory(config.state_dir)
        except (OSError, InsecurePermissionsError) as error:
            raise ConfigurationError("edge state permissions are insecure") from error
    process_lock = ProcessLock(config.state_dir / ".hydrobox-edge.lock")
    process_lock.acquire()
    health = HealthMonitor()
    health.update("store", ComponentState.STARTING, "STORE_STARTING")
    store = SQLiteEventStore(config.database_path, private=private_state)
    try:
        store.open()
    except BaseException:
        process_lock.release()
        raise
    health.update("store", ComponentState.ONLINE, "STORE_OK")
    health.update("serial", ComponentState.STARTING, "SERIAL_NOT_STARTED")
    health.update("remote", ComponentState.STARTING, "REMOTE_NOT_STARTED")
    return EdgeResources(
        config=config, store=store, health=health, process_lock=process_lock
    )
