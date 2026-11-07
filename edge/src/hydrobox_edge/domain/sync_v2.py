"""Explicit Sync v2 envelope in the same flow; v1 remains closed and unchanged."""
from collections.abc import Mapping, Sequence
from uuid import NAMESPACE_URL, uuid5

from . import sync_v1 as v1
from .automation_omission import EVENT_TYPE, validate_omission
from .automation_omission_v2 import validate_omission as validate_timed_omission
from .automation_policy_omission import REASONS as POLICY_REASONS, validate_policy_omission


def batch_uuid_for(device_key: str, event_uuids: Sequence[str]) -> str:
    v1.batch_uuid_for(device_key, event_uuids)
    return str(uuid5(NAMESPACE_URL, f"hydrobox-sync-batch-v2:{device_key}:{','.join(event_uuids)}"))


def validate_event(event: Mapping, *, device_key: str) -> None:
    if not isinstance(event, Mapping):
        v1._invalid("Sync event must be an object")
    if event.get("event_type") != EVENT_TYPE:
        v1.validate_event(event, device_key=device_key)
        return
    v1._require_fields(event, v1._EVENT_KEYS, "sync event")
    v1._require_uuid(event["event_uuid"], "event_uuid")
    v1._require_key(device_key, "device_key")
    if type(event["payload_version"]) is not int or event["payload_version"] not in (1, 2):
        v1._invalid("omission event requires explicit payload_version 1 or 2")
    if event["source_key"] != device_key:
        raise v1.SyncContractError("sync.identity_mismatch", "Sync event source does not match device")
    sequence = event["source_sequence"]
    if type(sequence) is not int or not 1 <= sequence <= v1.MAX_SEQUENCE:
        v1._invalid("source_sequence outside supported range")
    body = event["payload"]
    if event['payload_version'] == 2:
        reason = body.get('reason') if isinstance(body, Mapping) else None
        (validate_policy_omission if type(reason) is str and reason in POLICY_REASONS else validate_timed_omission)(body)
    else:
        validate_omission(body)
    if (event["aggregate_type"] != "automation_execution" or event["aggregate_key"] != body["execution_uuid"]
            or event["occurred_at"] != body["decided_at"] or event["correlation_uuid"] != body.get("winner_command_uuid")
            or event["causation_uuid"] is not None):
        v1._invalid("omission envelope does not bind its original resolution")


def validate_batch(batch: Mapping, *, expected_device_key: str | None = None) -> None:
    if not isinstance(batch, Mapping):
        v1._invalid("Sync batch must be an object")
    v1._require_fields(batch, v1._BATCH_KEYS, "sync batch")
    if type(batch["payload_version"]) is not int or batch["payload_version"] != 2:
        v1._invalid("explicit Sync v2 envelope required")
    v1._require_uuid(batch["batch_uuid"], "batch_uuid")
    device = v1._require_key(batch["device_key"], "device_key")
    if expected_device_key is not None and device != expected_device_key:
        raise v1.SyncContractError("sync.identity_mismatch", "Sync batch device does not match")
    events = batch["events"]
    if not isinstance(events, list) or not 1 <= len(events) <= v1.MAX_BATCH_EVENTS:
        v1._invalid("batch requires between 1 and 100 events")
    ids, previous = [], 0
    for event in events:
        validate_event(event, device_key=device)
        if event["event_uuid"] in ids:
            v1._invalid("duplicate event identity")
        if event["source_sequence"] <= previous:
            raise v1.SyncContractError("sync.sequence_conflict", "source_sequence must be strictly increasing")
        previous = event["source_sequence"]
        ids.append(event["event_uuid"])
    if batch["batch_uuid"] != batch_uuid_for(device, ids):
        v1._invalid("Sync v2 batch identity mismatch")
