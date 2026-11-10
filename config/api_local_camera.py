"""Explicit native playback on the existing API login; no recovery credentials."""
from dataclasses import dataclass
import re

from config.api import APIConfig
from config.local_read import _endpoint


@dataclass(frozen=True)
class APILocalCameraConfig(APIConfig):
    device_key: str
    socket_path: str
    server_uid: int

    def __post_init__(self):
        super().__post_init__()
        _endpoint(self.socket_path, self.server_uid)
        if (not re.fullmatch(r'[a-z][a-z0-9_-]{2,63}', self.site_key)
                or type(self.device_key) is not str
                or not re.fullmatch(r'[a-z][a-z0-9_-]{2,63}', self.device_key)):
            raise ValueError('Configuración de cámara local con API inválida.')

    @classmethod
    def from_environment(cls, values, api, local):
        device = values.get('HYDROBOX_API_LOCAL_CAMERA_DEVICE_KEY', '')
        if device == '':
            return None
        if (not isinstance(api, APIConfig) or local is None or not local.camera_enabled
                or type(device) is not str):
            raise ValueError('Completa API, dispositivo y endpoint de cámara local.')
        return cls(api.base_url, api.site_key, device, local.camera_socket_path, local.camera_server_uid)
