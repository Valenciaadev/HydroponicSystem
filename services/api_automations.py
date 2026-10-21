"""Worker-only reads and definition writes on existing human Automation v1.

One explicit page or one POST/PATCH/DELETE followed by GET, never a retry.
No enable, Core IDs/DB fallback, schedule calculation, Edge feed or UI/Main wiring.
"""
from dataclasses import dataclass
import re
from uuid import uuid4

import pytz

from services.api_catalogs import ACTUATOR_KEYS, NUTRIENT_KEYS, _active, _integer, _key, _record
from services.api_client import APIError, _expiry, _page_parts, _text, _uuid
from services.api_control import _ml
from services.api_monitoring import APIPage, _limited_string, _query, _timestamp


@dataclass(frozen=True)
class APIAutomationAction:
    actuator_key: str
    action_key: str
    target_state: int | None = None
    duration_seconds: int | None = None
    nutrient_key: str | None = None
    amount_ml: float | None = None


@dataclass(frozen=True)
class APIAutomationSchedule:
    schedule_type: str
    misfire_grace_seconds: int
    once_at: str | None = None
    time_of_day: str | None = None
    timezone_name: str | None = None
    iso_weekdays: tuple = ()


@dataclass(frozen=True)
class APIAutomation:
    rule_uuid: str
    version: int
    name: str
    action: APIAutomationAction
    schedule: APIAutomationSchedule
    is_enabled: bool
    deleted_at: str | None
    next_run_at: str | None
    updated_at: str


@dataclass(frozen=True)
class APIAutomationExecution:
    execution_uuid: str
    rule_uuid: str
    scheduled_for: str
    status_key: str
    command_uuid: str | None


@dataclass(frozen=True)
class APIAutomationHistoryExecution(APIAutomationExecution):
    action: APIAutomationAction


@dataclass(frozen=True)
class APIAutomationWriteResult:
    rule_uuid: str
    operation: str
    expected_version: int | None
    idempotency_key: str | None
    write_status: str  # not_sent, confirmed (API definition), rejected, unconfirmed
    registered: APIAutomation | None
    current: APIAutomation | None
    reconciled: bool
    error_code: str | None
    reconcile_error_code: str | None


def _action(row):
    _record(row, ('actuator_key', 'action_key'),
            ('target_state', 'duration_seconds', 'nutrient_key', 'amount_ml'))
    kind = row['action_key']
    key = _key(row['actuator_key'], ACTUATOR_KEYS)
    fields = {'set_state': ('target_state',), 'run_for': ('duration_seconds',),
              'nutrient_dose': ('nutrient_key', 'amount_ml')}
    if not isinstance(kind, str) or kind not in fields:
        raise APIError('invalid_response')
    _record(row, ('actuator_key', 'action_key') + fields[kind])
    if kind == 'set_state':
        return APIAutomationAction(key, kind, target_state=_integer(row['target_state'], state=True))
    if kind == 'run_for':
        return APIAutomationAction(key, kind, duration_seconds=_integer(row['duration_seconds']))
    return APIAutomationAction(key, kind, nutrient_key=_key(row['nutrient_key'], NUTRIENT_KEYS),
                               amount_ml=_ml(row['amount_ml']))


def _schedule(row):
    _record(row, ('schedule_type', 'misfire_grace_seconds'),
            ('once_at', 'time_of_day', 'timezone_name', 'iso_weekdays'))
    grace = _integer(row['misfire_grace_seconds'])
    if grace > 3600:
        raise APIError('invalid_response')
    kind = row['schedule_type']
    if kind == 'once':
        _record(row, ('schedule_type', 'misfire_grace_seconds', 'once_at'))
        return APIAutomationSchedule(kind, grace, once_at=_timestamp(row['once_at']))
    if kind not in ('daily', 'weekdays'):
        raise APIError('invalid_response')
    _record(row, ('schedule_type', 'misfire_grace_seconds', 'time_of_day', 'timezone_name')
            + (('iso_weekdays',) if kind == 'weekdays' else ()))
    time_of_day = row['time_of_day']
    if not isinstance(time_of_day, str) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]', time_of_day):
        raise APIError('invalid_response')
    zone = _text(row['timezone_name'], 64)
    try:
        pytz.timezone(zone)  # Validate only; do not localize or calculate next_run_at.
    except pytz.UnknownTimeZoneError:
        raise APIError('invalid_response') from None
    days = row.get('iso_weekdays', [])
    if (not isinstance(days, list) or (kind == 'weekdays' and not days)
            or any(type(day) is not int or not 1 <= day <= 7 for day in days)
            or len(days) != len(set(days))):
        raise APIError('invalid_response')
    return APIAutomationSchedule(kind, grace, time_of_day=time_of_day, timezone_name=zone,
                                 iso_weekdays=tuple(days))


def _automation(row):
    _record(row, ('rule_uuid', 'version', 'name', 'action', 'schedule', 'is_enabled', 'deleted_at', 'updated_at'),
            ('next_run_at',))
    # Human index/show exclude soft-deleted rows. Do not resurrect one in UI.
    if row['deleted_at'] is not None:
        raise APIError('invalid_response')
    return APIAutomation(_uuid(row['rule_uuid']), _integer(row['version']), _text(row['name'], 100),
                         _action(row['action']), _schedule(row['schedule']), _active(row['is_enabled']),
                         None, _timestamp(row.get('next_run_at'), True), _timestamp(row['updated_at']))


def _execution(row):
    _record(row, ('execution_uuid', 'rule_uuid', 'scheduled_for', 'status_key', 'command_uuid'), ('error_message',))
    status = row['status_key']
    if status not in ('running', 'dispatched', 'skipped', 'failed'):
        raise APIError('invalid_response')
    _limited_string(row.get('error_message'), 500, True)  # Validate, never retain arbitrary server diagnostics.
    return APIAutomationExecution(_uuid(row['execution_uuid']), _uuid(row['rule_uuid']),
                                  _timestamp(row['scheduled_for']), status,
                                  None if row['command_uuid'] is None else _uuid(row['command_uuid']))


def _history_execution(row):
    _record(row, ('execution_uuid', 'rule_uuid', 'scheduled_for', 'status_key', 'command_uuid', 'action'),
            ('error_message',))
    execution = _execution({key: value for key, value in row.items() if key != 'action'})
    return APIAutomationHistoryExecution(execution.execution_uuid, execution.rule_uuid, execution.scheduled_for,
                                         execution.status_key, execution.command_uuid, _action(row['action']))


def _definition_fields(fields, *, partial):
    """Detach/validate the call's JSON input before auth or any resource I/O."""
    allowed = ('name', 'action', 'schedule')
    _record(fields, () if partial else allowed, allowed if partial else ())
    if not fields:
        raise APIError('invalid_response')
    payload = {}
    if 'name' in fields:
        payload['name'] = _text(fields['name'], 100).strip()
    if 'action' in fields:
        action = _action(fields['action'])
        value = {'actuator_key': action.actuator_key, 'action_key': action.action_key}
        if action.action_key == 'set_state':
            value['target_state'] = action.target_state
        elif action.action_key == 'run_for':
            value['duration_seconds'] = action.duration_seconds
        else:
            value.update(nutrient_key=action.nutrient_key, amount_ml=action.amount_ml)
        payload['action'] = value
    if 'schedule' in fields:
        schedule = _schedule(fields['schedule'])
        value = {'schedule_type': schedule.schedule_type, 'misfire_grace_seconds': schedule.misfire_grace_seconds}
        if schedule.schedule_type == 'once':
            value['once_at'] = schedule.once_at
        else:
            value.update(time_of_day=schedule.time_of_day, timezone_name=schedule.timezone_name)
            if schedule.schedule_type == 'weekdays':
                value['iso_weekdays'] = sorted(schedule.iso_weekdays)
        payload['schedule'] = value
    return payload


def _schedule_signature(value):
    return (value.schedule_type, value.misfire_grace_seconds,
            None if value.once_at is None else _expiry(value.once_at),
            value.time_of_day, value.timezone_name, tuple(sorted(value.iso_weekdays)))


class APIAutomations:
    def __init__(self, session):
        self.session, self.client, self.config = session, session.api, session.api.config

    def _check(self, generation):
        if (type(generation) is not int or generation != self.session.generation
                or self.session.api is not self.client or self.client.config != self.config):
            raise APIError('cancelled')

    def _read(self, resource, parser, generation, *, query=None, key_field=None):
        self._check(generation)
        client, config, session = self.client, self.config, self.session

        def operation(access):
            self._check(generation)
            options = {'page': True, 'query': query} if query is not None else {}
            result = client._call('GET', 'sites/' + config.site_key + '/' + resource, bearer=access, **options)
            self._check(generation)
            try:
                if query is None:
                    return parser(result)
                rows, has_more, cursor = _page_parts(result)
                if len(rows) > query['limit'] or (has_more and cursor == query.get('cursor')):
                    raise APIError('invalid_response')
                items = tuple(parser(row) for row in rows)
                if len({getattr(item, key_field) for item in items}) != len(items):
                    raise APIError('invalid_response')
                return APIPage(items, has_more, cursor)
            except (KeyError, TypeError, ValueError, OverflowError):
                raise APIError('invalid_response') from None

        return session.read(operation, scope='automation:read', expected_generation=generation)

    def rules(self, *, limit=25, cursor=None, expected_generation):
        return self._read('automations', _automation, expected_generation,
                          query=_query(limit, cursor), key_field='rule_uuid')

    def rule(self, rule_uuid, *, expected_generation):
        key = _uuid(rule_uuid)
        def parse(row):
            item = _automation(row)
            if item.rule_uuid != key:
                raise APIError('invalid_response')
            return item
        return self._read('automations/' + key, parse, expected_generation)

    def executions(self, *, limit=25, cursor=None, expected_generation):
        # Preserve the original lean response for existing consumers.
        return self._read('automation-executions', _execution, expected_generation,
                          query=_query(limit, cursor), key_field='execution_uuid')

    def history(self, *, rule_uuid=None, limit=25, cursor=None, expected_generation):
        query = {**_query(limit, cursor), 'projection': 'history'}
        key = None if rule_uuid is None else _uuid(rule_uuid)
        if key is not None:
            query['rule_uuid'] = key

        def parse(row):
            item = _history_execution(row)
            if key is not None and item.rule_uuid != key:
                raise APIError('invalid_response')
            return item

        return self._read('automation-executions', parse, expected_generation,
                          query=query, key_field='execution_uuid')

    def create(self, name, action, schedule, *, expected_generation):
        payload = _definition_fields({'name': name, 'action': action, 'schedule': schedule}, partial=False)
        payload['rule_uuid'] = str(uuid4())
        return self._submit(payload['rule_uuid'], payload, None, expected_generation)

    def update(self, rule_uuid, expected_version, patch, *, expected_generation):
        key, version = _uuid(rule_uuid), _integer(expected_version)
        payload = _definition_fields(patch, partial=True)
        # is_enabled is deliberately not accepted: this port edits definitions,
        # it does not silently enable/disable autonomous execution.
        return self._submit(key, payload, version, expected_generation)

    def delete(self, rule_uuid, expected_version, *, expected_generation):
        key, version = _uuid(rule_uuid), _integer(expected_version)
        return self._submit(key, None, version, expected_generation, deleting=True)

    @staticmethod
    def _registered(row, key, payload, version):
        item = _automation(row)
        if item.rule_uuid != key or item.version != (1 if version is None else version + 1):
            raise APIError('invalid_response')
        if version is None and item.is_enabled:
            raise APIError('invalid_response')  # Creation must be paused.
        for field, value in payload.items():
            if field == 'action':
                matches = item.action == _action(value)
            elif field == 'schedule':
                matches = _schedule_signature(item.schedule) == _schedule_signature(_schedule(value))
            else:
                matches = getattr(item, field) == value
            if not matches:
                raise APIError('invalid_response')
        return item

    def _submit(self, key, payload, version, generation, *, deleting=False):
        creating = version is None
        idempotency = str(uuid4()) if creating else None
        dispatched = False
        registered = current = None
        confirmed = False
        status, error_code, read_error, reconciled = 'not_sent', None, None, False

        def operation(access):
            nonlocal dispatched, registered, confirmed
            self._check(generation)
            headers = {'Idempotency-Key': idempotency} if creating else {'If-Match': '"' + str(version) + '"'}
            dispatched = True  # HTTP attempt, not proof of persistence or execution.
            row = self.client._call(
                'DELETE' if deleting else 'POST' if creating else 'PATCH',
                'sites/' + self.config.site_key + '/automations' + ('' if creating else '/' + key),
                bearer=access, payload=payload, headers=headers, expected=204 if deleting else 201 if creating else 200)
            try:
                if deleting:
                    if row is not None:
                        raise APIError('invalid_response')
                    confirmed = True  # Only an explicit valid 204 confirms deletion.
                    return None
                registered = self._registered(row, key, payload, version)
                confirmed = True
                return registered
            except (KeyError, TypeError, ValueError, OverflowError):
                raise APIError('invalid_response') from None

        try:
            self._check(generation)
            self.session.write(operation, scope='automation:write', expected_generation=generation)
            status = 'confirmed'
        except APIError as error:
            error_code = error.code
            if confirmed:
                status = 'confirmed'  # Valid response before invalidation, not a rollback claim.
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
                    # Current definition may have been edited by ANOTHER writer
                    # since our response. Keep it separately, do not reclassify
                    # an ambiguous POST/PATCH or demand that it matches our patch.
                    current = self.rule(key, expected_generation=generation)
                    reconciled = True
                except APIError as error:
                    read_error = error.code
        try:
            self._check(generation)
        except APIError:
            registered = current = None
            reconciled = False
        # Existing transport masks 403/404 alike. A failed follow-up GET is NOT
        # proof of deletion and never upgrades an ambiguous DELETE to confirmed.
        return APIAutomationWriteResult(key, 'delete' if deleting else 'create' if creating else 'update', version, idempotency,
                                        status, registered, current, reconciled, error_code, read_error)
