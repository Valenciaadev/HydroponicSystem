"""Worker-only reads of existing human Automation v1 resources.

One explicit page, not a full-list snapshot or a polling owner. No CRUD,
Core IDs/DB fallback, schedule calculation, Edge feed or physical execution.
"""
from dataclasses import dataclass
import re

import pytz

from services.api_catalogs import ACTUATOR_KEYS, NUTRIENT_KEYS, _active, _integer, _key, _record
from services.api_client import APIError, _page_parts, _text, _uuid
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
        # v1 has only a global execution page, no rule_uuid filter or action snapshot.
        return self._read('automation-executions', _execution, expected_generation,
                          query=_query(limit, cursor), key_field='execution_uuid')
