"""One single-use accounts job, not another queue or authentication flow.

Only scalar, validated snapshots enter the existing pool. Queued secrets can
be released before start; once started, a write is not cancelled or replayed.
A subsequent READ is an observation, never proof of an uncertain password.
"""
from dataclasses import dataclass, field
from threading import Lock

from services.api_accounts import (APIAccount, APIAccountWriteResult, _choice,
                                   _create_values, _password, _patch, _version)
from services.api_client import APIError, _text, _uuid
from services.api_monitoring import APIPage, _query


@dataclass(frozen=True)
class APIAccountIntent:
    operation: str
    user_uuid: str | None
    expected_version: int | None


@dataclass(frozen=True)
class APIAccountOutcome:
    result: APIAccountWriteResult | None
    current: APIAccount | APIPage | None = field(repr=False)
    read_error: str | None
    session_generation: int


class APIAccountAttempt:
    READS = ('accounts', 'account', 'profile_read')
    WRITES = ('create', 'update', 'deactivate', 'reset', 'profile', 'password')

    def __init__(self, service, generation, operation, key=None, version=None, values=None, query=None):
        if operation not in (*self.READS, *self.WRITES):
            raise APIError('invalid_response')
        key = _uuid(key) if operation not in ('accounts', 'profile_read', 'create') else None
        version = _version(version) if operation in self.WRITES and operation != 'create' else None
        if operation == 'create':
            payload = _create_values(values)
        elif operation in ('update', 'profile'):
            payload = _patch(values, operation == 'update')
        elif operation in ('reset', 'password'):
            payload = _password(values, operation == 'password')
        else:
            payload = None
        options = {}
        if operation == 'accounts':
            source = dict(query or {})
            if set(source) - {'limit', 'cursor', 'q', 'role_key', 'status_key'}:
                raise APIError('invalid_response')
            options = _query(source.get('limit', 50), source.get('cursor'))
            for name, allowed in (('role_key', ('administrator', 'operator')),
                                  ('status_key', ('active', 'inactive', 'requested'))):
                if source.get(name) is not None:
                    options[name] = _choice(source[name], allowed)
            if source.get('q') is not None:
                options['q'] = _text(source['q'], 100).strip()
        self.intent = APIAccountIntent(operation, key, version)
        self.service, self.generation = service, generation
        self._query = options
        self._lock = Lock()
        self._pending = (payload,)  # None payload still admits reads/deactivation once.

    def cancel(self):
        """Drop only work not yet started. Does not interrupt an admitted HTTP call."""
        with self._lock:
            self._pending = None

    def run(self):
        with self._lock:
            pending, self._pending = self._pending, None
        intent, service, generation = self.intent, self.service, self.generation
        if pending is None or not service._current(generation):
            return APIAccountOutcome(None, None, 'cancelled', service.session.generation)
        payload, = pending
        result, observed, read_error = None, None, None
        try:
            action = intent.operation
            if action in self.READS:
                observed = self._read()
            else:
                method = {'reset': 'reset_password', 'profile': 'update_profile',
                          'password': 'change_password'}.get(action, action)
                args = (() if action == 'create' else (intent.user_uuid, intent.expected_version))
                if action != 'deactivate':
                    args += (payload,)
                try:
                    result = getattr(service, method)(*args, expected_generation=generation)
                finally:
                    # READ-back may take another network deadline; credentials
                    # are no longer needed after the single mutation attempt.
                    pending = payload = args = None
                # A detached password session must log in normally. Never GET
                # with a new generation, adopt an email, or repeat a mutation.
                if not result.reauthentication_required and service._current(generation):
                    try:
                        observed = self._read()
                    except APIError as error:
                        read_error = error.code
                    except Exception:
                        read_error = 'unavailable'
        except APIError as error:
            read_error = error.code
        except Exception:
            # Do not deliver arbitrary exceptions/arguments containing a form's
            # password through Qt. A programming/transport failure is not success.
            read_error = 'unavailable'
        return APIAccountOutcome(result, observed, read_error, service.session.generation)

    def _read(self):
        intent, service, generation = self.intent, self.service, self.generation
        if intent.operation in ('profile_read', 'profile', 'password'):
            return service.profile(expected_generation=generation)
        if intent.operation in ('accounts', 'create'):
            # Creation refreshes a bounded first page; no email-based adoption.
            return service.accounts(expected_generation=generation, **self._query)
        return service.account(intent.user_uuid, expected_generation=generation)
