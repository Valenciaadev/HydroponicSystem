"""Playback ownership on the existing human session; no second login/store.

Open/cleanup run in a worker. invalidate/expire only detach THIS viewer. A
cleanup ticket has no bearer and cannot borrow a subsequent user's session.
"""
from dataclasses import dataclass, field
from threading import Lock, RLock
from uuid import uuid4

from config.camera_api import CameraAPIConfig
from services.api_client import APIError, APIPrincipal
from services.camera_api import CameraAPI


@dataclass(frozen=True)
class CameraPlaybackCleanup:
    session_generation: int
    grant: object = field(repr=False)


class APICameraPlayback:
    def __init__(self, session, relay_origin):
        self.session, self.client = session, session.api
        self._identity_config = self.client.config
        self.config = CameraAPIConfig(self._identity_config.base_url,
                                      self._identity_config.site_key, relay_origin)
        # Reuse its transport/CA settings; no new credentials/session or TLS load.
        self.api = CameraAPI(self.config, self.client.transport)
        self._state, self._operation = Lock(), RLock()
        self._generation = 0
        self._ticket = None

    @property
    def generation(self):
        with self._state:
            return self._generation

    @property
    def principal(self):
        return (self.session.principal if self.session.api is self.client
                and self.client.config == self._identity_config else None)

    def _current(self, generation):
        principal = self.session.principal
        return (generation == self.session.generation and self.session.api is self.client
                and self.client.config == self._identity_config
                and isinstance(principal, APIPrincipal) and 'camera:read' in principal.scopes
                and self.config.site_key in principal.site_keys)

    def active(self):
        with self._state:
            ticket = self._ticket
        return (ticket is not None and self._current(ticket.session_generation)
                and ticket.grant.expires_at > self.session.clock())

    def invalidate(self):
        with self._state:
            self._generation += 1
            ticket, self._ticket = self._ticket, None
            return ticket

    def expire_if_due(self):
        with self._state:
            ticket = self._ticket
            if ticket is not None and (not self._current(ticket.session_generation)
                                       or ticket.grant.expires_at <= self.session.clock()):
                self._generation += 1
                self._ticket = None
                return ticket
        return None

    def cleanup(self, ticket):
        if ticket is None:
            return True
        with self._operation:
            if not self._current(ticket.session_generation):
                return False  # Human logout/TTL owns retirement; never use a new login.
            try:
                self.session.camera_playback(
                    lambda access: self.api.close(access, ticket.grant.session_uuid),
                    expected_generation=ticket.session_generation)
                return True
            except APIError:
                return False

    def open_camera(self, *, expected_generation, expected_session_generation):
        with self._operation:
            with self._state:
                if expected_generation != self._generation or not self._current(expected_session_generation):
                    raise APIError("cancelled")
                if (self._ticket is not None and self._ticket.session_generation == expected_session_generation
                        and self._ticket.grant.expires_at > self.session.clock()):
                    return self._ticket.grant
                old, self._ticket = self._ticket, None
            if old is not None:
                self.cleanup(old)
            if expected_generation != self.generation or not self._current(expected_session_generation):
                raise APIError("cancelled")
            created = []
            def create(access):
                grant = self.api.create(access, str(uuid4()))
                created.append(CameraPlaybackCleanup(expected_session_generation, grant))
                return grant
            try:
                grant = self.session.camera_playback(create, expected_generation=expected_session_generation)
                if grant.expires_at <= self.session.clock():
                    raise APIError("invalid_response")
                with self._state:
                    if expected_generation != self._generation or not self._current(expected_session_generation):
                        raise APIError("cancelled")
                    self._ticket = created[0]
                return grant
            except Exception:
                if created:
                    self.cleanup(created[0])
                raise
