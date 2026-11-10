"""Lifecycle wiring in the existing camera process; ports remain explicit.

No capture/remote implementation is chosen here; the explicit local CLI supplies ports.
Local endpoint failure can degrade preview without stopping remote publication.
"""
import asyncio
import logging
from pathlib import Path

from ..adapters.unix_local_read import LocalIPCError
from .config import CameraConfig
from .domain import CameraConfigurationError
from .local_auth_client import UnixLocalCameraAuthClient, LocalCameraAuthError
from .runtime import CameraRuntime
from .unix_local_media import UnixLocalMediaServer
from .api_local_authority import APILocalAuthority
from .https_local_verifier import HttpsLocalCameraVerifier


_LOG = logging.getLogger('hydrobox_edge.camera.local')


def local_boot_id():
    return Path('/proc/sys/kernel/random/boot_id').read_text(encoding='ascii').strip()


class CameraAssembly:
    def __init__(self, config, *, control_plane, capture, publisher, clock, boot_loader=local_boot_id):
        if not isinstance(config, CameraConfig):
            raise ValueError('explicit camera settings required')
        self.config = config
        self._control, self._capture, self._publisher, self._clock = control_plane, capture, publisher, clock
        self._boot_loader = boot_loader
        self.runtime = self.local_media = self._auth = None
        self._api_auth = None
        self.local_error_code = None
        self._used = False

    async def run(self, stop):
        if self._used:
            raise RuntimeError('camera assembly cannot be started twice')
        self._used = True
        try:
            if not self.config.enabled or stop.is_set():
                return
            if self.config.local_preview is not None:
                try:
                    settings = self.config.local_preview
                    self._auth = UnixLocalCameraAuthClient(path=settings.auth_socket_path,
                        server_uid=settings.auth_server_uid, site_key=self.config.site_id, device_key=self.config.device_id)
                    options = {}
                    if self.config.local_api_base_url is not None:
                        verifier = HttpsLocalCameraVerifier(self.config.local_api_base_url,
                            self.config.site_id, self.config.device_id, ca_file=self.config.local_api_ca_file)
                        self._api_auth = APILocalAuthority(verifier)
                        try:
                            await verifier.start()
                            options['api_authority'] = self._api_auth
                        except (LocalCameraAuthError, OSError, ValueError):
                            await self._api_auth.close()
                            self._api_auth = None
                            _LOG.warning({'event': 'camera.local_api.unavailable', 'detail_code': 'API_AUTH_UNAVAILABLE'})
                    self.local_media = UnixLocalMediaServer(path=settings.socket_path, allowed_uids=settings.viewer_uids,
                        auth_client=self._auth, boot_id=self._boot_loader(),
                        site_key=self.config.site_id, device_key=self.config.device_id, **options)
                    await self.local_media.start()
                except (LocalIPCError, OSError, ValueError):
                    await self._close_local()
                    self.local_media = self._auth = None
                    self.local_error_code = 'LOCAL_PREVIEW_UNAVAILABLE'
                    _LOG.warning({'event': 'camera.local.unavailable', 'detail_code': self.local_error_code})
                    if self.config.adapter == 'local':
                        raise CameraConfigurationError('camera.local_preview_unavailable') from None
            if stop.is_set():
                return
            self.runtime = CameraRuntime(control_plane=self._control, capture=self._capture,
                publisher=self._publisher, clock=self._clock, poll_seconds=self.config.poll_seconds,
                local_preview=self.local_media)
            await self.runtime.run(stop)
        finally:
            cleanup = asyncio.create_task(self._close(), name='camera-composition-cleanup')
            cancelled = False
            while not cleanup.done():
                try:
                    await asyncio.shield(cleanup)
                except asyncio.CancelledError:
                    cancelled = True
            cleanup.result()
            if cancelled:
                raise asyncio.CancelledError()

    async def _close_local(self):
        if self.local_media is not None:
            await self.local_media.close()  # owns its auth client
        elif self._auth is not None:
            await self._auth.close()
            if self._api_auth is not None:
                await self._api_auth.close()

    async def _close(self):
        try:
            if self.runtime is not None:
                await self.runtime.close()  # drains native work even after repeated cancellation
        finally:
            await self._close_local()
