"""Shared durable MQTT/HTTPS inbox and original-reference physical admission."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone

from ..domain.errors import CommandHandoffBlocked, StoreError, TransientAdapterError
from ..domain.control_authority import (
    COMMAND_SCHEMA, authorize_fenced_command, decode_fenced_command,
)
from ..domain.mqtt_v1 import MqttContractError, decode_message
from ..domain.sync_v1 import SyncContractError
from ..ports.event_store import EventStore
from .command_rejections import enqueue_original_rejection
from .desktop_command_ingress import DesktopCommandIngress


@dataclass(frozen=True)
class MqttIngressResult:
    message_id: str
    disposition: str
    status: str
    handed_off: bool


class MqttIntentIngress:
    def __init__(
        self,
        *,
        store: EventStore,
        site_key: str,
        device_key: str,
        command_ingress: DesktopCommandIngress | None = None,
    ):
        if not site_key or not device_key:
            raise ValueError("MQTT ingress site_key and device_key are required")
        self._store = store
        self._site_key = site_key
        self._device_key = device_key
        self._command_ingress = command_ingress

    async def handle(
        self,
        topic: str,
        wire: bytes,
        *,
        now: datetime | None = None,
        transport: str = "mqtt",
    ) -> MqttIngressResult:
        if transport not in {"mqtt", "https"}:
            raise ValueError("intent transport must be mqtt or https")
        clock = now or datetime.now(timezone.utc)
        if clock.tzinfo is None or clock.utcoffset() is None:
            raise ValueError("intent clock must be timezone-aware")
        envelope = (
            decode_fenced_command(topic, wire)
            if topic.startswith("hydrobox/v2/")
            else decode_message(topic, wire, now=clock)
        )
        if (
            envelope["site_key"] != self._site_key
            or envelope["device_key"] != self._device_key
        ):
            raise MqttContractError(
                "mqtt.topic_mismatch", "MQTT message is not addressed to this Edge identity"
            )

        message_id = str(envelope["message_id"])
        with self._store.transaction():
            record = self._store.register_mqtt_message(
                message_id,
                topic,
                wire,
                str(envelope["schema"]),
                str(envelope["expires_at"]),
            )
            if record["disposition"] == "inserted":
                is_dosing = envelope["schema"] == "hydrobox.dosing-request.v1"
                aggregate_uuid = str(
                    envelope["payload"]["request_uuid" if is_dosing else "command_uuid"]
                )
                self._store.enqueue_outbox(
                    "dosing_received" if is_dosing else "command_received",
                    {
                        "request_uuid" if is_dosing else "command_uuid": aggregate_uuid,
                        "transport": transport,
                        "received_at": str(record["received_at"]),
                    },
                    f"{'dosing' if is_dosing else 'command'}:{aggregate_uuid}:received",
                )
            if (
                record["disposition"] != "conflict"
                and record["status"] == "received"
                and envelope["schema"] == COMMAND_SCHEMA
            ):
                # Same owner transaction as first receipt/outbox. Re-check a
                # deferred receipt after restart; a denial can never be revived
                # by a later head, cursor retry or a different transport.
                status = "received"
                try:
                    authorize_fenced_command(
                        topic, envelope,
                        current=self._store.authority_head(
                            self._site_key, self._device_key,
                            envelope["payload"]["actuator_key"],
                        ),
                        now=clock,
                    )
                except SyncContractError as error:
                    if error.code not in {"mqtt.message_expired", "sync.authority_conflict"}:
                        raise StoreError("fenced admission authority evidence is invalid") from error
                    status = "expired" if error.code == "mqtt.message_expired" else "rejected"
                    self._store.transition_mqtt_message(message_id, status)
                    self._store.append_journal(
                        f"mqtt.message.{status}",
                        {
                            "message_id": message_id, "code": error.code,
                            "authority_change_uuid": envelope["authority_change_uuid"],
                            "rejected_at": clock.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z"),
                        },
                        aggregate_id=message_id,
                    )
                if (status == "received" and record["disposition"] == "inserted"
                        and self._command_ingress is None):
                    self._store.append_journal(
                        "mqtt.command.deferred",
                        {"message_id": message_id, "reason": "fenced_physical_admission_pending"},
                        aggregate_id=message_id,
                    )
                record = {**record, "status": status}
            if (record["disposition"] != "conflict" and envelope["schema"] == COMMAND_SCHEMA
                    and record["status"] in {"rejected", "expired"}):
                enqueue_original_rejection(
                    self._store, record, site_key=self._site_key, device_key=self._device_key,
                )
        if record["disposition"] == "conflict":
            raise MqttContractError(
                "mqtt.payload_conflict", "MQTT message_id already has different bytes or metadata"
            )
        if record["status"] != "received":
            return MqttIngressResult(
                message_id, str(record["disposition"]), str(record["status"]), False
            )

        if envelope["schema"] == "hydrobox.dosing-request.v1":
            with self._store.transaction():
                self._store.transition_mqtt_message(message_id, "pending_calibration")
                self._store.append_journal(
                    "mqtt.dosing.pending_calibration",
                    {"message_id": message_id, "schema": envelope["schema"]},
                    aggregate_id=message_id,
                )
            return MqttIngressResult(
                message_id,
                str(record["disposition"]),
                "pending_calibration",
                False,
            )

        if self._command_ingress is None:
            return MqttIngressResult(
                message_id, str(record["disposition"]), "received", False
            )
        try:
            dispatch = (
                await self._command_ingress.submit_fenced(message_id)
                if envelope["schema"] == COMMAND_SCHEMA else
                await self._command_ingress.submit(envelope["payload"])
            )
        except (TransientAdapterError, CommandHandoffBlocked) as error:
            if envelope["schema"] == COMMAND_SCHEMA:
                latest = self._store.mqtt_message_record(message_id)
                if latest is None:
                    raise StoreError("fenced physical admission lost its durable inbox") from error
                if latest["status"] != "received":
                    return MqttIngressResult(message_id, str(record["disposition"]),
                                             str(latest["status"]), latest["status"] == "handed_off")
            reason = (
                "physical_session_unavailable"
                if isinstance(error, TransientAdapterError)
                else "durable_command_conflict"
            )
            if record["disposition"] == "inserted":
                self._store.append_journal(
                    "mqtt.command.deferred",
                    {"message_id": message_id, "reason": reason},
                    aggregate_id=message_id,
                )
            return MqttIngressResult(
                message_id, str(record["disposition"]), "received", False
            )

        if envelope["schema"] == COMMAND_SCHEMA:
            # Coordinator owns the atomic handoff/attempt transaction inside
            # the writer. Never create handoff here from a return value alone.
            latest = self._store.mqtt_message_record(message_id)
            if latest is None:
                raise StoreError("fenced physical admission lost its durable inbox")
            return MqttIngressResult(message_id, str(record["disposition"]),
                                     str(latest["status"]), latest["status"] == "handed_off")

        with self._store.transaction():
            self._store.transition_mqtt_message(message_id, "handed_off")
            self._store.append_journal(
                "mqtt.command.handed_off",
                {
                    "message_id": message_id,
                    "command_status": dispatch.status,
                    "serial_write_attempted": dispatch.sent,
                },
                aggregate_id=message_id,
            )
        return MqttIngressResult(
            message_id, str(record["disposition"]), "handed_off", True
        )

    async def recover_pending(
        self, *, limit: int = 100, now: datetime | None = None
    ) -> list[MqttIngressResult]:
        clock = now or datetime.now(timezone.utc)
        results: list[MqttIngressResult] = []
        for record in list(self._store.pending_mqtt_messages(limit)):
            try:
                results.append(
                    await self.handle(record["topic"], record["payload"], now=clock)
                )
            except (MqttContractError, SyncContractError) as error:
                if record["schema"] == COMMAND_SCHEMA:
                    raise StoreError("stored fenced command evidence is invalid") from error
                status = "expired" if error.code == "mqtt.message_expired" else "rejected"
                with self._store.transaction():
                    self._store.transition_mqtt_message(record["message_id"], status)
                    self._store.append_journal(
                        f"mqtt.message.{status}",
                        {"message_id": record["message_id"], "code": error.code},
                        aggregate_id=record["message_id"],
                    )
                results.append(
                    MqttIngressResult(
                        str(record["message_id"]), "recovered", status, False
                    )
                )
            except StoreError:
                raise
        return results
