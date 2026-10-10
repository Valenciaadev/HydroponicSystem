"""HTTPS API v1 adapter. No Core identity, persistence, logging or media capture."""
from dataclasses import dataclass, field
from datetime import datetime
import json
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import (HTTPRedirectHandler, HTTPSHandler, ProxyHandler,
                            Request, build_opener)
from uuid import UUID

from config.camera_api import https_origin


class CameraAPIError(Exception):
    """Public diagnostics never include response text, URLs or credentials."""
    def __init__(self, code="unavailable"):
        self.code = code
        messages = {
            "unauthorized": "La sesión API no es válida. Vuelve a iniciar sesión.",
            "forbidden": "La cuenta API no tiene acceso a la cámara de este sitio.",
            "conflict": "No se pudo abrir la cámara. Cierra otras sesiones y reintenta.",
            "invalid_response": "La API respondió con datos de cámara no válidos.",
            "cancelled": "La conexión de cámara fue cancelada.",
            "unavailable": "No se pudo conectar de forma segura con la API de cámara.",
        }
        super().__init__(messages.get(code, messages["unavailable"]))


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if fp is not None:
            fp.close()
        raise CameraAPIError("unavailable")


class HTTPSJSONTransport:
    MAX_BYTES = 65536

    def __init__(self, base_url, opener=None):
        self.origin = https_origin(base_url)
        # Default CA verification; never disable hostname/certificate checks.
        # Explicitly do not inherit proxy URLs/credentials from process env.
        self._opener = opener or build_opener(
            ProxyHandler({}), _NoRedirects(),
            HTTPSHandler(context=ssl.create_default_context()),
        )

    def request(self, method, url, payload=None, bearer=None, headers=None,
                expected=200):
        deadline = time.monotonic() + 15
        try:
            if https_origin(url) != self.origin:
                raise ValueError
            request_headers = {"Accept": "application/json", **(headers or {})}
            if bearer is not None:
                request_headers["Authorization"] = "Bearer " + _secret(bearer)
            body = None
            if payload is not None:
                body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
                request_headers["Content-Type"] = "application/json"
            req = Request(url, data=body, headers=request_headers, method=method)
            with self._opener.open(req, timeout=8) as response:
                if response.status != expected:
                    raise CameraAPIError(_status_code(response.status))
                chunks, size = [], 0
                # read1 limits each socket read; a trickling response cannot keep
                # renewing the inactivity timeout indefinitely. Deadline is
                # checked between reads (one extra <=8 s read may elapse).
                while True:
                    if time.monotonic() >= deadline:
                        raise CameraAPIError("unavailable")
                    chunk = response.read1(min(4096, self.MAX_BYTES + 1 - size))
                    if not chunk:
                        break
                    chunks.append(chunk)
                    size += len(chunk)
                    if size > self.MAX_BYTES:
                        raise CameraAPIError("invalid_response")
                raw = b"".join(chunks)
                if expected == 204:
                    if raw:
                        raise CameraAPIError("invalid_response")
                    return None
                if response.headers.get_content_type() != "application/json":
                    raise CameraAPIError("invalid_response")
                envelope = json.loads(raw)
                if (not isinstance(envelope, dict) or not isinstance(envelope.get("data"), dict)
                        or not isinstance(envelope.get("meta"), dict)
                        or envelope["meta"].get("api_version") != "1"):
                    raise CameraAPIError("invalid_response")
                _uuid(envelope["meta"].get("request_id"))
                return envelope["data"]
        except HTTPError as error:
            error.close()
            raise CameraAPIError(_status_code(error.code)) from None
        except CameraAPIError:
            raise
        except Exception:
            # Includes TLS, timeout, malformed URL/JSON and injected transport failures.
            raise CameraAPIError("unavailable") from None


def _status_code(status):
    return {401: "unauthorized", 403: "forbidden", 404: "forbidden",
            409: "conflict", 422: "invalid_response"}.get(status, "unavailable")


def _text(value, maximum=256):
    if (not isinstance(value, str) or not value.strip() or len(value) > maximum
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise CameraAPIError("invalid_response")
    return value


def _secret(value):
    token = _text(value, 8192)
    if not token.isascii() or any(char.isspace() for char in token):
        raise CameraAPIError("invalid_response")
    return token


def _uuid(value):
    text = _text(value, 36)
    try:
        result = str(UUID(text))
        if result != text.lower():
            raise ValueError
        return result
    except ValueError:
        raise CameraAPIError("invalid_response") from None


def _expiry(value):
    try:
        value = _text(value, 40)
        if not value.endswith("Z"):
            raise ValueError
        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if date.tzinfo is None:
            raise ValueError
        return date.timestamp()
    except ValueError:
        raise CameraAPIError("invalid_response") from None


@dataclass(frozen=True)
class TokenPair:
    access_token: str = field(repr=False)
    access_expires_at: float
    refresh_token: str = field(repr=False)
    refresh_expires_at: float


@dataclass(frozen=True)
class CameraPrincipal:
    principal_uuid: str
    name: str = field(repr=False)
    email: str = field(repr=False)
    role_key: str
    site_keys: tuple
    scopes: tuple


@dataclass(frozen=True)
class CameraGrant:
    session_uuid: str
    site_key: str
    playback_url: str = field(repr=False)
    access_token: str = field(repr=False)
    expires_at: float
    status: str


class CameraAPI:
    def __init__(self, config, transport=None):
        self.config = config
        self.transport = transport or HTTPSJSONTransport(config.base_url)

    def _call(self, method, path, **kwargs):
        try:
            return self.transport.request(method, self.config.base_url + "/" + path, **kwargs)
        except CameraAPIError:
            raise
        except Exception:
            raise CameraAPIError("unavailable") from None

    @staticmethod
    def _tokens(data):
        try:
            if (data["token_type"] != "Bearer"
                    or len(_secret(data["access_token"])) < 32
                    or len(_secret(data["refresh_token"])) < 32):
                raise CameraAPIError("invalid_response")
            return TokenPair(_secret(data["access_token"]), _expiry(data["access_expires_at"]),
                             _secret(data["refresh_token"]), _expiry(data["refresh_expires_at"]))
        except (KeyError, TypeError):
            raise CameraAPIError("invalid_response") from None

    def issue(self, email, password):
        _text(email)
        _text(password, 4096)
        return self._tokens(self._call("POST", "auth/token", payload={
            "email": email, "password": password, "device_name": "HydroBox Desktop cámara",
        }))

    def refresh(self, token):
        return self._tokens(self._call("POST", "auth/refresh",
                                      payload={"refresh_token": _secret(token)}))

    def principal(self, access):
        data = self._call("GET", "me", bearer=_secret(access))
        try:
            if (data["principal_type"] != "user" or data["status_key"] != "active"
                    or data["role_key"] not in ("administrator", "operator")
                    or not isinstance(data["site_keys"], list)
                    or not isinstance(data["scopes"], list)
                    or self.config.site_key not in data["site_keys"]
                    or not {"profile:read", "camera:read"}.issubset(data["scopes"])):
                raise CameraAPIError("forbidden")
            return CameraPrincipal(_uuid(data["principal_uuid"]), _text(data["name"]),
                                   _text(data["email"]), data["role_key"],
                                   tuple(_text(x) for x in data["site_keys"]),
                                   tuple(_text(x) for x in data["scopes"]))
        except (KeyError, TypeError):
            raise CameraAPIError("invalid_response") from None

    def create(self, access, idempotency_key):
        path = "sites/" + self.config.site_key + "/camera-sessions"
        data = self._call("POST", path, bearer=_secret(access), expected=201,
                          headers={"Idempotency-Key": _uuid(idempotency_key)})
        try:
            session_uuid = _uuid(data["session_uuid"])
            playback = _text(data["playback_url"], 2048)
            if (data["site_key"] != self.config.site_key
                    or data["transport"] != "webrtc-whep"
                    or data["status"] != "requested"
                    or len(_secret(data["access_token"])) < 32
                    or https_origin(playback) != https_origin(self.config.relay_origin)
                    or not urlsplit(playback).path.endswith(
                        "/whep/sites/" + self.config.site_key + "/" + session_uuid)):
                raise CameraAPIError("invalid_response")
            return CameraGrant(session_uuid, self.config.site_key, playback,
                               _secret(data["access_token"]), _expiry(data["expires_at"]),
                               data["status"])
        except (KeyError, TypeError, ValueError):
            raise CameraAPIError("invalid_response") from None

    def close(self, access, session_uuid):
        self._call("DELETE", "sites/" + self.config.site_key + "/camera-sessions/"
                   + _uuid(session_uuid), bearer=_secret(access), expected=204)

    def logout(self, access):
        self._call("POST", "auth/logout", bearer=_secret(access), expected=204)
