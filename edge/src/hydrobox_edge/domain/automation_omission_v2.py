"""Explicit payload v2: original timed omissions, including conflicts without winner.

Pure preparation only. This module does not extend Sync validators or admit I/O.
"""
import hashlib
from uuid import UUID

from .automation_omission import EVENT_TYPE, omission_key
from .automation_registration import command_id
from .automations import occurrence_id, parse_calendar_utc, validate_revision
from .errors import ProtocolViolation
from .local_command_registration import REVERSIBLE_ACTUATORS, _fields, _integer
from .sync_v1 import SyncContractError, _require_uuid, canonical_json


PAYLOAD_VERSION = 2
OUTBOX_TOPIC = 'automation_omission_v2'
COMMON = {'execution_uuid', 'rule_uuid', 'rule_version', 'definition_hash', 'scheduled_for',
          'actuator_key', 'duration_seconds', 'snapshot_revision', 'reason', 'decided_at'}
WINNER = {'winner_execution_uuid', 'winner_command_uuid', 'authority_change_uuid'}
WITNESS = {'execution_uuid', 'rule_uuid', 'rule_version', 'definition_hash', 'snapshot_revision', 'duration_seconds'}


def _snapshot(value, scheduled_for, *, timed=True):
    _require_uuid(value['rule_uuid'], 'rule_uuid')
    _require_uuid(value['execution_uuid'], 'execution_uuid')
    _integer(value['rule_version'], 1, 4294967295)
    if timed:
        _integer(value['duration_seconds'], 1, 4294967295)
    elif type(value['target_state']) is not int or value['target_state'] != 1:
        _invalid()
    validate_revision(value['definition_hash'])
    validate_revision(value['snapshot_revision'])
    if value['execution_uuid'] != occurrence_id(value['rule_uuid'], scheduled_for):
        _invalid()


def validate_omission(value: object) -> None:
    try:
        if type(value) is not dict or type(value.get('reason')) is not str:
            _invalid()
        activation = value['reason'] == 'activation_conflict'
        conflict = value['reason'] in ('duration_conflict', 'activation_conflict')
        timed = not activation or 'duration_seconds' in value
        if not conflict and value['reason'] not in ('simultaneous_off', 'redundant_duration'):
            _invalid()
        common = COMMON if timed else (COMMON - {'duration_seconds'}) | {'target_state'}
        _fields(value, common | ({'witness'} if conflict else WINNER))
        due = parse_calendar_utc(value['scheduled_for'])
        if parse_calendar_utc(value['decided_at']) < due:
            _invalid()
        if type(value['actuator_key']) is not str or value['actuator_key'] not in REVERSIBLE_ACTUATORS:
            _invalid()
        _snapshot(value, value['scheduled_for'], timed=timed)
        if conflict:
            witness = value['witness']
            witness_timed = not timed if activation else True
            fields = WITNESS if witness_timed else (WITNESS - {'duration_seconds'}) | {'target_state'}
            _fields(witness, fields)
            _snapshot(witness, value['scheduled_for'], timed=witness_timed)
            if (witness['execution_uuid'] == value['execution_uuid']
                    or (not activation and witness['duration_seconds'] == value['duration_seconds'])
                    or witness['snapshot_revision'] != value['snapshot_revision']):
                _invalid()
        else:
            for field in WINNER:
                _require_uuid(value[field], field)
            if (UUID(value['winner_execution_uuid']).version != 5
                    or value['winner_execution_uuid'] == value['execution_uuid']
                    or value['winner_command_uuid'] != command_id(value['winner_execution_uuid'])):
                _invalid()
    except (KeyError, ProtocolViolation, ValueError, TypeError) as error:
        raise SyncContractError('sync.automation_omission_invalid', 'invalid timed calendar omission') from error


def omission_hash(value: object) -> str:
    validate_omission(value)
    return hashlib.sha256(canonical_json(value).encode('ascii')).hexdigest()


def _invalid():
    raise SyncContractError('sync.automation_omission_invalid', 'invalid timed calendar omission')
