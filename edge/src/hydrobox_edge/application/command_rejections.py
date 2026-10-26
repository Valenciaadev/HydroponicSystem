"""Recover only the original durable pre-dispatch decision, never today's head."""

from collections.abc import Mapping
from datetime import datetime
import hashlib
from typing import Any

from ..domain.control_authority import COMMAND_SCHEMA, decode_fenced_command
from ..domain.errors import ProtocolViolation, StoreError
from ..domain.sync_v1 import validate_command_rejection
from ..ports.event_store import EventStore


def rejection_key(command_uuid: str) -> str:
    return f"command:{command_uuid}:rejected"


def original_rejection(
    store: EventStore, record: Mapping[str, Any], *, site_key: str, device_key: str,
) -> Mapping[str, Any]:
    """Validate evidence shared by ingress, historical recovery and the mapper."""
    try:
        if record["schema"] != COMMAND_SCHEMA or record["status"] not in {"rejected", "expired"}:
            raise StoreError("command rejection requires a terminal v2 inbox record")
        if hashlib.sha256(record["payload"]).hexdigest() != record["payload_hash"]:
            raise StoreError("command rejection original bytes failed their hash")
        envelope = decode_fenced_command(record["topic"], record["payload"])
        command_uuid = envelope["payload"]["command_uuid"]
        if (envelope["site_key"] != site_key or envelope["device_key"] != device_key
                or record["message_id"] != command_uuid or record["expires_at"] != envelope["expires_at"]):
            raise StoreError("command rejection original identity mismatch")
        if store.command_record(command_uuid) is not None:
            raise StoreError("a physically admitted command cannot have a pre-dispatch rejection")
        decisions = list(store.journal_events(
            aggregate_id=command_uuid, event_type=f"mqtt.message.{record['status']}", limit=2,
        ))
        if len(decisions) != 1:
            raise StoreError("command rejection lacks one unambiguous original decision")
        decision = decisions[0]["payload"]
        reason, code = (
            ("message_expired", "mqtt.message_expired") if record["status"] == "expired"
            else ("authority_conflict", "sync.authority_conflict")
        )
        if (decision["message_id"] != command_uuid or decision["code"] != code
                or decision["authority_change_uuid"] != envelope["authority_change_uuid"]):
            raise StoreError("command rejection does not match its original journal decision")
        # 6b78065 stored the decision time in journal.created_at. New records also
        # retain the ingress clock explicitly. Neither is replaced during recovery.
        at = decision.get("rejected_at", decisions[0]["created_at"])
        payload = {
            "command_uuid": command_uuid, "actuator_key": envelope["payload"]["actuator_key"],
            "authority_change_uuid": envelope["authority_change_uuid"],
            "reason": reason, "rejected_at": at,
        }
        validate_command_rejection(payload, command_uuid, at)
        rejected = datetime.fromisoformat(at.replace("Z", "+00:00"))
        requested = datetime.fromisoformat(envelope["payload"]["requested_at"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(envelope["expires_at"].replace("Z", "+00:00"))
        if rejected < requested or (reason == "message_expired" and rejected < expires):
            raise StoreError("command rejection predates its original request or expiration")
        return payload
    except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
        raise StoreError("command rejection original evidence is invalid") from error


def enqueue_original_rejection(
    store: EventStore, record: Mapping[str, Any], *, site_key: str, device_key: str,
) -> None:
    """Caller owns the existing transaction; enqueue itself never dispatches."""
    payload = original_rejection(store, record, site_key=site_key, device_key=device_key)
    store.enqueue_outbox("command_rejected", payload, rejection_key(payload["command_uuid"]))
