"""Optional read component in the existing Edge owner, not another daemon.

Endpoint failure is isolated from cultivation. Real credential/directory
provisioning is deliberately absent. All cleanup finishes before the owner
can release its store, including a hash already started when shutdown occurs.
"""
from __future__ import annotations

import asyncio
import logging

from .adapters.local_password import ScryptRecoveryHasher
from .adapters.unix_local_read import UnixLocalReadServer
from .application.local_recovery import LocalRecoveryAccess
from .config import LocalReadConfig
from .health import ComponentState, HealthMonitor
from .ports.clock import Clock
from .ports.local_recovery import RecoveryStore
from .ports.local_snapshot import LocalSnapshotSource
from .runtime import RuntimeFailure


_LOG = logging.getLogger("hydrobox_edge.local_read")


class LocalReadWorker:
    def __init__(self, *, config: LocalReadConfig, store: RecoveryStore,
                 source: LocalSnapshotSource, clock: Clock, health: HealthMonitor):
        self._config, self._store, self._source = config, store, source
        self._clock, self._health = clock, health
        self._access = self._server = None
        self._started = False

    async def run(self, stop: asyncio.Event) -> None:
        if self._started:
            raise RuntimeFailure("local read component cannot be started twice")
        self._started = True
        try:
            if not stop.is_set():
                try:
                    if self._store.recovery_state() is None:
                        self._health.update("local_read", ComponentState.OFFLINE, "LOCAL_READ_UNPROVISIONED")
                    else:
                        self._access = LocalRecoveryAccess(
                            store=self._store, clock=self._clock, hasher=ScryptRecoveryHasher())
                        self._server = UnixLocalReadServer(path=self._config.socket_path,
                            allowed_uids=self._config.allowed_uids, access=self._access, source=self._source)
                        await self._server.start()
                        self._health.update("local_read", ComponentState.ONLINE, "LOCAL_READ_READY")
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
                raise RuntimeFailure("local read cleanup failed") from None
            else:
                self._health.update("local_read", ComponentState.STOPPED, "LOCAL_READ_STOPPED")
            if cancelled:
                raise asyncio.CancelledError()

    async def _close(self):
        try:
            if self._server is not None:
                await self._server.close()
        finally:
            if self._access is not None:
                await self._access.aclose()
