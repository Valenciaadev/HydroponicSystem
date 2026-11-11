"""Explicit V4 reads on the same local session; no Qt, SQL, HTTP or execution."""
from dataclasses import dataclass
from datetime import datetime
import json
import math
import re

from services.api_automations import APIAutomationAction, APIAutomationSchedule, _action, _schedule
from services.api_client import APIError
from services.api_monitoring import _timestamp
from services.local_read_client import (
    CAMERA_SCOPE, CONTROL_SCOPE, SCOPES, LocalCameraControlClient, LocalReadError, _fields, _uuid,
)

POLICY_SCOPE = 'policies.installed.read'
COLLECTIONS = frozenset({'automations', 'smart_rules'})
PAGE_SIZE = 8


@dataclass(frozen=True)
class LocalCalendarDefinition:
    rule_uuid: str
    version: int
    name: str
    action: APIAutomationAction
    schedule: APIAutomationSchedule
    is_enabled: bool
    updated_at: str


@dataclass(frozen=True)
class LocalSmartDefinition:
    rule_uuid: str
    version: int
    sensor_key: str
    direction: str
    threshold: float | int
    hysteresis: float | int
    debounce_seconds: int
    cooldown_seconds: int
    freshness_seconds: int
    priority: int
    actuator_key: str
    actuator_type: str
    active_state: int
    inactive_state: int
    is_enabled: bool


@dataclass(frozen=True)
class LocalPolicyEntry:
    definition: LocalCalendarDefinition | LocalSmartDefinition
    received_at: datetime


@dataclass(frozen=True)
class LocalPolicyPage:
    collection: str
    revision: str | None
    items: tuple[LocalPolicyEntry, ...]
    next_after: str | None


def _revision(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def _bad():
    raise LocalReadError('invalid_response')


def _definition(value, collection):
    expected = (set(LocalCalendarDefinition.__dataclass_fields__) if collection == 'automations'
                else set(LocalSmartDefinition.__dataclass_fields__))
    _fields(value, expected)
    if len(json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('ascii')) > 3072:
        _bad()
    if (not _uuid(value['rule_uuid']) or type(value['version']) is not int or value['version'] < 1
            or type(value['is_enabled']) is not bool):
        _bad()
    if collection == 'automations':
        if (value['version'] > 4294967295 or value['is_enabled'] is not True
                or type(value['name']) is not str or not value['name'].strip() or len(value['name']) > 100):
            _bad()
        action, schedule = _action(value['action']), _schedule(value['schedule'])
        if ((action.duration_seconds is not None and action.duration_seconds > 4294967295)
                or (action.action_key == 'nutrient_dose' and action.actuator_key != action.nutrient_key+'_pump')
                or schedule.iso_weekdays != tuple(sorted(schedule.iso_weekdays))):
            _bad()
        return LocalCalendarDefinition(value['rule_uuid'], value['version'], value['name'],
            action, schedule, True, _timestamp(value['updated_at']))
    for key in ('sensor_key', 'actuator_key'):
        if type(value[key]) is not str or re.fullmatch('[a-z][a-z0-9_]{0,63}', value[key]) is None:
            _bad()
    if value['direction'] not in ('above', 'below') or value['actuator_type'] not in ('water_pump', 'light', 'fan'):
        _bad()
    for key in ('threshold', 'hysteresis'):
        if type(value[key]) not in (int, float) or not math.isfinite(value[key]):
            _bad()
    if value['hysteresis'] < 0:
        _bad()
    for key, low, high in (('debounce_seconds', 0, 3600), ('cooldown_seconds', 0, 86400),
                           ('freshness_seconds', 1, 3600), ('priority', 0, 100),
                           ('active_state', 0, 1), ('inactive_state', 0, 1)):
        if type(value[key]) is not int or not low <= value[key] <= high:
            _bad()
    if value['active_state'] == value['inactive_state']:
        _bad()
    return LocalSmartDefinition(**value)


def _page(data, collection, after, revision):
    _fields(data, {'collection', 'revision', 'items', 'next_after'})
    if (data['collection'] != collection or (data['revision'] is not None and not _revision(data['revision']))
            or (revision is not None and data['revision'] != revision)
            or type(data['items']) is not list or len(data['items']) > PAGE_SIZE):
        _bad()
    entries, previous = [], after or ''
    for item in data['items']:
        _fields(item, {'definition', 'received_at'})
        definition = _definition(item['definition'], collection)
        if definition.rule_uuid <= previous:
            _bad()
        previous = definition.rule_uuid
        received = datetime.fromisoformat(_timestamp(item['received_at']).replace('Z', '+00:00'))
        entries.append(LocalPolicyEntry(definition, received))
    cursor = data['next_after']
    if ((cursor is not None and (len(entries) != PAGE_SIZE or cursor != previous or not _uuid(cursor)))
            or (data['revision'] is None and (entries or cursor is not None))):
        _bad()
    return LocalPolicyPage(collection, data['revision'], tuple(entries), cursor)


class LocalPolicyClient(LocalCameraControlClient):
    """Opt-in client, never chosen by existing V2/V3 GUI factories implicitly."""
    VERSION = 4

    def _valid_scopes(self, scopes):
        return scopes in ([*SCOPES, POLICY_SCOPE], [*SCOPES, CONTROL_SCOPE, POLICY_SCOPE],
                          [*SCOPES, CAMERA_SCOPE, POLICY_SCOPE],
                          [*SCOPES, CONTROL_SCOPE, CAMERA_SCOPE, POLICY_SCOPE])

    def policy_page(self, collection, *, after=None, revision=None):
        if (type(collection) is not str or collection not in COLLECTIONS
                or (after is not None and (not _uuid(after) or revision is None))
                or (revision is not None and not _revision(revision))):
            raise LocalReadError('invalid_request')
        if not self._operation.acquire(blocking=False):
            raise LocalReadError('busy')
        try:
            with self._state:
                if self._closed:
                    raise LocalReadError('cancelled')
                connection, token = self._connection, self._token
                if POLICY_SCOPE not in self._scopes or connection is None or token is None:
                    raise LocalReadError('denied')
            data = self._request(connection, 'policy_page', token=token,
                                 collection=collection, after=after, revision=revision)
            try:
                result = _page(data, collection, after, revision)
            except (APIError, ValueError, TypeError, OverflowError):
                raise LocalReadError('invalid_response') from None
            with self._state:
                if self._closed:
                    raise LocalReadError('cancelled')
            return result
        except LocalReadError as error:
            if error.code not in ('changed', 'busy'):
                self.close()
            raise
        except Exception:
            self.close()
            raise
        finally:
            self._operation.release()
