"""Same APIHumanSession, one channel proof. No extra login, capture or Core IPC."""
from dataclasses import dataclass, field
from threading import Lock
import re

from config.api_local_camera import APILocalCameraConfig
from services.api_client import APIError, APIPrincipal, _expiry


@dataclass(frozen=True)
class APILocalAdmission:
    site_key: str
    device_key: str
    issue: object = field(repr=False)

    def __post_init__(self):
        if (any(type(k) is not str or not re.fullmatch(r'[a-z][a-z0-9_-]{2,63}', k)
                for k in (self.site_key, self.device_key)) or not callable(self.issue)):
            raise APIError('invalid_response')


class APILocalCameraPlayback:
    def __init__(self, session, config):
        if not isinstance(config, APILocalCameraConfig) or (
                session.api.config.base_url, session.api.config.site_key) != (config.base_url, config.site_key):
            raise ValueError('Native camera requires the same human API configuration.')
        self.session, self.client, self.config = session, session.api, config
        self._identity_config = session.api.config
        self._principal_uuid = session.principal.principal_uuid if isinstance(session.principal, APIPrincipal) else None
        self._lock = Lock()
        self._generation = 0
        self._ticket = None

    @property
    def generation(self):
        with self._lock:
            return self._generation

    @property
    def principal(self):
        return self.session.principal if self.session.api is self.client and self.client.config == self._identity_config else None

    def _current(self, human_generation):
        principal = self.principal
        return (self.session.generation == human_generation and isinstance(principal, APIPrincipal)
                and principal.principal_uuid == self._principal_uuid
                and 'camera:read' in principal.scopes and self.config.site_key in principal.site_keys)

    def active(self):
        with self._lock:
            ticket = self._ticket
        return ticket is not None and self._current(ticket[1])

    def invalidate(self):
        with self._lock:
            self._generation += 1
            previous, self._ticket = self._ticket, None
        return previous

    def expire_if_due(self):
        with self._lock:
            ticket = self._ticket
        return self.invalidate() if ticket is not None and not self._current(ticket[1]) else None

    def cleanup(self, ticket):
        # Closing the owning Unix stream retires its challenge. Nothing remote is closed.
        return True

    def open_camera(self, *, expected_generation, expected_session_generation):
        if expected_generation != self.generation or not self._current(expected_session_generation):
            raise APIError('cancelled')
        ticket = (object(), expected_session_generation)
        with self._lock:
            if expected_generation != self._generation:
                raise APIError('cancelled')
            self._ticket = ticket

        def current():
            with self._lock:
                valid = expected_generation == self._generation and self._ticket is ticket
            return valid and self._current(expected_session_generation)

        def issue(challenge):
            if not current() or type(challenge) is not str or not re.fullmatch(r'[0-9a-f]{64}', challenge):
                raise APIError('cancelled')
            def operation(access):
                # Only this trusted API adapter sees a bearer; camera receives the proof alone.
                data = self.client._call('POST', 'sites/'+self.config.site_key+'/camera-local/grants',
                    payload={'device_key': self.config.device_key, 'challenge': challenge}, bearer=access, expected=201)
                if (type(data) is not dict or set(data) != {'v', 'transport', 'site_key', 'device_key',
                    'challenge', 'grant', 'expires_at'} or type(data['v']) is not int or data['v'] != 1
                        or data['transport'] != 'unix-local' or data['site_key'] != self.config.site_key
                        or data['device_key'] != self.config.device_key or data['challenge'] != challenge
                        or type(data['grant']) is not str or len(data['grant']) > 3072
                        or re.fullmatch(r'api-lcam-grant-1\.[A-Za-z0-9+/=]{32,}', data['grant']) is None
                        or _expiry(data['expires_at']) <= self.session.clock()):
                    raise APIError('invalid_response')
                return data['grant']
            proof = self.session.camera_playback(operation, expected_generation=expected_session_generation)
            if not current():
                raise APIError('cancelled')
            return proof

        return APILocalAdmission(self.config.site_key, self.config.device_key, issue)
