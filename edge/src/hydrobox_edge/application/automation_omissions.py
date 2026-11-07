"""Publish the original logical calendar resolution, never a new control action."""
from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from typing import Any

from ..domain import automation_omission as omission
from ..domain import automation_omission_v2 as timed_omission
from ..domain import automation_policy_omission as policy_omission
from ..domain import control_authority as authority
from ..domain.command_registration import intent_hash, validate_receipt
from ..domain.errors import ProtocolViolation, StoreError
from ..ports.event_store import EventStore


def _original_omission(
    store: EventStore, execution_uuid: str, *, site_key: str, device_key: str,
    require_receipts: bool = False, _timed: bool = False,
) -> Mapping[str, Any]:
    try:
        body = (store.timed_automation_omission if _timed else store.automation_omission)(execution_uuid)
        if body is None:
            raise StoreError("calendar omission original decision absent")
        command = store.command_record(body["winner_command_uuid"])
        if command is None or command["origin"] != "automation":
            raise StoreError("calendar omission original winner absent")
        payload = command["payload"]
        registration = payload["local_registration"]
        if (payload["local_site_key"] != site_key or registration["device_key"] != device_key
                or payload["local_intent_hash"] != intent_hash(registration)
                or registration["command_uuid"] != body["winner_command_uuid"]
                or registration["actor"]["execution_uuid"] != body["winner_execution_uuid"]
                or registration["actor"]["kind"] != "automation"
                or registration["actuator_key"] != body["actuator_key"]
                or registration["actor"]["scheduled_for"] != body["scheduled_for"]):
            raise StoreError("calendar omission original winner identity mismatch")
        change = store.authority_change(registration["authority_change_uuid"])
        if (change is None or change["mode"] != "automatic" or change["site_key"] != site_key
                or change["device_key"] != device_key or change["actuator_key"] != body["actuator_key"]):
            raise StoreError("calendar omission original automatic authority mismatch")
        authority.validate_change(change)
        if datetime.fromisoformat(change["occurred_at"].replace("Z", "+00:00")) > datetime.fromisoformat(registration["admitted_at"].replace("Z", "+00:00")):
            raise StoreError("calendar omission authority postdates the original admission")
        result = {**body, "authority_change_uuid": registration["authority_change_uuid"]}
        (timed_omission if _timed else omission).validate_omission(result)
        if require_receipts:
            registered = store.local_command_registration(body["winner_command_uuid"])
            published = store.authority_publication(registration["authority_change_uuid"])
            if (registered is None or registered["receipt"] is None or published is None
                    or published["receipt"] is None or published["payload"] != change):
                raise StoreError("calendar omission original dependencies not acknowledged")
            validate_receipt(registered["receipt"], registration=registration)
            authority.validate_receipt(published["receipt"], change=change)
        return result
    except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
        raise StoreError("calendar omission original evidence is invalid") from error


def original_omission(store: EventStore, execution_uuid: str, *, site_key: str,
                      device_key: str, require_receipts: bool = False) -> Mapping[str, Any]:
    return _original_omission(store, execution_uuid, site_key=site_key, device_key=device_key,
                              require_receipts=require_receipts)


def enqueue_original_omission(
    store: EventStore, execution_uuid: str, *, site_key: str, device_key: str,
) -> int:
    """Caller owns the existing transaction; no clock/head/catalogue recapture."""
    payload = original_omission(store, execution_uuid, site_key=site_key, device_key=device_key)
    return store.enqueue_outbox(omission.OUTBOX_TOPIC, payload, omission.omission_key(execution_uuid))


def original_timed_omission(store: EventStore, execution_uuid: str, *, site_key: str,
                            device_key: str, require_receipts: bool = False) -> Mapping[str, Any]:
    return _original_omission(store, execution_uuid, site_key=site_key, device_key=device_key,
                              require_receipts=require_receipts, _timed=True)


def enqueue_original_timed_omission(store: EventStore, execution_uuid: str, *, site_key: str, device_key: str) -> int:
    payload = original_timed_omission(store, execution_uuid, site_key=site_key, device_key=device_key)
    return store.enqueue_outbox(timed_omission.OUTBOX_TOPIC, payload, timed_omission.omission_key(execution_uuid))


def original_policy_omission(store: EventStore, execution_uuid: str, *, site_key: str,
                             device_key: str, require_receipts: bool = False) -> Mapping[str, Any]:
    """Read the immutable decision, never today's definition, head or clock."""
    try:
        original = store.automation_policy_skip(execution_uuid)
        if original is None or (original['site_key'], original['device_key']) != (site_key, device_key):
            raise StoreError('policy omission original scope absent or mismatched')
        body = {key: original[key] for key in policy_omission.FIELDS}
        body['action'] = dict(body['action'])
        if body['action']['action_key'] == 'nutrient_dose':
            # The feed already enforces three-decimal logical quantities. Change
            # only their wire representation; never round or calculate a duration.
            quantity = Decimal(str(body['action']['amount_ml']))
            wire = format(quantity, '.3f')
            if quantity != Decimal(wire):
                raise StoreError('policy omission original amount would be rounded')
            body['action']['amount_ml'] = wire
        policy_omission.validate_policy_omission(body)
        if require_receipts:
            proof = body['proof']
            identifiers = ([proof['change_uuid']] if body['reason'] == 'local_priority'
                else [proof['requested_change_uuid'], proof['observed_change_uuid']]
                if body['reason'] == 'authority_changed' else [])
            for identifier in identifiers:
                change = store.authority_change(identifier)
                published = store.authority_publication(identifier)
                if (change is None or published is None or published['receipt'] is None
                        or published['payload'] != change):
                    raise StoreError('policy omission original authority not acknowledged')
                authority.validate_receipt(published['receipt'], change=change)
        return body
    except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
        raise StoreError('policy omission original evidence is invalid') from error


def enqueue_original_policy_omission(store: EventStore, execution_uuid: str, *, site_key: str, device_key: str) -> int:
    payload = original_policy_omission(store, execution_uuid, site_key=site_key, device_key=device_key)
    return store.enqueue_outbox(policy_omission.OUTBOX_TOPIC, payload, policy_omission.omission_key(execution_uuid))
