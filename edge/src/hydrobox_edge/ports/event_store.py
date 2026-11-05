"""Durable store boundary used by application coordinators."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import AbstractContextManager
from typing import Any, Protocol, TYPE_CHECKING

if TYPE_CHECKING:
    from ..domain.automation_planning import AutomationCursor


class EventStore(Protocol):
    def open(self) -> None: ...

    def close(self) -> None: ...

    def integrity_check(self) -> bool: ...

    def transaction(self) -> AbstractContextManager[None]: ...

    def append_journal(
        self, event_type: str, payload: Mapping[str, Any], *, aggregate_id: str | None = None
    ) -> int: ...

    def journal_events(
        self,
        *,
        aggregate_id: str | None = None,
        event_type: str | None = None,
        limit: int | None = None,
    ) -> Iterator[Mapping[str, Any]]: ...

    def operational_metrics(self) -> Mapping[str, Any]: ...

    def register_command(
        self,
        command_uuid: str,
        payload: Mapping[str, Any],
        *,
        origin: str = "external",
        actuator_key: str | None = None,
    ) -> Mapping[str, Any]: ...

    def command_record(self, command_uuid: str) -> Mapping[str, Any] | None: ...

    def command_attempt_count(self, command_uuid: str) -> int: ...

    def command_attempt_state(self, command_uuid: str) -> Mapping[str, Any]: ...

    def pending_commands(self, limit: int) -> Iterator[Mapping[str, Any]]: ...

    def pending_actuator_commands(self, actuator_key: str) -> Iterator[Mapping[str, Any]]: ...

    def register_mqtt_message(
        self,
        message_id: str,
        topic: str,
        payload: bytes,
        schema_name: str,
        expires_at: str,
    ) -> Mapping[str, Any]: ...

    def mqtt_message_record(self, message_id: str) -> Mapping[str, Any] | None: ...

    def pending_mqtt_messages(self, limit: int) -> Iterator[Mapping[str, Any]]: ...

    def unpublished_mqtt_rejections(self, limit: int) -> Iterator[Mapping[str, Any]]: ...

    def transition_mqtt_message(self, message_id: str, status: str) -> None: ...

    def register_telemetry_sample(
        self, payload: Mapping[str, Any], observed_at: str
    ) -> Mapping[str, Any]: ...

    def open_telemetry_batches(self, limit: int) -> Iterator[Mapping[str, Any]]: ...

    def close_telemetry_batch(
        self, boot_id: str, batch_seq: int, status: str, closed_at: str
    ) -> Mapping[str, Any]: ...

    def telemetry_batch_record(
        self, boot_id: str, batch_seq: int
    ) -> Mapping[str, Any] | None: ...

    def replace_automations(
        self,
        definitions: Sequence[Mapping[str, Any]],
        *,
        updated_at: str,
        revision: str,
        expected_revision: str | None,
    ) -> bool: ...

    def automations(self) -> Iterator[Mapping[str, Any]]: ...

    def automation_plan_state(self, rule_uuid: str) -> Mapping[str, Any] | None: ...

    def automation_cursor(self, rule_uuid: str) -> AutomationCursor | None: ...

    def save_automation_cursor(
        self, cursor: AutomationCursor, *, expected: AutomationCursor | None,
    ) -> bool: ...

    def record_automation_occurrence(
        self, rule_uuid: str, rule_version: int, *, scheduled_for: str, recorded_at: str,
    ) -> Mapping[str, Any] | None: ...

    def automation_occurrence(self, execution_uuid: str) -> Mapping[str, Any] | None: ...

    def replace_smart_rules(
        self,
        definitions: Sequence[Mapping[str, Any]],
        *,
        updated_at: str,
        revision: str | None = None,
    ) -> None: ...

    def smart_rules(self, *, enabled_only: bool = True) -> Iterator[Mapping[str, Any]]: ...

    def smart_rule_runtime(
        self, rule_uuid: str, rule_version: int, *, updated_at: str
    ) -> Mapping[str, Any]: ...

    def save_smart_rule_runtime(
        self,
        rule_uuid: str,
        rule_version: int,
        *,
        is_active: bool,
        evidence_key: str,
        last_activated_at: str | None,
        updated_at: str,
    ) -> None: ...

    def latest_telemetry(self, sensor_key: str) -> Mapping[str, Any] | None: ...

    def record_external_hold(
        self, actuator_key: str, command_uuid: str, *, hold_until: str, updated_at: str, replace: bool = False
    ) -> None: ...

    def active_external_hold(
        self, actuator_key: str, *, now: str
    ) -> Mapping[str, Any] | None: ...

    def release_external_hold(self, actuator_key: str, command_uuid: str) -> None: ...

    def record_reported_state(
        self, payload: Mapping[str, Any], *, observed_at: str, frame_seq: int | None = None
    ) -> str: ...

    def reported_state(self, actuator_key: str) -> Mapping[str, Any] | None: ...

    def record_smart_rule_intent(
        self,
        actuator_key: str,
        target_state: int,
        command_uuid: str,
        rule_uuid: str,
        rule_version: int,
        evidence_key: str,
        *,
        requested_at: str,
    ) -> None: ...

    def smart_rule_intent(self, actuator_key: str) -> Mapping[str, Any] | None: ...

    def transition_command(
        self, command_uuid: str, status: str, result: Mapping[str, Any] | None = None
    ) -> None: ...

    def enqueue_outbox(self, topic: str, payload: Mapping[str, Any], idempotency_key: str) -> int: ...

    def authority_change(self, change_uuid: str) -> Mapping[str, Any] | None: ...

    def authority_head(self, site_key: str, device_key: str, actuator_key: str) -> Mapping[str, Any] | None: ...

    def record_authority_change(self, change: Mapping[str, Any]) -> int: ...

    def authority_publication(self, change_uuid: str) -> Mapping[str, Any] | None: ...

    def local_command_authority(self, command_uuid: str) -> Mapping[str, Any] | None: ...

    def pending_authority_publications(self, *, due_at: str) -> Iterator[Mapping[str, Any]]: ...

    def record_authority_receipt(self, item_id: int, receipt: Mapping[str, Any]) -> None: ...

    def block_authority_publication(self, item_id: int) -> None: ...

    def automation_omission(self, execution_uuid: str) -> Mapping[str, Any] | None: ...

    def automation_duration_conflict(self, *, site_key: str, device_key: str,
                                    actuator_key: str, scheduled_for: str) -> Mapping[str, Any] | None: ...

    def record_automation_duration_conflict(self, execution_uuids: Sequence[str], *,
                                          site_key: str, device_key: str, actuator_key: str,
                                          scheduled_for: str, decided_at: str) -> Mapping[str, Any]: ...

    def unpublished_automation_duration_conflicts(self, limit: int) -> Iterator[str]: ...

    def unpublished_automation_omissions(self, limit: int) -> Iterator[str]: ...

    def record_automation_omission(self, execution_uuid: str, *, winner_execution_uuid: str,
                                    reason: str, decided_at: str) -> Mapping[str, Any]: ...

    def pending_local_command_registrations(self, *, due_at: str) -> Iterator[Mapping[str, Any]]: ...

    def pending_outbox(
        self, limit: int, *, due_at: str | None = None, topic: str | None = None
    ) -> Iterator[Mapping[str, Any]]: ...

    def pending_sync_outbox(self, limit: int) -> Iterator[Mapping[str, Any]]: ...

    def local_command_registration(self, command_uuid: str) -> Mapping[str, Any] | None: ...

    def record_local_command_receipt(self, item_id: int, receipt: Mapping[str, Any]) -> None: ...

    def block_local_command_registration(self, item_id: int, *, error_code: str) -> None: ...

    def outbox_record(self, item_id: int) -> Mapping[str, Any] | None: ...

    def record_outbox_attempts(self, item_ids: Sequence[int]) -> None: ...

    def defer_outbox(
        self, item_ids: Sequence[int], *, next_attempt_at: str, error_code: str
    ) -> None: ...

    def record_outbox_receipt(
        self, item_id: int, receipt: Mapping[str, Any]
    ) -> None: ...

    def mark_outbox_sent(self, item_id: int) -> None: ...

    def metadata(self, key: str) -> str | None: ...

    def set_metadata(self, key: str, value: str) -> None: ...
