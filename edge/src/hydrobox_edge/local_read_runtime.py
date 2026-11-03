"""Optional local read/admin component in the existing Edge, not another daemon.

Endpoint failure is isolated from cultivation. No automatic credential/directory
provisioning or real configuration changes. All cleanup finishes before the owner
can release its store, including a hash already started when shutdown occurs.
"""
from __future__ import annotations

import asyncio
import logging

from .adapters.local_password import ScryptRecoveryHasher
from .adapters.unix_local_read import UnixLocalReadServer
from .adapters.unix_local_admin import UnixLocalAdminServer
from .application.local_recovery import LocalRecoveryAccess
from .config import LocalAdminConfig, LocalReadConfig
from .health import ComponentState, HealthMonitor
from .ports.clock import Clock
from .ports.local_recovery import RecoveryStore
from .ports.local_snapshot import LocalSnapshotSource
from .runtime import RuntimeFailure


_LOG = logging.getLogger("hydrobox_edge.local_read")


class LocalReadWorker:
    def __init__(self, *, config: LocalReadConfig | None, store: RecoveryStore,
                 source: LocalSnapshotSource, clock: Clock, health: HealthMonitor,
                 admin_config: LocalAdminConfig | None = None, coordinator=None):
        self._config, self._store, self._source = config, store, source
        self._clock, self._health = clock, health
        self._access = self._server = None
        self._admin_config, self._admin_server = admin_config, None
        self._read_attempted = self._stopping = False
        self._stop = None
        self._started = False
        self._coordinator = coordinator

    async def run(self, stop: asyncio.Event) -> None:
        if self._started:
            raise RuntimeFailure("local read component cannot be started twice")
        self._started = True
        self._stop = stop
        try:
            if not stop.is_set():
                try:
                    provisioned = self._store.recovery_state() is not None
                    if not provisioned and self._config is not None:
                        self._health.update("local_read", ComponentState.OFFLINE, "LOCAL_READ_UNPROVISIONED")
                    if provisioned or self._admin_config is not None:
                        self._access = LocalRecoveryAccess(
                            store=self._store, clock=self._clock, hasher=ScryptRecoveryHasher())
                        if self._coordinator is not None:
                            self._coordinator.bind_local_recovery(self._access)
                    if self._admin_config is not None:
                        try:
                            self._admin_server = UnixLocalAdminServer(path=self._admin_config.socket_path,
                                access=self._access, on_provisioned=self._start_read)
                            await self._admin_server.start()
                            self._health.update("local_admin", ComponentState.ONLINE, "LOCAL_ADMIN_READY")
                        except Exception:
                            self._health.update("local_admin", ComponentState.FAILED, "LOCAL_ADMIN_UNAVAILABLE")
                            _LOG.warning({"event": "local.admin.unavailable", "detail_code": "LOCAL_ADMIN_UNAVAILABLE"})
                    if provisioned:
                        await self._start_read()
                except Exception:
                    # Never leak paths, credentials or provider errors, and do
                    # not turn a missing UI endpoint into a global stop/retry.
                    self._health.update("local_read", ComponentState.FAILED, "LOCAL_READ_UNAVAILABLE")
                    _LOG.warning({"event": "local.read.unavailable", "detail_code": "LOCAL_READ_UNAVAILABLE"})
                await stop.wait()
        finally:
            cleanup = asyncio.create_task(self._close(), name="edge-local-read-cleanup")
            cancelled = False
            try:
                while not cleanup.done():
                    try:
                        await asyncio.shield(cleanup)
                    except asyncio.CancelledError:
                        cancelled = True
                cleanup.result()
            except Exception:
                self._health.update("local_read", ComponentState.FAILED, "LOCAL_READ_CLEANUP_FAILED")
                if self._admin_config is not None:
                    self._health.update("local_admin", ComponentState.FAILED, "LOCAL_ADMIN_CLEANUP_FAILED")
                raise RuntimeFailure("local read cleanup failed") from None
            else:
                self._health.update("local_read", ComponentState.STOPPED, "LOCAL_READ_STOPPED")
                if self._admin_config is not None:
                    self._health.update("local_admin", ComponentState.STOPPED, "LOCAL_ADMIN_STOPPED")
            if cancelled:
                raise asyncio.CancelledError()

    async def _close(self):
        self._stopping = True
        try:
            if self._admin_server is not None:
                await self._admin_server.close()
        finally:
            try:
                if self._server is not None:
                    await self._server.close()
            finally:
                if self._access is not None:
                    await self._access.aclose()

    async def _start_read(self):
        if (self._config is None or self._read_attempted or self._stopping
                or (self._stop is not None and self._stop.is_set())):
            return
        self._read_attempted = True
        try:
            self._server = UnixLocalReadServer(path=self._config.socket_path,
                allowed_uids=self._config.allowed_uids, access=self._access, source=self._source,
                coordinator=self._coordinator)
            await self._server.start()
            self._health.update("local_read", ComponentState.ONLINE, "LOCAL_READ_READY")
        except Exception:
            self._health.update("local_read", ComponentState.FAILED, "LOCAL_READ_UNAVAILABLE")
            _LOG.warning({"event": "local.read.unavailable", "detail_code": "LOCAL_READ_UNAVAILABLE"})
