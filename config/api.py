"""Non-secret settings for Desktop's shared API identity; never loads .env."""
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
class APIConfig:
    base_url: str
    site_key: str

    def __post_init__(self):
        https_origin(self.base_url)
        if (not self.base_url.endswith("/api/v1")
                or not isinstance(self.site_key, str)
                or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", self.site_key)):
            raise ValueError("Configuración API inválida.")

    @property
    def password_recovery_url(self):
        # The same Laravel application owns the existing Web password broker.
        # Keep a deployment prefix, without adding email, tokens or credentials.
        return self.base_url[:-len('/api/v1')] + '/forgot-password'

    @classmethod
    def from_environment(cls, environ):
        values = [str(environ.get(name, "")).strip() for name in
                  ("HYDROBOX_API_BASE_URL", "HYDROBOX_API_SITE_KEY")]
        if not any(values):
            return None
        if not all(values):
            raise ValueError("Falta completar la configuración API.")
        return cls(*values)
