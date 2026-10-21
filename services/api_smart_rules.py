"""Human Smart Rule definitions on the shared API session, called off Qt.

No execution, enable/pause, Edge credentials, DB fallback or write retries.
Decimals cross HTTP as exact strings and remain Decimal in immutable DTOs.
"""
from dataclasses import dataclass
from decimal import Decimal
import re
from uuid import uuid4

from services.api_catalogs import SENSOR_KEYS, _active, _key, _record
from services.api_client import APIError, _page_parts, _text, _uuid
from services.api_monitoring import APIPage, _query, _timestamp


_ACTUATORS = {'water_pump': 'water_pump', 'led_lamp': 'light', 'fan': 'fan'}
_FIELDS = ('name', 'sensor_key', 'direction', 'threshold', 'hysteresis',
           'debounce_seconds', 'cooldown_seconds', 'freshness_seconds',
           'priority', 'actuator_key', 'active_state', 'inactive_state')
_BOUNDS = {'debounce_seconds': (0, 3600), 'cooldown_seconds': (0, 86400),
           'freshness_seconds': (1, 3600), 'priority': (0, 100),
           'active_state': (0, 1), 'inactive_state': (0, 1)}


@dataclass(frozen=True)
class APISmartRule:
    rule_uuid: str
    version: int
    name: str
    sensor_key: str
    direction: str
    threshold: Decimal
    hysteresis: Decimal
    debounce_seconds: int
    cooldown_seconds: int
    freshness_seconds: int
    priority: int
    actuator_key: str
    active_state: int
    inactive_state: int
    actuator_type: str
    is_enabled: bool
    deleted_at: None
    created_at: str
    updated_at: str | None


@dataclass(frozen=True)
class APISmartRuleWriteResult:
    rule_uuid: str
    operation: str
    expected_version: int | None
    idempotency_key: str | None
    write_status: str  # not_sent, confirmed (definition only), rejected, unconfirmed
    registered: APISmartRule | None
    current: APISmartRule | None
    reconciled: bool
    error_code: str | None
    reconcile_error_code: str | None


def _version(value):
    if type(value) is not int or not 1 <= value <= 4294967295:
        raise APIError('invalid_response')
    return value


def _decimal(value, *, signed, response=False):
    pattern = (r'-?' if signed else '') + r'(?:0|[1-9][0-9]{0,7})'
    pattern += r'\.[0-9]{4}' if response else r'(?:\.[0-9]{1,4})?'
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise APIError('invalid_response')
    # No float/rounding/context-dependent arithmetic, including under a caller's
    # low Decimal precision. Grammar already bounds DECIMAL(12,4).
    return Decimal(value)


def _fields(values, *, partial, response=False):
    """Validate and detach flat JSON input before auth or network I/O."""
    _record(values, () if partial else _FIELDS, _FIELDS if partial else ())
    if not values:
        raise APIError('invalid_response')
    result = dict(values)
    for field, value in result.items():
        if field == 'name':
            result[field] = _text(value, 100).strip()
        elif field == 'sensor_key':
            _key(value, SENSOR_KEYS)
        elif field == 'actuator_key':
            _key(value, _ACTUATORS)
        elif field == 'direction':
            if not isinstance(value, str) or value not in ('above', 'below'):
                raise APIError('invalid_response')
        elif field in ('threshold', 'hysteresis'):
            decimal = _decimal(value, signed=field == 'threshold', response=response)
            result[field] = format(decimal, '.4f') if decimal else '0.0000'
        else:
            lower, upper = _BOUNDS[field]
            if type(value) is not int or not lower <= value <= upper:
                raise APIError('invalid_response')
    if ('active_state' in result and 'inactive_state' in result
            and result['active_state'] == result['inactive_state']):
        raise APIError('invalid_response')
    return result


def _rule(row):
    _record(row, _FIELDS + ('rule_uuid', 'version', 'actuator_type', 'is_enabled',
                           'deleted_at', 'created_at', 'updated_at'))
    fields = _fields({key: row[key] for key in _FIELDS}, partial=False, response=True)
    if row['deleted_at'] is not None or row['actuator_type'] != _ACTUATORS[fields['actuator_key']]:
        raise APIError('invalid_response')
    for key in ('threshold', 'hysteresis'):
        fields[key] = Decimal(fields[key])
    return APISmartRule(**fields, rule_uuid=_uuid(row['rule_uuid']), version=_version(row['version']),
                        actuator_type=row['actuator_type'], is_enabled=_active(row['is_enabled']),
                        deleted_at=None, created_at=_timestamp(row['created_at']),
                        updated_at=_timestamp(row['updated_at'], True))


class APISmartRules:
    def __init__(self, session):
        self.session, self.client, self.config = session, session.api, session.api.config

    def _check(self, generation):
        if (type(generation) is not int or generation != self.session.generation
                or self.session.api is not self.client or self.client.config != self.config):
            raise APIError('cancelled')

    def _read(self, key, generation, query=None):
        self._check(generation)

        def operation(access):
            self._check(generation)
            options = {'page': True, 'query': query} if query is not None else {}
            result = self.client._call('GET', 'sites/' + self.config.site_key + '/smart-rules'
                                       + ('' if key is None else '/' + key), bearer=access, **options)
            self._check(generation)
            if query is None:
                item = _rule(result)
                if item.rule_uuid != key:
                    raise APIError('invalid_response')
                return item
            rows, more, cursor = _page_parts(result)
            if len(rows) > query['limit'] or (more and cursor == query.get('cursor')):
                raise APIError('invalid_response')
            items = tuple(_rule(row) for row in rows)
            if len({item.rule_uuid for item in items}) != len(items):
                raise APIError('invalid_response')
            return APIPage(items, more, cursor)

        return self.session.read(operation, scope='automation:read', expected_generation=generation)

    def rules(self, *, limit=25, cursor=None, expected_generation):
        return self._read(None, expected_generation, _query(limit, cursor))

    def rule(self, rule_uuid, *, expected_generation):
        return self._read(_uuid(rule_uuid), expected_generation)

    def create(self, definition, *, expected_generation):
        payload = _fields(definition, partial=False)
        key = str(uuid4())
        return self._submit(key, {**payload, 'rule_uuid': key}, None, expected_generation)

    def update(self, rule_uuid, expected_version, patch, *, expected_generation):
        key, version = _uuid(rule_uuid), _version(expected_version)
        return self._submit(key, _fields(patch, partial=True), version, expected_generation)

    def delete(self, rule_uuid, expected_version, *, expected_generation):
        return self._submit(_uuid(rule_uuid), None, _version(expected_version), expected_generation, deleting=True)

    @staticmethod
    def _registered(row, key, payload, version):
        item = _rule(row)
        if (item.rule_uuid != key or item.version != (1 if version is None else version + 1)
                or item.is_enabled):
            raise APIError('invalid_response')  # Human writes can only produce paused definitions.
        for field, value in payload.items():
            expected = Decimal(value) if field in ('threshold', 'hysteresis') else value
            if getattr(item, field) != expected:
                raise APIError('invalid_response')
        return item

    def _submit(self, key, payload, version, generation, *, deleting=False):
        creating = version is None
        idempotency = str(uuid4()) if creating else None
        dispatched = confirmed = reconciled = False
        registered = current = None
        status, error_code, read_error = 'not_sent', None, None

        def operation(access):
            nonlocal dispatched, confirmed, registered
            self._check(generation)
            headers = {'Idempotency-Key': idempotency} if creating else {'If-Match': '"' + str(version) + '"'}
            dispatched = True
            row = self.client._call(
                'DELETE' if deleting else 'POST' if creating else 'PATCH',
                'sites/' + self.config.site_key + '/smart-rules' + ('' if creating else '/' + key),
                bearer=access, payload=payload, headers=headers, expected=204 if deleting else 201 if creating else 200)
            if deleting:
                if row is not None:
                    raise APIError('invalid_response')
            else:
                registered = self._registered(row, key, payload, version)
            confirmed = True
            return registered

        try:
            self._check(generation)
            self.session.write(operation, scope='automation:write', expected_generation=generation)
            status = 'confirmed'
        except APIError as error:
            error_code = error.code
            if confirmed:
                status = 'confirmed'  # Never claim rollback after a valid response.
            elif dispatched:
                status = ('rejected' if error.code in ('unauthorized', 'forbidden', 'conflict', 'version_conflict')
                          else 'unconfirmed')
        try:
            self._check(generation)
        except APIError:
            registered = None
        else:
            if dispatched:
                try:
                    current = self.rule(key, expected_generation=generation)
                    reconciled = True
                except APIError as error:
                    read_error = error.code
        try:
            self._check(generation)
        except APIError:
            registered = current = None
            reconciled = False
        # GET may reflect another writer. A matching GET never confirms a lost
        # WRITE response, and masked 403/404 never proves a logical deletion.
        return APISmartRuleWriteResult(key, 'delete' if deleting else 'create' if creating else 'update',
                                       version, idempotency, status, registered, current, reconciled,
                                       error_code, read_error)
