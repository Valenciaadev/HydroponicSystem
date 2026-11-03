"""Strict read-only calendar definitions. No clock calculation, store or dispatch."""
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
import math
import re
from uuid import UUID, RFC_4122, NAMESPACE_URL, uuid5

from .errors import ProtocolViolation

ACTUATORS = frozenset({'fan', 'water_pump', 'led_lamp', 'flora_grow_pump', 'flora_bloom_pump', 'flora_micro_pump'})
NUTRIENTS = {'flora_grow': 'flora_grow_pump', 'flora_bloom': 'flora_bloom_pump', 'flora_micro': 'flora_micro_pump'}
REVISION_KEY = 'sync.automations.revision.v1'


def validate_revision(value):
    if type(value) is not str or not re.fullmatch(r'[0-9a-f]{64}', value):
        raise ProtocolViolation('invalid Automation snapshot revision')
    return value


def _invalid():
    raise ProtocolViolation('invalid Automation feed definition')


def _fields(value, fields):
    if type(value) is not dict or set(value) != set(fields):
        _invalid()


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        _invalid()


def parse_calendar_utc(value):
    if type(value) is not str or not re.fullmatch(r'[0-9]{4}-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]\.[0-9]{6}Z', value):
        _invalid()
    try:
        return datetime.fromisoformat(value[:-1]+'+00:00')
    except ValueError:
        _invalid()


def _rule_uuid(value):
    try:
        identifier = UUID(value)
        if str(identifier) != value or identifier.variant != RFC_4122 or identifier.version not in (1, 2, 3, 4, 5):
            _invalid()
    except (ValueError, TypeError, AttributeError):
        _invalid()
    return value


def occurrence_id(rule_uuid: str, scheduled_for: str) -> str:
    """Identity follows Core uniqueness: rule + instant, never rule version."""
    _rule_uuid(rule_uuid)
    parse_calendar_utc(scheduled_for)
    return str(uuid5(NAMESPACE_URL, f'hydrobox:automation-occurrence:v1:{rule_uuid}:{scheduled_for}'))


def validate_definition(value):
    _fields(value, ('rule_uuid', 'version', 'name', 'action', 'schedule', 'is_enabled', 'updated_at'))
    _rule_uuid(value['rule_uuid'])
    _integer(value['version'], 1, 4294967295)
    name = value['name']
    if type(name) is not str or not name.strip() or len(name) > 100:
        _invalid()
    try:
        name.encode('utf-8')
    except UnicodeError:
        _invalid()
    if value['is_enabled'] is not True:
        _invalid()
    parse_calendar_utc(value['updated_at'])
    action = value['action']
    if type(action) is not dict:
        _invalid()
    kind, key = action.get('action_key'), action.get('actuator_key')
    fields = {'set_state': ('target_state',), 'run_for': ('duration_seconds',), 'nutrient_dose': ('nutrient_key', 'amount_ml')}
    if type(kind) is not str or kind not in fields or type(key) is not str or key not in ACTUATORS:
        _invalid()
    _fields(action, ('actuator_key', 'action_key', *fields[kind]))
    if kind == 'set_state':
        _integer(action['target_state'], 0, 1)
    elif kind == 'run_for':
        _integer(action['duration_seconds'], 1, 4294967295)
    else:
        nutrient, amount = action['nutrient_key'], action['amount_ml']
        if (type(nutrient) is not str or NUTRIENTS.get(nutrient) != key
                or type(amount) not in (int, float) or not 0 < amount <= 9999999.999 or not math.isfinite(amount)):
            _invalid()
        if Decimal(str(amount)) * 1000 != (Decimal(str(amount)) * 1000).to_integral_value():
            _invalid()
    schedule = value['schedule']
    if type(schedule) is not dict:
        _invalid()
    kind = schedule.get('schedule_type')
    fields = {'once': ('once_at',), 'daily': ('time_of_day', 'timezone_name'),
              'weekdays': ('time_of_day', 'timezone_name', 'iso_weekdays')}
    if type(kind) is not str or kind not in fields:
        _invalid()
    _fields(schedule, ('schedule_type', 'misfire_grace_seconds', *fields[kind]))
    _integer(schedule['misfire_grace_seconds'], 1, 3600)
    if kind == 'once':
        parse_calendar_utc(schedule['once_at'])
    else:
        local_time, zone = schedule['time_of_day'], schedule['timezone_name']
        if (type(local_time) is not str or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]', local_time)
                or type(zone) is not str or not 1 <= len(zone) <= 64):
            _invalid()
        # Minimal protocol peers do not evaluate calendars. Production calendars
        # still require the pinned runtime dependency and never skip TZ validation.
        import pytz
        try:
            pytz.timezone(zone)
        except (pytz.UnknownTimeZoneError, ValueError):
            _invalid()
        if kind == 'weekdays':
            days = schedule['iso_weekdays']
            if type(days) is not list or not 1 <= len(days) <= 7 or any(type(day) is not int or not 1 <= day <= 7 for day in days):
                _invalid()
            if days != sorted(set(days)):
                _invalid()
    return deepcopy(value)
