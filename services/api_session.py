"""One memory-only human API identity, independent of Qt, Core and media.

Network methods run in a worker. invalidate() only detaches local state; its
ticket must be cleaned up in a worker. Refresh is serialized and never replayed
after an uncertain response. A cancelled operation cannot revive a session.
"""
from dataclasses import dataclass, field
from threading import Lock
import time

from services.api_client import APIError


@dataclass(frozen=True)
class SessionCleanupTicket:
    pair: object = field(repr=False)


class APIHumanSession:
    def __init__(self, api, clock=time.time):
        self.api = api
        self.clock = clock
        self._state = Lock()
        self._operation = Lock()
        self._generation = 0
        self._pair = self._principal = None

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
                raise APIError("cancelled")

    def _ticket_locked(self):
        return SessionCleanupTicket(self._pair)

    def _clear_locked(self):
        self._pair = self._principal = None

    def _detach_locked(self):
        self._generation += 1
        ticket = self._ticket_locked()
        self._clear_locked()
        return ticket

    def invalidate(self, expected_generation=None):
        """Non-blocking local logout; does not assert remote revocation."""
        with self._state:
            if expected_generation is not None and (type(expected_generation) is not int
                                                     or expected_generation != self._generation):
                return None
            return self._detach_locked()

    def _expires_locked(self):
        return self._pair is not None and self._pair.refresh_expires_at <= self.clock()

    def expire_if_due(self):
        with self._state:
            return self._detach_locked() if self._expires_locked() else None

    def cleanup(self, ticket):
        """Best-effort remote logout, once; never retains a password or token."""
        if ticket.pair is None:
            return True
        try:
            self.api.logout(ticket.pair.access_token)
            return True
        except APIError:
            return False

    def sign_in(self, email, password, expected_generation=None):
        generation = self._version() if expected_generation is None else expected_generation
        with self._operation:
            self._check(generation)
            with self._state:
                if self._pair is not None:
                    raise APIError("conflict")
            pair = None
            try:
                pair = self.api.issue(email, password)
                self._validate_pair(pair)
                principal = self.api.principal(pair.access_token)
                self._validate_pair(pair)
                with self._state:
                    if generation != self._generation:
                        raise APIError("cancelled")
                    self._pair, self._principal = pair, principal
                return principal
            except APIError:
                self.cleanup(SessionCleanupTicket(pair))
                raise

    def _validate_pair(self, pair):
        if pair.access_expires_at <= self.clock() or pair.refresh_expires_at <= self.clock():
            raise APIError("unauthorized")

    def _authorize_locked(self, generation):
        """Called with operation lock, never with the state lock across I/O."""
        self._check(generation)
        with self._state:
            pair, previous = self._pair, self._principal
        if pair is None:
            raise APIError("unauthorized")
        refreshing = False
        try:
            if pair.refresh_expires_at <= self.clock():
                raise APIError("unauthorized")
            if pair.access_expires_at <= self.clock() + 30:
                refreshing = True
                pair = self.api.refresh(pair.refresh_token)
                with self._state:
                    cancelled = generation != self._generation
                    if not cancelled:
                        self._pair = pair
                if cancelled:
                    self.cleanup(SessionCleanupTicket(pair))
                    raise APIError("cancelled")
                self._validate_pair(pair)
                refreshing = False
            principal = self.api.principal(pair.access_token)
            self._validate_pair(pair)
            if principal.principal_uuid != previous.principal_uuid:
                raise APIError("unauthorized")
            with self._state:
                if generation != self._generation:
                    raise APIError("cancelled")
                self._principal = principal
            return pair, principal
        except APIError as error:
            if refreshing or error.code in ("unauthorized", "forbidden", "invalid_response"):
                with self._state:
                    ticket = self._detach_locked() if generation == self._generation else None
                if ticket is not None:
                    self.cleanup(ticket)
            raise

    def refresh_identity(self, expected_generation=None):
        """Revalidate role/site/scopes without exposing bearer tokens to the UI."""
        generation = self._version() if expected_generation is None else expected_generation
        with self._operation:
            return self._authorize_locked(generation)[1]

    def read(self, operation, *, scope, expected_generation=None):
        """Run one trusted GET adapter off Qt, without exposing tokens to views.

        Not a write/retry API. The adapter must issue GET only and return plain
        data. Permission/site enforcement still belongs to the server. Keep the
        operation lock through response validation and discard cancelled reads.
        """
        if not isinstance(scope, str) or not scope.endswith(":read"):
            raise APIError("forbidden")
        return self._execute(operation, scope, expected_generation, administrator=False)

    def write(self, operation, *, scope, expected_generation=None):
        """Run one trusted administrative mutation once, off Qt.

        No replay, automatic retry or rollback claim. The domain adapter must
        retain whether dispatch happened and reconcile an uncertain outcome.
        Server authorization remains authoritative, including on a replay key.
        """
        if not isinstance(scope, str) or not scope.endswith(":write"):
            raise APIError("forbidden")
        return self._execute(operation, scope, expected_generation, administrator=True)

    def acknowledge_alert(self, operation, *, expected_generation):
        """One human review, allowed to operators by the existing Web contract.

        This is not an administrative write or physical command. Keep its
        fixed scope separate so command/definition writes remain admin-only.
        The trusted adapter must POST once, never retry an uncertain response.
        """
        return self._execute(operation, "alert:acknowledge", expected_generation,
                             administrator=False)

    def change_profile(self, operation, *, expected_generation):
        """Own personal/password update, not permission to manage other users.

        The trusted adapter binds the resource UUID to the current principal.
        Server authorization and current-password checks remain authoritative.
        """
        return self._execute(operation, "profile:write", expected_generation,
                             administrator=False)

    def camera_playback(self, operation, *, expected_generation):
        """One viewer grant create/close, not a GET or actuator mutation.

        The published API authorizes both with camera:read for either human
        role. No retry or logout for local media expiry; a real API 401 still
        follows the shared authentication invalidation policy.
        """
        return self._execute(operation, "camera:read", expected_generation,
                             administrator=False)

    def _execute(self, operation, scope, expected_generation, *, administrator):
        generation = self._version() if expected_generation is None else expected_generation
        with self._operation:
            pair, principal = self._authorize_locked(generation)
            if (scope not in principal.scopes
                    or (administrator and principal.role_key != "administrator")):
                raise APIError("forbidden")
            self._check(generation)
            try:
                result = operation(pair.access_token)
            except APIError as error:
                if error.code == "unauthorized":
                    with self._state:
                        ticket = self._detach_locked() if generation == self._generation else None
                    if ticket is not None:
                        self.cleanup(ticket)
                raise
            self._check(generation)
            return result
