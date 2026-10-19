"""Camera grants extend the shared human API session; network runs in workers.

The current camera UI keeps its existing expiry behavior until Main adopts the
single API login. No second token store or Core identity mapping lives here.
"""
from dataclasses import dataclass, field
import time
from uuid import uuid4

from services.api_client import APIError as CameraAPIError
from services.api_session import APIHumanSession, SessionCleanupTicket


@dataclass(frozen=True)
class CleanupTicket(SessionCleanupTicket):
    grant: object = field(repr=False)


class CameraSession(APIHumanSession):
    def __init__(self, api, clock=time.time):
        super().__init__(api, clock)
        self._grant = self._pending_key = None

    def _ticket_locked(self):
        return CleanupTicket(self._pair, self._grant)

    def _clear_locked(self):
        super()._clear_locked()
        self._grant = self._pending_key = None

    def _expires_locked(self):
        return (super()._expires_locked()
                or (self._grant is not None and self._grant.expires_at <= self.clock()))

    def cleanup(self, ticket):
        succeeded = True
        grant = getattr(ticket, "grant", None)
        if ticket.pair is not None and grant is not None:
            try:
                self.api.close(ticket.pair.access_token, grant.session_uuid)
            except CameraAPIError:
                succeeded = False
        return super().cleanup(ticket) and succeeded

    def open_camera(self, expected_generation=None):
        generation = self._version() if expected_generation is None else expected_generation
        with self._operation:
            try:
                pair, principal = self._authorize_locked(generation)
                with self._state:
                    grant = self._grant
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
                raise
