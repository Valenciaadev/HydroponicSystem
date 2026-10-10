"""Non-secret configuration for the separate human camera API session.

No environment file is loaded here. The application owns environment loading;
the caller must explicitly opt in with all three settings. Core login is unrelated.
"""
from dataclasses import dataclass
import re
from urllib.parse import urlsplit


def https_origin(url):
    """Reject ambiguous URLs before any credential can reach a transport."""
    try:
        parsed = urlsplit(url)
        port = parsed.port if parsed.port is not None else 443
        if (parsed.scheme != "https" or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment or "\\" in url
                or any(ord(char) <= 32 or ord(char) == 127 for char in url)
                or not 1 <= port <= 65535):
            raise ValueError
        host = parsed.hostname.encode("idna").decode("ascii").lower()
        return "https", host, port
    except (TypeError, ValueError, UnicodeError):
        raise ValueError("Se requiere una URL HTTPS válida, sin credenciales.") from None


@dataclass(frozen=True)
class CameraAPIConfig:
    base_url: str
    site_key: str
    relay_origin: str

    def __post_init__(self):
        https_origin(self.base_url)
        https_origin(self.relay_origin)
        if (not self.base_url.endswith("/api/v1")
                or urlsplit(self.relay_origin).path not in ("", "/")
                or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", self.site_key)):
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
