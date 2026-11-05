"""Original winnerless calendar facts in the existing outbox/Sync flow."""
from ..domain import automation_omission_v2 as omission
from ..domain.errors import ProtocolViolation, StoreError
from ..ports.event_store import EventStore


def original_conflict_omission(store: EventStore, execution_uuid: str, *, site_key: str, device_key: str):
    try:
        occurrence = store.automation_occurrence(execution_uuid)
        if occurrence is None:
            raise StoreError('calendar conflict lacks original occurrence')
        group = store.automation_duration_conflict(site_key=site_key, device_key=device_key,
            actuator_key=occurrence['definition']['action']['actuator_key'], scheduled_for=occurrence['scheduled_for'])
        if group is None:
            raise StoreError('calendar conflict lacks original scoped resolution')
        member = next((item for item in group['occurrences'] if item['execution_uuid'] == execution_uuid), None)
        if member is None:
            raise StoreError('calendar occurrence is not a member of the original conflict')
        if group['reason'] == 'activation_conflict':
            peers = [item for item in group['occurrences'] if ('duration_seconds' in item) != ('duration_seconds' in member)]
        else:
            peers = [item for item in group['occurrences'] if item['duration_seconds'] != member['duration_seconds']]
        witnesses = sorted(peers, key=lambda item: item['execution_uuid'])
        if not witnesses:
            raise StoreError('calendar conflict lacks original incompatible witness')
        result = {**member, 'actuator_key': group['actuator_key'], 'scheduled_for': group['scheduled_for'],
                  'reason': group['reason'], 'decided_at': group['decided_at'], 'witness': dict(witnesses[0])}
        omission.validate_omission(result)
        return result
    except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
        raise StoreError('calendar conflict original evidence is invalid') from error


def enqueue_original_conflict(store: EventStore, execution_uuid: str, *, site_key: str, device_key: str):
    """Caller owns the existing transaction. No current clock/head/catalog reads."""
    payload = original_conflict_omission(store, execution_uuid, site_key=site_key, device_key=device_key)
    return store.enqueue_outbox(omission.OUTBOX_TOPIC, payload, omission.omission_key(execution_uuid))
