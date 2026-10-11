"""Memory-only human camera sidecar. All network operations belong in a worker.

invalidate() alone is non-blocking and safe for the UI logout/expiry path. Its
returned ticket is consumed by cleanup() in a worker. Generation checks prevent
in-flight sign-in/create/refresh from resurrecting a cancelled session.
"""
from dataclasses import dataclass, field
from threading import Lock
import time
from uuid import uuid4

from services.camera_api import CameraAPIError


@dataclass(frozen=True)
class CleanupTicket:
    pair: object = field(repr=False)
    grant: object = field(repr=False)


class CameraSession:
    def __init__(self, api, clock=time.time):
        self.api = api
        self.clock = clock
        self._state = Lock()
        self._operation = Lock()
        self._generation = 0
        self._pair = self._principal = self._grant = self._pending_key = None

    @property
    def principal(self):
        with self._state:
            return self._principal

    def _version(self):
        with self._state:
            return self._generation

    @property
    def generation(self):
        return self._version()

    def _check(self, generation):
        with self._state:
            if generation != self._generation:
                raise CameraAPIError("cancelled")

    def invalidate(self):
        with self._state:
            self._generation += 1
            ticket = CleanupTicket(self._pair, self._grant)
            self._pair = self._principal = self._grant = self._pending_key = None
            return ticket

    def expire_if_due(self):
        """UI timer hook: detach secrets immediately; return cleanup work or None."""
        with self._state:
            due = ((self._grant is not None and self._grant.expires_at <= self.clock())
                   or (self._pair is not None and self._pair.refresh_expires_at <= self.clock()))
            if not due:
                return None
            self._generation += 1
            ticket = CleanupTicket(self._pair, self._grant)
            self._pair = self._principal = self._grant = self._pending_key = None
            return ticket

    def cleanup(self, ticket):
        """Best effort, no retry of rotating refresh tokens. Caller can report false."""
        if ticket.pair is None:
            return True
        succeeded = True
        if ticket.grant is not None:
            try:
                self.api.close(ticket.pair.access_token, ticket.grant.session_uuid)
            except CameraAPIError:
                succeeded = False
        try:
            self.api.logout(ticket.pair.access_token)
        except CameraAPIError:
            succeeded = False
        return succeeded

    def sign_in(self, email, password, expected_generation=None):
        generation = self._version() if expected_generation is None else expected_generation
        with self._operation:
            self._check(generation)
            with self._state:
                if self._pair is not None:
                    raise CameraAPIError("conflict")
            pair = None
            try:
                pair = self.api.issue(email, password)
                if pair.access_expires_at <= self.clock() or pair.refresh_expires_at <= self.clock():
                    raise CameraAPIError("unauthorized")
                principal = self.api.principal(pair.access_token)
                with self._state:
                    if generation != self._generation:
                        raise CameraAPIError("cancelled")
                    self._pair, self._principal = pair, principal
                return principal
            except CameraAPIError:
                self.cleanup(CleanupTicket(pair, None))
                raise

    def open_camera(self, expected_generation=None):
        generation = self._version() if expected_generation is None else expected_generation
        with self._operation:
            self._check(generation)
            with self._state:
                pair, grant = self._pair, self._grant
            if pair is None:
                raise CameraAPIError("unauthorized")
            refreshing = False
            try:
                if pair.refresh_expires_at <= self.clock():
                    raise CameraAPIError("unauthorized")
                if pair.access_expires_at <= self.clock() + 30:
                    # A timeout may have consumed refresh on server: fail closed,
                    # discard it; never replay a rotating token automatically.
                    refreshing = True
                    pair = self.api.refresh(pair.refresh_token)
                    with self._state:
                        cancelled = generation != self._generation
                        if not cancelled:
                            self._pair = pair
                    if cancelled:
                        self.cleanup(CleanupTicket(pair, grant))
                        raise CameraAPIError("cancelled")
                    if pair.access_expires_at <= self.clock() or pair.refresh_expires_at <= self.clock():
                        raise CameraAPIError("unauthorized")
                    refreshing = False
                principal = self.api.principal(pair.access_token)
                self._check(generation)
                with self._state:
                    if generation != self._generation:
                        raise CameraAPIError("cancelled")
                    self._principal = principal
                if grant is not None and grant.expires_at > self.clock():
                    return grant
                if grant is not None:
                    self.api.close(pair.access_token, grant.session_uuid)
                with self._state:
                    if generation != self._generation:
                        raise CameraAPIError("cancelled")
                    self._grant = None
                    if self._pending_key is None:
                        self._pending_key = str(uuid4())
                    key = self._pending_key
                grant = self.api.create(pair.access_token, key)
                if grant.expires_at <= self.clock():
                    self.api.close(pair.access_token, grant.session_uuid)
                    raise CameraAPIError("invalid_response")
                with self._state:
                    cancelled = generation != self._generation
                    if not cancelled:
                        self._grant, self._pending_key = grant, None
                if cancelled:
                    self.cleanup(CleanupTicket(pair, grant))
                    raise CameraAPIError("cancelled")
                # HTTP 201/'requested' is never evidence of received video.
                return grant
            except CameraAPIError as error:
                # Never invalidate a newer generation owned by another login.
                if error.code in ("unauthorized", "forbidden", "cancelled", "invalid_response"):
                    with self._state:
                        current = generation == self._generation
                    if current:
                        self.cleanup(self.invalidate())
                elif refreshing:
                    # Refresh error, including timeout/reuse: no automatic replay.
                    with self._state:
                        current = generation == self._generation
                    if current:
                        self.cleanup(self.invalidate())
                raise
