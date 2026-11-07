"""Closed policy-omission variant of Sync2; never a command or permission."""
from datetime import timedelta
import hashlib
import re

from .automation_omission import EVENT_TYPE, omission_key
from .automations import ACTUATORS, NUTRIENTS, occurrence_id, parse_calendar_utc, validate_revision
from .errors import ProtocolViolation
from .local_command_registration import REVERSIBLE_ACTUATORS, _fields, _integer
from .sync_v1 import SyncContractError, _require_uuid, canonical_json

PAYLOAD_VERSION = 2
OUTBOX_TOPIC = 'automation_policy_omission'
REASONS = frozenset({'misfire', 'local_priority', 'external_hold', 'authority_changed'})
FIELDS = {'execution_uuid', 'rule_uuid', 'rule_version', 'definition_hash', 'snapshot_revision',
          'scheduled_for', 'action', 'reason', 'decided_at', 'proof'}


def _hold_time(value):
    if type(value) is not str or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.(?:[0-9]{3}|[0-9]{6})Z', value):
        _invalid()
    return parse_calendar_utc(value[:-1] + '000Z' if len(value) == 24 else value)


def validate_policy_omission(value):
    try:
        _fields(value, FIELDS)
        reason = value['reason']
        if type(reason) is not str or reason not in REASONS:
            _invalid()
        due = parse_calendar_utc(value['scheduled_for'])
        decided = parse_calendar_utc(value['decided_at'])
        _require_uuid(value['rule_uuid'], 'rule_uuid')
        if value['execution_uuid'] != occurrence_id(value['rule_uuid'], value['scheduled_for']) or decided < due:
            _invalid()
        _integer(value['rule_version'], 1, 4294967295)
        validate_revision(value['definition_hash'])
        validate_revision(value['snapshot_revision'])
        action = value['action']
        if type(action) is not dict or type(action.get('actuator_key')) is not str or action['actuator_key'] not in ACTUATORS:
            _invalid()
        kind = action.get('action_key')
        if kind == 'set_state':
            _fields(action, {'action_key', 'actuator_key', 'target_state'})
            _integer(action['target_state'], 0, 1)
        elif kind == 'run_for':
            _fields(action, {'action_key', 'actuator_key', 'duration_seconds'})
            _integer(action['duration_seconds'], 1, 4294967295)
        elif kind == 'nutrient_dose':
            _fields(action, {'action_key', 'actuator_key', 'nutrient_key', 'amount_ml'})
            if (type(action['nutrient_key']) is not str or NUTRIENTS.get(action['nutrient_key']) != action['actuator_key']
                    or type(action['amount_ml']) is not str
                    or not re.fullmatch(r'(?:0|[1-9][0-9]{0,6})\.[0-9]{3}', action['amount_ml'])
                    or action['amount_ml'] == '0.000'):
                _invalid()
        else:
            _invalid()
        proof = value['proof']
        if type(proof) is not dict or proof.get('kind') != reason:
            _invalid()
        if reason == 'misfire':
            _fields(proof, {'kind', 'grace_seconds'})
            _integer(proof['grace_seconds'], 1, 3600)
            if decided - due <= timedelta(seconds=proof['grace_seconds']):
                _invalid()
        elif reason == 'external_hold':
            _fields(proof, {'kind', 'hold'})
            hold = proof['hold']
            _fields(hold, {'actuator_key', 'command_uuid', 'updated_at', 'hold_until'})
            _require_uuid(hold['command_uuid'], 'hold command_uuid')
            if hold['actuator_key'] not in (action['actuator_key'], '*') or not _hold_time(hold['updated_at']) <= decided < _hold_time(hold['hold_until']):
                _invalid()
        else:
            if action['actuator_key'] not in REVERSIBLE_ACTUATORS:
                _invalid()
            if reason == 'local_priority':
                _fields(proof, {'kind', 'change_uuid'})
                _require_uuid(proof['change_uuid'], 'change_uuid')
            else:
                _fields(proof, {'kind', 'requested_change_uuid', 'observed_change_uuid'})
                for field in ('requested_change_uuid', 'observed_change_uuid'):
                    _require_uuid(proof[field], field)
                if proof['requested_change_uuid'] == proof['observed_change_uuid']:
                    _invalid()
    except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
        raise SyncContractError('sync.automation_omission_invalid', 'invalid policy calendar omission') from error


def omission_hash(value):
    validate_policy_omission(value)
    return hashlib.sha256(canonical_json(value).encode('ascii')).hexdigest()


def _invalid():
    raise SyncContractError('sync.automation_omission_invalid', 'invalid policy calendar omission')
