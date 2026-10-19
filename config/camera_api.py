"""Camera media settings; shared HTTPS/site validation lives in config.api.

Existing camera opt-in remains unchanged until the single-login composition
root is migrated. No environment file or credential is loaded here.
"""
from dataclasses import dataclass
from urllib.parse import urlsplit

from config.api import APIConfig, https_origin


@dataclass(frozen=True)
class CameraAPIConfig(APIConfig):
    relay_origin: str

    def __post_init__(self):
        super().__post_init__()
        https_origin(self.relay_origin)
        if urlsplit(self.relay_origin).path not in ("", "/"):
            raise ValueError("Configuración de cámara API inválida.")

    @classmethod
    def from_environment(cls, environ):
        names = ("HYDROBOX_CAMERA_API_BASE_URL", "HYDROBOX_CAMERA_SITE_KEY",
                 "HYDROBOX_CAMERA_RELAY_ORIGIN")
        values = [str(environ.get(name, "")).strip() for name in names]
        if not any(values):
            return None
        if not all(values):
            raise ValueError("Falta completar la configuración de cámara API.")
        return cls(*values)
