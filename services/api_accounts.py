"""Human accounts/profile on the existing API session, called off Qt.

No Core identity, second login, persistence, write replay or UI/Main wiring.
Results contain no credentials. Reads are explicit bounded pages; a later GET
never proves a password after an uncertain write. Controllers own refresh/UI.
"""
from dataclasses import dataclass, field
import re
import unicodedata
from uuid import uuid4

from services.api_catalogs import _record
from services.api_client import APIError, _page_parts, _text, _uuid
from services.api_monitoring import APIPage, _query, _timestamp


PERSONAL = ('name', 'first_name', 'paternal_last_name', 'maternal_last_name', 'phone', 'email')
_FIELDS = ('user_uuid', *PERSONAL, 'email_verified_at', 'role_key', 'status_key', 'version')
_ROLES, _STATES = ('administrator', 'operator'), ('active', 'inactive', 'requested')
_NULLABLE = ('paternal_last_name', 'maternal_last_name', 'phone')


def _choice(value, allowed):
    if not isinstance(value, str) or value not in allowed:
        raise APIError('invalid_response')
    return value


def _version(value):
    if type(value) is not int or not 1 <= value <= 4294967295:
        raise APIError('invalid_response')
    return value


def _personal(values):
    result = dict(values)
    for key, value in result.items():
        if value is None and key in _NULLABLE:
            continue
        if isinstance(value, str) and key in _NULLABLE and value.strip() == '':
            result[key] = None
            continue
        maximum = 20 if key == 'phone' else 255 if key in ('name', 'email') else 80
        value = _text(value, maximum).strip()
        if any(unicodedata.category(char) in ('Cc', 'Cf') for char in value):
            raise APIError('invalid_response')
        if key == 'phone' and not re.fullmatch(r'[+0-9(). -]*[0-9][+0-9(). -]*', value):
            raise APIError('invalid_response')
        result[key] = value.lower() if key == 'email' else value
    if 'name' in result and set(result) & {'first_name', 'paternal_last_name', 'maternal_last_name'}:
        raise APIError('invalid_response')
    return result


def _patch(values, administrative=False):
    _record(values, (), (*PERSONAL, 'status_key') if administrative else PERSONAL)
    if not values:
        raise APIError('invalid_response')
    result = _personal({key: value for key, value in values.items() if key in PERSONAL})
    if 'status_key' in values:
        result['status_key'] = _choice(values['status_key'], ('active', 'inactive'))
    return result


def _password(values, own=False):
    required = ('password', 'password_confirmation', 'current_password') if own else ('password', 'password_confirmation')
    _record(values, required)
    # The server owns password policy/hash. Bound supported bcrypt inputs here,
    # without stripping, hashing, persisting or putting secrets into a DTO/repr.
    new = values['password']
    try:
        valid = isinstance(new, str) and len(new) >= 8 and '\0' not in new and len(new.encode('utf-8')) <= 72
    except UnicodeError:
        valid = False
    if not valid or values['password_confirmation'] != new:
        raise APIError('invalid_response')
    if own and (not isinstance(values['current_password'], str) or not 1 <= len(values['current_password']) <= 4096):
        raise APIError('invalid_response')
    return dict(values)


def _create_values(values):
    _record(values, ('email', 'role_key', 'password', 'password_confirmation'), PERSONAL)
    personal = _personal({key: value for key, value in values.items() if key in PERSONAL})
    if not ({'name', 'first_name'} & set(personal)):
        raise APIError('invalid_response')
    return {**personal, **_password({key: values[key] for key in ('password', 'password_confirmation')}),
            'role_key': _choice(values['role_key'], _ROLES)}


@dataclass(frozen=True)
class APIAccount:
    user_uuid: str
    name: str = field(repr=False)
    first_name: str | None = field(repr=False)
    paternal_last_name: str | None = field(repr=False)
    maternal_last_name: str | None = field(repr=False)
    phone: str | None = field(repr=False)
    email: str = field(repr=False)
    email_verified_at: str | None
    role_key: str
    status_key: str
    version: int

    @property
    def etag(self):
        return '"' + self.user_uuid + ':' + str(self.version) + '"'


@dataclass(frozen=True)
class APIAccountWriteResult:
    operation: str
    user_uuid: str | None
    expected_version: int | None
    idempotency_key: str | None
    write_status: str  # not_sent, confirmed, rejected, unconfirmed
    registered: APIAccount | None = field(repr=False)
    error_code: str | None
    reauthentication_required: bool


def _account(row):
    _record(row, _FIELDS)
    # Responses always include compatible full name AND nullable components.
    personal = {}
    for key in PERSONAL:
        value = row[key]
        if value is None and key in (*_NULLABLE, 'first_name'):
            personal[key] = None
        else:
            _personal({key: value})
            personal[key] = value  # Preserve the server projection, including legacy names.
    return APIAccount(_uuid(row['user_uuid']), **personal,
                      email_verified_at=_timestamp(row['email_verified_at'], True),
                      role_key=_choice(row['role_key'], _ROLES),
                      status_key=_choice(row['status_key'], _STATES), version=_version(row['version']))


class APIAccounts:
    def __init__(self, session):
        self.session, self.client, self.config = session, session.api, session.api.config

    def _current(self, generation):
        return (type(generation) is int and generation == self.session.generation
                and self.session.api is self.client and self.client.config == self.config)

    def _check(self, generation):
        if not self._current(generation):
            raise APIError('cancelled')

    def _target(self, key, own):
        principal = self.session.principal
        if principal is None or (key == principal.principal_uuid) != own:
            raise APIError('forbidden')

    def _read(self, key, generation, *, own=False, query=None):
        self._check(generation)

        def operation(access):
            self._check(generation)
            principal = self.session.principal
            if principal is None:
                raise APIError('cancelled')
            if not own and principal.role_key != 'administrator':
                raise APIError('forbidden')
            if key is not None:
                self._target(key, own)
            options = {'page': True, 'query': query} if query is not None else {}
            path = 'profile' if own else 'users' + ('' if key is None else '/' + key)
            row = self.client._call('GET', 'sites/' + self.config.site_key + '/' + path, bearer=access, **options)
            self._check(generation)
            if query is None:
                item = _account(row)
                self._target(item.user_uuid, own)
                if (key is not None and item.user_uuid != key) or (own and item.status_key != 'active'):
                    raise APIError('invalid_response')
                return item
            rows, more, following = _page_parts(row)
            if len(rows) > query['limit'] or (more and following == query.get('cursor')):
                raise APIError('invalid_response')
            items = tuple(_account(row) for row in rows)
            if len({item.user_uuid for item in items}) != len(items):
                raise APIError('invalid_response')
            for item in items:
                self._target(item.user_uuid, False)
            return APIPage(items, more, following)

        return self.session.read(operation, scope='profile:read' if own else 'user:read', expected_generation=generation)

    def profile(self, *, expected_generation):
        return self._read(None, expected_generation, own=True)

    def accounts(self, *, limit=50, cursor=None, q=None, role_key=None, status_key=None, expected_generation):
        query = _query(limit, cursor)
        for key, value, allowed in (('role_key', role_key, _ROLES), ('status_key', status_key, _STATES)):
            if value is not None:
                query[key] = _choice(value, allowed)
        if q is not None:
            query['q'] = _text(q, 100).strip()
        return self._read(None, expected_generation, query=query)

    def account(self, user_uuid, *, expected_generation):
        return self._read(_uuid(user_uuid), expected_generation)

    def create(self, values, *, expected_generation):
        return self._submit('create', None, None, _create_values(values), expected_generation)

    def update(self, user_uuid, expected_version, patch, *, expected_generation):
        return self._submit('update', _uuid(user_uuid), _version(expected_version), _patch(patch, True), expected_generation)

    def deactivate(self, user_uuid, expected_version, *, expected_generation):
        return self._submit('deactivate', _uuid(user_uuid), _version(expected_version), None, expected_generation)

    def reset_password(self, user_uuid, expected_version, values, *, expected_generation):
        return self._submit('reset', _uuid(user_uuid), _version(expected_version), _password(values), expected_generation)

    def update_profile(self, user_uuid, expected_version, patch, *, expected_generation):
        return self._submit('profile', _uuid(user_uuid), _version(expected_version), _patch(patch), expected_generation)

    def change_password(self, user_uuid, expected_version, values, *, expected_generation):
        return self._submit('password', _uuid(user_uuid), _version(expected_version), _password(values, True), expected_generation)

    def _submit(self, action, key, version, payload, generation):
        own, creating = action in ('profile', 'password'), action == 'create'
        empty = action in ('deactivate', 'reset', 'password')
        idempotency = str(uuid4()) if creating else None
        dispatched = confirmed = False
        registered, status, error_code = None, 'not_sent', None

        def operation(access):
            nonlocal dispatched, confirmed, registered, key
            self._check(generation)
            if not creating:
                self._target(key, own)
            principal = self.session.principal
            if principal is None:
                raise APIError('cancelled')
            actor_uuid = principal.principal_uuid
            path = 'profile' if own else 'users' + ('' if creating else '/' + key)
            if action in ('reset', 'password'):
                path += '/password'
            method = {'create': 'POST', 'deactivate': 'DELETE', 'reset': 'PUT', 'password': 'PUT'}.get(action, 'PATCH')
            headers = {'Idempotency-Key': idempotency} if creating else {'If-Match': '"' + key + ':' + str(version) + '"'}
            dispatched = True
            row = self.client._call(method, 'sites/' + self.config.site_key + '/' + path,
                                    bearer=access, payload=payload, headers=headers,
                                    expected=204 if empty else 201 if creating else 200)
            if empty:
                if row is not None:
                    raise APIError('invalid_response')
            else:
                item = _account(row)
                if ((item.user_uuid == actor_uuid) != own
                        or creating and (item.version != 1 or item.status_key != 'active' or item.role_key != payload['role_key'])
                        or not creating and (item.user_uuid != key or item.version not in (version, version + 1))):
                    raise APIError('invalid_response')
                registered, key = item, item.user_uuid
            confirmed = True
            return registered

        try:
            self._check(generation)
            if own:
                self.session.change_profile(operation, expected_generation=generation)
            else:
                self.session.write(operation, scope='user:write', expected_generation=generation)
            status = 'confirmed'
        except APIError as error:
            error_code = error.code
            if confirmed:
                status = 'confirmed'
            elif dispatched:
                status = ('rejected' if error.http_status == 422 or error.code in
                          ('unauthorized', 'forbidden', 'conflict', 'version_conflict') else 'unconfirmed')
        reauthenticate = action == 'password' and status in ('confirmed', 'unconfirmed')
        if reauthenticate:
            # Password success revokes the server family. A lost/malformed
            # response cannot prove it stayed valid: detach only this generation
            # and best-effort logout once; never repeat the password operation.
            ticket = self.session.invalidate(expected_generation=generation)
            if ticket is not None:
                self.session.cleanup(ticket)
        if not self._current(generation):
            registered = None
            if creating:
                key = None
        return APIAccountWriteResult(action, key, version, idempotency, status,
                                      registered, error_code, reauthenticate)
