"""Camera endpoints on the shared API authentication/HTTPS implementation."""
from dataclasses import dataclass, field
import time  # Compatibility for existing transport deadline instrumentation.
from urllib.parse import urlsplit

from config.api import https_origin
from services.api_client import (
    APIClient, APIError as CameraAPIError, APIPrincipal as CameraPrincipal,
    HTTPSJSONTransport, TokenPair, _NoRedirects, _expiry, _secret, _text, _uuid,
)


@dataclass(frozen=True)
class CameraGrant:
    session_uuid: str
    site_key: str
    playback_url: str = field(repr=False)
    access_token: str = field(repr=False)
    expires_at: float
    status: str


class CameraAPI(APIClient):
    DEVICE_NAME = "HydroBox Desktop cámara"

    def principal(self, access):
        principal = super().principal(access)
        if "camera:read" not in principal.scopes:
            raise CameraAPIError("forbidden")
        return principal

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
