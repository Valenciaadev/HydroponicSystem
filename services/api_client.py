"""Shared human API v1 authentication; no Core IDs, persistence or Qt."""
from dataclasses import dataclass, field
from datetime import datetime
import json
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import (HTTPRedirectHandler, HTTPSHandler, ProxyHandler,
                            Request, build_opener)
from uuid import UUID

from config.api import https_origin


class APIError(Exception):
    """Public diagnostics never include response text, URLs or credentials."""
    def __init__(self, code="unavailable", *, http_status=None):
        self.code = code
        # Preserve only the bounded status, never the response body. Adapters
        # can distinguish an explicit validation rejection from lost I/O.
        self.http_status = http_status if type(http_status) is int and 100 <= http_status <= 599 else None
        messages = {
            "unauthorized": "La sesión API no es válida. Vuelve a iniciar sesión.",
            "forbidden": "La cuenta API no tiene acceso a este sitio.",
            "conflict": "No se pudo completar la operación por un conflicto.",
            "version_conflict": "El recurso cambió desde que fue leído. Revisa su estado antes de modificarlo.",
            "invalid_response": "La API respondió con datos no válidos.",
            "cancelled": "La operación API fue cancelada.",
            "unavailable": "No se pudo conectar de forma segura con la API.",
        }
        super().__init__(messages.get(code, messages["unavailable"]))


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if fp is not None:
            fp.close()
        raise APIError("unavailable")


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
                expected=200, collection=False, page=False, query=None):
        deadline = time.monotonic() + 15
        try:
            if collection and page:
                raise APIError("invalid_response")
            if https_origin(url) != self.origin:
                raise ValueError
            if query is not None:
                if (not isinstance(query, dict)
                        or any(not isinstance(key, str) or type(value) not in (str, int)
                               for key, value in query.items())):
                    raise APIError("invalid_response")
                # Origin/base validation stays strict (no query/fragment in
                # configured URLs). Only encoded query values are appended.
                url += "?" + urlencode(query)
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
                    raise APIError(_status_code(response.status), http_status=response.status)
                chunks, size = [], 0
                # read1 limits each socket read; a trickling response cannot keep
                # renewing the inactivity timeout indefinitely. Deadline is
                # checked between reads (one extra <=8 s read may elapse).
                while True:
                    if time.monotonic() >= deadline:
                        raise APIError("unavailable")
                    chunk = response.read1(min(4096, self.MAX_BYTES + 1 - size))
                    if not chunk:
                        break
                    chunks.append(chunk)
                    size += len(chunk)
                    if size > self.MAX_BYTES:
                        raise APIError("invalid_response")
                raw = b"".join(chunks)
                if expected == 204:
                    if raw:
                        raise APIError("invalid_response")
                    return None
                if response.headers.get_content_type() != "application/json":
                    raise APIError("invalid_response")
                envelope = json.loads(raw)
                data_type = list if collection or page else dict
                if (not isinstance(envelope, dict) or not isinstance(envelope.get("data"), data_type)
                        or not isinstance(envelope.get("meta"), dict)
                        or envelope["meta"].get("api_version") != "1"):
                    raise APIError("invalid_response")
                _uuid(envelope["meta"].get("request_id"))
                if page:
                    _page_parts(envelope)
                    return envelope
                if collection and (envelope["meta"].get("has_more", False) is not False
                                   or envelope["meta"].get("next_cursor") is not None):
                    # Catalog endpoints are complete arrays, not paginated feeds.
                    raise APIError("invalid_response")
                return envelope["data"]
        except HTTPError as error:
            error.close()
            raise APIError(_status_code(error.code), http_status=error.code) from None
        except APIError:
            raise
        except Exception:
            # Includes TLS, timeout, malformed URL/JSON and injected transport failures.
            raise APIError("unavailable") from None


def _status_code(status):
    return {401: "unauthorized", 403: "forbidden", 404: "forbidden",
            409: "conflict", 412: "version_conflict", 422: "invalid_response"}.get(status, "unavailable")


def _page_parts(envelope):
    """Validate v1 cursor metadata without treating a partial page as complete."""
    if (not isinstance(envelope, dict) or not isinstance(envelope.get("data"), list)
            or not isinstance(envelope.get("meta"), dict)):
        raise APIError("invalid_response")
    meta = envelope["meta"]
    if (set(meta) != {"api_version", "request_id", "has_more", "next_cursor"}
            or meta["api_version"] != "1" or type(meta["has_more"]) is not bool):
        raise APIError("invalid_response")
    _uuid(meta["request_id"])
    cursor = meta["next_cursor"]
    if meta["has_more"]:
        _text(cursor, 512)
        if not envelope["data"]:
            raise APIError("invalid_response")
    elif cursor is not None:
        raise APIError("invalid_response")
    return envelope["data"], meta["has_more"], cursor


def _text(value, maximum=256):
    if (not isinstance(value, str) or not value.strip() or len(value) > maximum
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise APIError("invalid_response")
    return value


def _secret(value):
    token = _text(value, 8192)
    if not token.isascii() or any(char.isspace() for char in token):
        raise APIError("invalid_response")
    return token


def _uuid(value):
    text = _text(value, 36)
    try:
        result = str(UUID(text))
        if result != text.lower():
            raise ValueError
        return result
    except ValueError:
        raise APIError("invalid_response") from None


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
        raise APIError("invalid_response") from None


@dataclass(frozen=True)
class TokenPair:
    access_token: str = field(repr=False)
    access_expires_at: float
    refresh_token: str = field(repr=False)
    refresh_expires_at: float


@dataclass(frozen=True)
class APIPrincipal:
    principal_uuid: str
    name: str = field(repr=False)
    email: str = field(repr=False)
    role_key: str
    site_keys: tuple
    scopes: tuple


class APIClient:
    DEVICE_NAME = "HydroBox Desktop"

    def __init__(self, config, transport=None):
        self.config = config
        self.transport = transport or HTTPSJSONTransport(config.base_url)

    def _call(self, method, path, **kwargs):
        try:
            return self.transport.request(method, self.config.base_url + "/" + path, **kwargs)
        except APIError:
            raise
        except Exception:
            raise APIError("unavailable") from None

    @staticmethod
    def _tokens(data):
        try:
            if (data["token_type"] != "Bearer"
                    or len(_secret(data["access_token"])) < 32
                    or len(_secret(data["refresh_token"])) < 32):
                raise APIError("invalid_response")
            return TokenPair(_secret(data["access_token"]), _expiry(data["access_expires_at"]),
                             _secret(data["refresh_token"]), _expiry(data["refresh_expires_at"]))
        except (KeyError, TypeError):
            raise APIError("invalid_response") from None

    def issue(self, email, password):
        _text(email)
        _text(password, 4096)
        return self._tokens(self._call("POST", "auth/token", payload={
            "email": email, "password": password, "device_name": self.DEVICE_NAME,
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
                    or not {"profile:read"}.issubset(data["scopes"])):
                raise APIError("forbidden")
            return APIPrincipal(_uuid(data["principal_uuid"]), _text(data["name"]),
                                _text(data["email"]), data["role_key"],
                                tuple(_text(x) for x in data["site_keys"]),
                                tuple(_text(x) for x in data["scopes"]))
        except (KeyError, TypeError):
            raise APIError("invalid_response") from None

    def logout(self, access):
        self._call("POST", "auth/logout", bearer=_secret(access), expected=204)
