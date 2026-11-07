"""Map the existing outbox to explicit Sync envelopes, preserving legacy v1."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ..domain.errors import ProtocolViolation, StoreError
from ..domain.sync_v1 import batch_uuid_for, event_uuid_for, validate_batch
from ..domain import sync_v2
from ..domain import automation_omission as omission
from ..domain import automation_omission_v2 as timed_omission
from ..domain import automation_policy_omission as policy_omission
from ..domain.command_registration import LOCAL_ORIGINS, validate_receipt
from ..domain import control_authority as authority
from ..ports.event_store import EventStore
from .command_rejections import original_rejection, rejection_key
from .automation_omissions import original_omission, original_timed_omission, original_policy_omission
from .automation_conflicts import original_conflict_omission


@dataclass(frozen=True)
class MappedSyncBatch:
    batch: Mapping[str, Any]
    item_ids_by_event: Mapping[str, tuple[int, ...]]

    @property
    def item_ids(self) -> tuple[int, ...]:
        return tuple(
            item_id
            for event_ids in self.item_ids_by_event.values()
            for item_id in event_ids
        )


class SyncV1EventMapper:
    def __init__(self, *, store: EventStore, site_key: str, device_key: str):
        if not site_key or not device_key:
            raise ValueError("sync mapper identity is required")
        self._store = store
        self._site_key = site_key
        self._device_key = device_key

    @property
    def site_key(self) -> str:
        return self._site_key

    @property
    def device_key(self) -> str:
        return self._device_key

    def pending_batch(
        self, *, limit: int = 100, due_at: str | None = None
    ) -> MappedSyncBatch | None:
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("sync v1 event limit must be between 1 and 100")
        records = list(self._store.pending_sync_outbox(1000))
        telemetry_items = [item for item in records if item["topic"] == "telemetry"]
        events: list[Mapping[str, Any]] = []
        item_ids_by_event: dict[str, tuple[int, ...]] = {}
        for item in records:
            if len(events) == limit:
                break
            if item["topic"] == "telemetry":
                continue
            if not _is_due(item, due_at):
                break
            if item["topic"] in {"command_received", "command_accepted", "command_result"}:
                command = self._store.command_record(item["payload"].get("command_uuid", ""))
                if command is not None and command["origin"] in LOCAL_ORIGINS:
                    registration = self._store.local_command_registration(command["command_uuid"])
                    if registration is None or registration["receipt"] is None:
                        continue
                    original = command["payload"]
                    if (original.get("local_site_key") != self._site_key
                            or original["local_registration"].get("device_key") != self._device_key):
                        raise ProtocolViolation("local command result identity mismatch")
                    validate_receipt(registration["receipt"], registration=original["local_registration"])
                    if command["origin"] == "automation":
                        intent = original["local_registration"]
                        change = self._store.authority_change(intent["authority_change_uuid"])
                        publication = self._store.authority_publication(intent["authority_change_uuid"])
                        if (change is None or publication is None or publication["receipt"] is None
                                or publication["payload"] != change or change["mode"] != "automatic"
                                or change["site_key"] != self._site_key or change["device_key"] != self._device_key
                                or change["actuator_key"] != command["actuator_key"]):
                            raise ProtocolViolation("calendar result original authority mismatch")
                        authority.validate_receipt(publication["receipt"], change=change)
                    if command["origin"] == "local_recovery":
                        publication = self._store.local_command_authority(command["command_uuid"])
                        if publication is None or publication["receipt"] is None:
                            continue
                        change = publication["payload"]
                        if (change["command_uuid"] != command["command_uuid"] or change["site_key"] != self._site_key
                                or change["device_key"] != self._device_key or change["actuator_key"] != command["actuator_key"]):
                            raise ProtocolViolation("local result authority identity mismatch")
                        authority.validate_receipt(publication["receipt"], change=change)
            event, covered = self._map_item(item, telemetry_items)
            event_uuid = str(event["event_uuid"])
            events.append(event)
            item_ids_by_event[event_uuid] = tuple(covered)
        if not events:
            return None
        versioned = any(event["event_type"] == omission.EVENT_TYPE for event in events)
        identity = sync_v2.batch_uuid_for if versioned else batch_uuid_for
        validate = sync_v2.validate_batch if versioned else validate_batch
        batch = {
            "batch_uuid": identity(
                self._device_key, [str(event["event_uuid"]) for event in events]
            ),
            "payload_version": 2 if versioned else 1,
            "device_key": self._device_key,
            "events": events,
        }
        validate(batch, expected_device_key=self._device_key)
        return MappedSyncBatch(batch, item_ids_by_event)

    def _map_item(
        self,
        item: Mapping[str, Any],
        telemetry_items: Sequence[Mapping[str, Any]],
    ) -> tuple[Mapping[str, Any], Sequence[int]]:
        topic = str(item["topic"])
        payload = item["payload"]
        if not isinstance(payload, Mapping):
            raise ProtocolViolation("outbox payload must be an object")
        try:
            if topic == "telemetry_batch":
                return self._telemetry(item, payload, telemetry_items)
            mapping = {
                policy_omission.OUTBOX_TOPIC: self._automation_policy_omission,
                timed_omission.OUTBOX_TOPIC: self._automation_duration_conflict,
                omission.OUTBOX_TOPIC: self._automation_omission,
                "command_received": self._command_received,
                "command_rejected": self._command_rejected,
                "command_accepted": self._command_accepted,
                "command_result": self._command_result,
                "reported_state": self._reported_state,
                "dosing_received": self._dosing_received,
                "nutrient_applied": self._nutrient_applied,
                "health": self._health,
            }.get(topic)
            if mapping is None:
                raise ProtocolViolation(f"unsupported Edge outbox topic {topic}")
            return mapping(item, payload), [int(item["id"])]
        except KeyError as error:
            raise ProtocolViolation(
                f"Edge outbox payload for {topic} is incomplete"
            ) from error

    def _automation_policy_omission(self, item: Mapping[str, Any], payload: Mapping[str, Any]) -> Mapping[str, Any]:
        original = original_policy_omission(self._store, payload['execution_uuid'],
            site_key=self._site_key, device_key=self._device_key, require_receipts=True)
        if payload != original or item['idempotency_key'] != policy_omission.omission_key(original['execution_uuid']):
            raise StoreError('policy omission outbox differs from its original decision')
        return {**self._event(item, event_type=policy_omission.EVENT_TYPE, aggregate_type='automation_execution',
            aggregate_key=original['execution_uuid'], correlation_uuid=None,
            payload=original, occurred_at=original['decided_at']), 'payload_version': policy_omission.PAYLOAD_VERSION}

    def _automation_omission(self, item: Mapping[str, Any], payload: Mapping[str, Any]) -> Mapping[str, Any]:
        original = original_omission(self._store, payload["execution_uuid"], site_key=self._site_key,
                                     device_key=self._device_key, require_receipts=True)
        if payload != original or item["idempotency_key"] != omission.omission_key(original["execution_uuid"]):
            raise StoreError("calendar omission outbox differs from its original decision")
        return self._event(item, event_type=omission.EVENT_TYPE, aggregate_type="automation_execution",
                           aggregate_key=original["execution_uuid"], correlation_uuid=original["winner_command_uuid"],
                           payload=original, occurred_at=original["decided_at"])

    def _automation_duration_conflict(self, item: Mapping[str, Any], payload: Mapping[str, Any]) -> Mapping[str, Any]:
        winning = payload.get('reason') in ('simultaneous_off', 'redundant_duration')
        if winning:
            original = original_timed_omission(self._store, payload['execution_uuid'],
                site_key=self._site_key, device_key=self._device_key, require_receipts=True)
        else:
            original = original_conflict_omission(self._store, payload['execution_uuid'],
                site_key=self._site_key, device_key=self._device_key)
        if payload != original or item['idempotency_key'] != timed_omission.omission_key(payload['execution_uuid']):
            raise StoreError('timed outbox differs from original conflict resolution')
        return {**self._event(item, event_type=timed_omission.EVENT_TYPE, aggregate_type='automation_execution',
            aggregate_key=original['execution_uuid'], correlation_uuid=original.get('winner_command_uuid'), payload=original,
            occurred_at=original['decided_at']), 'payload_version': timed_omission.PAYLOAD_VERSION}

    def _telemetry(
        self,
        item: Mapping[str, Any],
        payload: Mapping[str, Any],
        telemetry_items: Sequence[Mapping[str, Any]],
    ) -> tuple[Mapping[str, Any], Sequence[int]]:
        boot_id = str(payload.get("boot_id", ""))
        batch_seq = payload.get("batch_seq")
        if type(batch_seq) is not int:
            raise ProtocolViolation("telemetry summary batch identity is invalid")
        record = self._store.telemetry_batch_record(boot_id, batch_seq)
        if record is None or record["status"] not in {"complete", "partial"}:
            raise StoreError("telemetry summary has no durable closed batch")
        readings = []
        for sample in record["readings"]:
            reading = {
                key: sample[key]
                for key in ("sensor_key", "unit", "status", "uptime_ms")
            }
            if sample["status"] == "ok":
                reading["value"] = sample["value"]
            else:
                reading["error_code"] = sample["error_code"]
            readings.append(reading)
        event_uuid = self._event_uuid(item)
        event = self._event(
            item,
            event_uuid=event_uuid,
            event_type="telemetry.measurement_captured",
            occurred_at=str(record["closed_at"]),
            aggregate_type="measurement",
            aggregate_key=event_uuid,
            correlation_uuid=None,
            payload={
                "measurement_uuid": event_uuid,
                "boot_id": boot_id,
                "edge_session": record["edge_session"],
                "batch_seq": batch_seq,
                "batch_status": record["status"],
                "readings": readings,
            },
        )
        covered = [
            int(sample_item["id"])
            for sample_item in telemetry_items
            if sample_item["payload"].get("boot_id") == boot_id
            and sample_item["payload"].get("batch_seq") == batch_seq
        ]
        covered.append(int(item["id"]))
        return event, covered

    def _command_received(self, item, payload):
        command_uuid = str(payload.get("command_uuid", ""))
        return self._event(
            item,
            event_type="command.received",
            occurred_at=str(payload.get("received_at", "")),
            aggregate_type="command",
            aggregate_key=command_uuid,
            correlation_uuid=command_uuid,
            payload=dict(payload),
        )

    def _command_rejected(self, item, payload):
        command_uuid = payload.get("command_uuid", "")
        record = self._store.mqtt_message_record(command_uuid)
        if record is None:
            raise StoreError("command rejection lacks its original inbox")
        original = original_rejection(
            self._store, record, site_key=self._site_key, device_key=self._device_key,
        )
        if dict(payload) != original or item["idempotency_key"] != rejection_key(command_uuid):
            raise StoreError("command rejection outbox does not match original evidence")
        return self._event(
            item, event_type="command.rejected", aggregate_type="command",
            aggregate_key=command_uuid, correlation_uuid=command_uuid,
            occurred_at=original["rejected_at"], payload=original,
        )

    def _command_accepted(self, item, payload):
        command_uuid = str(payload.get("command_uuid", ""))
        return self._event(
            item,
            event_type="command.accepted",
            aggregate_type="command",
            aggregate_key=command_uuid,
            correlation_uuid=command_uuid,
            payload=dict(payload),
        )

    def _command_result(self, item, payload):
        command_uuid = str(payload.get("command_uuid", ""))
        status = payload.get("status")
        if status == "completed":
            event_type = "command.completed"
            mapped_payload = {
                key: payload[key]
                for key in ("command_uuid", "boot_id", "edge_session", "uptime_ms", "basis")
            }
        elif status in {"failed", "expired"}:
            event_type = "command.failed"
            mapped_payload = {
                "command_uuid": command_uuid,
                "outcome": status,
                "code": payload["code"],
                "uptime_ms": payload["uptime_ms"],
            }
        else:
            raise ProtocolViolation("command result status is invalid")
        return self._event(
            item,
            event_type=event_type,
            aggregate_type="command",
            aggregate_key=command_uuid,
            correlation_uuid=command_uuid,
            payload=mapped_payload,
        )

    def _reported_state(self, item, payload):
        command_uuid = payload.get("command_uuid")
        return self._event(
            item,
            event_type="actuator.state_reported",
            aggregate_type="actuator",
            aggregate_key=str(payload.get("actuator_key", "")),
            correlation_uuid=command_uuid,
            payload=dict(payload),
        )

    def _dosing_received(self, item, payload):
        request_uuid = str(payload.get("request_uuid", ""))
        return self._event(
            item,
            event_type="dosing_request.received",
            occurred_at=str(payload.get("received_at", "")),
            aggregate_type="dosing_request",
            aggregate_key=request_uuid,
            correlation_uuid=request_uuid,
            payload=dict(payload),
        )

    def _nutrient_applied(self, item, payload):
        return self._event(
            item,
            event_type="nutrient.applied",
            occurred_at=str(payload.get("applied_at", "")),
            aggregate_type="nutrient_application",
            aggregate_key=str(payload.get("application_uuid", "")),
            correlation_uuid=payload.get("request_uuid"),
            payload=dict(payload),
        )

    def _health(self, item, payload):
        return self._event(
            item,
            event_type="device.health_reported",
            occurred_at=str(payload.get("observed_at", "")),
            aggregate_type="device",
            aggregate_key=self._device_key,
            correlation_uuid=None,
            payload=dict(payload),
        )

    def _event(
        self,
        item: Mapping[str, Any],
        *,
        event_type: str,
        aggregate_type: str,
        aggregate_key: str,
        correlation_uuid: object,
        payload: Mapping[str, Any],
        event_uuid: str | None = None,
        occurred_at: str | None = None,
    ) -> Mapping[str, Any]:
        return {
            "event_uuid": event_uuid or self._event_uuid(item),
            "event_type": event_type,
            "payload_version": 1,
            "source_key": self._device_key,
            "source_sequence": int(item["id"]),
            "occurred_at": occurred_at or str(item["created_at"]),
            "aggregate_type": aggregate_type,
            "aggregate_key": aggregate_key,
            "correlation_uuid": correlation_uuid,
            "causation_uuid": None,
            "payload": dict(payload),
        }

    def _event_uuid(self, item: Mapping[str, Any]) -> str:
        return event_uuid_for(
            self._site_key, self._device_key, str(item["idempotency_key"])
        )


def _is_due(item: Mapping[str, Any], due_at: str | None) -> bool:
    next_attempt = item.get("next_attempt_at")
    return due_at is None or next_attempt is None or str(next_attempt) <= due_at
