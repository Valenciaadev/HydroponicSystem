"""Upload versioned batches in the existing Sync flow and persist terminal receipts."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import random

from ..domain.errors import (
    AuthenticationError, ConflictAdapterError, PermanentAdapterError,
    ProtocolViolation, RateLimitedError, RemoteProtocolViolation, TransientAdapterError,
)
from ..domain.command_registration import LOCAL_ORIGINS, intent_hash, validate_receipt
from ..domain import control_authority as authority
from ..ports.central_api import CentralApi
from ..ports.clock import Clock
from ..ports.event_store import EventStore
from .command_rejections import enqueue_original_rejection
from .automation_omissions import enqueue_original_omission, enqueue_original_timed_omission, enqueue_original_policy_omission
from .automation_conflicts import enqueue_original_conflict
from .sync_v1_mapper import SyncV1EventMapper


@dataclass(frozen=True)
class SyncBatchResult:
    attempted: int
    accepted: int
    duplicate: int
    rejected: int
    covered_items: int


class SyncCoordinator:
    def __init__(
        self,
        *,
        store: EventStore,
        central_api: CentralApi,
        mapper: SyncV1EventMapper,
        clock: Clock,
        random_unit: Callable[[], float] = random.random,
        jitter_ratio: float = 0.2,
    ):
        if not 0.0 <= jitter_ratio <= 1.0:
            raise ValueError("sync retry jitter ratio must be between 0 and 1")
        self._store = store
        self._central_api = central_api
        self._mapper = mapper
        self._clock = clock
        self._random_unit = random_unit
        self._jitter_ratio = jitter_ratio
        self._flush_lock = asyncio.Lock()
        self._last_retry_attempts = 0

    @property
    def last_retry_attempts(self) -> int:
        return self._last_retry_attempts

    async def flush_once(self, *, limit: int = 100) -> SyncBatchResult:
        async with self._flush_lock:
            return await self._flush_once(limit)

    async def _flush_once(self, limit: int) -> SyncBatchResult:
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("sync batch limit must be between 1 and 100")
        now = self._clock.now_utc()
        for execution_uuid in list(self._store.unpublished_automation_policy_skips(limit)):
            with self._store.transaction():
                enqueue_original_policy_omission(self._store, execution_uuid,
                    site_key=self._mapper.site_key, device_key=self._mapper.device_key)
        for execution_uuid in list(self._store.unpublished_automation_omissions(limit)):
            with self._store.transaction():
                enqueue_original_omission(
                    self._store, execution_uuid, site_key=self._mapper.site_key, device_key=self._mapper.device_key,
                )
        for execution_uuid in list(self._store.unpublished_timed_automation_omissions(limit)):
            with self._store.transaction():
                enqueue_original_timed_omission(self._store, execution_uuid,
                    site_key=self._mapper.site_key, device_key=self._mapper.device_key)
        for execution_uuid in list(self._store.unpublished_automation_duration_conflicts(limit)):
            with self._store.transaction():
                enqueue_original_conflict(self._store, execution_uuid,
                    site_key=self._mapper.site_key, device_key=self._mapper.device_key)
        # Recover pre-upgrade terminal decisions in the same bounded automatic
        # flush. Never reauthorize them against today's head or replace their time.
        for record in list(self._store.unpublished_mqtt_rejections(limit)):
            with self._store.transaction():
                enqueue_original_rejection(
                    self._store, record, site_key=self._mapper.site_key, device_key=self._mapper.device_key,
                )
        await self._register_local_command(now)
        await self._publish_authority(now)
        mapped = self._mapper.pending_batch(limit=limit, due_at=_timestamp(now))
        if mapped is None:
            return SyncBatchResult(0, 0, 0, 0, 0)
        with self._store.transaction():
            self._store.record_outbox_attempts(mapped.item_ids)
        try:
            receipts = list(await self._central_api.ingest_events(mapped.batch))
        except TransientAdapterError as error:
            self._defer(mapped.item_ids, now=now, error=error)
            raise
        events = list(mapped.batch["events"])
        _validate_receipts(receipts, events)
        counts = {"accepted": 0, "duplicate": 0, "rejected": 0}
        with self._store.transaction():
            for receipt in receipts:
                event_uuid = str(receipt["event_uuid"])
                for item_id in mapped.item_ids_by_event[event_uuid]:
                    self._store.record_outbox_receipt(item_id, receipt)
                counts[str(receipt["status"])] += 1
        self._last_retry_attempts = 0
        return SyncBatchResult(
            len(events),
            counts["accepted"],
            counts["duplicate"],
            counts["rejected"],
            len(mapped.item_ids),
        )

    async def _register_local_command(self, now: datetime) -> None:
        # One bounded registration per tick; not another worker/queue/coordinator.
        items = list(self._store.pending_local_command_registrations(due_at=_timestamp(now)))
        if not items:
            return
        item = items[0]
        command_uuid = item["payload"]["command_uuid"]
        command = self._store.command_record(command_uuid)
        with self._store.transaction():
            self._store.record_outbox_attempts([item["id"]])
        try:
            if command is None or command["origin"] not in LOCAL_ORIGINS:
                raise ProtocolViolation("local original intent absent")
            original = command["payload"]
            registration = original["local_registration"]
            digest = intent_hash(registration)
            if (original.get("local_site_key") != self._mapper.site_key
                    or registration.get("device_key") != self._mapper.device_key
                    or registration["command_uuid"] != command_uuid
                    or registration["actuator_key"] != command["actuator_key"]
                    or registration["actor"]["kind"] != command["origin"]
                    or original.get("local_intent_hash") != digest):
                raise ProtocolViolation("local original identity or hash mismatch")
            if command["origin"] == "automation":
                change = self._store.authority_change(registration["authority_change_uuid"])
                publication = self._store.authority_publication(registration["authority_change_uuid"])
                if (change is None or publication is None or publication["receipt"] is None
                        or publication["payload"] != change or change["mode"] != "automatic"
                        or change["site_key"] != original["local_site_key"]
                        or change["device_key"] != registration["device_key"]
                        or change["actuator_key"] != registration["actuator_key"]):
                    raise ProtocolViolation("calendar original authority receipt absent or mismatched")
                authority.validate_receipt(publication["receipt"], change=change)
            receipt = await self._central_api.register_local_command(
                registration, site_key=original["local_site_key"]
            )
            validate_receipt(receipt, registration=registration)
        except AuthenticationError:
            raise  # Current device authority failed; never fall back to a human login.
        except TransientAdapterError as error:
            self._defer([item["id"]], now=now, error=error)
            return  # Unrelated events can still drain this tick.
        except (ConflictAdapterError, PermanentAdapterError, ProtocolViolation, KeyError):
            with self._store.transaction():
                self._store.block_local_command_registration(item["id"], error_code="registration.intervention_required")
                self._store.append_journal("local_command.registration_blocked",
                                           {"code": "registration.intervention_required"}, aggregate_id=command_uuid)
            return
        with self._store.transaction():
            self._store.record_local_command_receipt(item["id"], receipt)
            self._store.append_journal("local_command.registered", {"intent_hash": receipt["intent_hash"]},
                                       aggregate_id=command_uuid)

    async def _publish_authority(self, now: datetime) -> None:
        # Same bounded flush/transport/outbox; no physical dispatch or new worker.
        items = list(self._store.pending_authority_publications(due_at=_timestamp(now)))
        if not items:
            return
        item = items[0]
        change = item["payload"]
        with self._store.transaction():
            self._store.record_outbox_attempts([item["id"]])
        try:
            authority.validate_change(change)
            if (change["site_key"] != self._mapper.site_key or change["device_key"] != self._mapper.device_key
                    or item["idempotency_key"] != authority.publication_key(change["change_uuid"])
                    or self._store.authority_change(change["change_uuid"]) != change):
                raise ProtocolViolation("authority original identity mismatch")
            if change["previous_change_uuid"] is not None:
                previous = self._store.authority_publication(change["previous_change_uuid"])
                if previous is None or previous["receipt"] is None:
                    raise ProtocolViolation("authority predecessor receipt absent")
                authority.validate_receipt(previous["receipt"], change=previous["payload"])
            if change["command_uuid"] is not None:
                original = self._store.command_record(change["command_uuid"])
                registration = self._store.local_command_registration(change["command_uuid"])
                if original is None or original["origin"] != "local_recovery" or registration is None or registration["receipt"] is None:
                    raise ProtocolViolation("authority lacks recovery original")
                intent = original["payload"]["local_registration"]
                if (original["payload"]["local_site_key"] != change["site_key"]
                        or intent["device_key"] != change["device_key"] or intent["actuator_key"] != change["actuator_key"]
                        or intent["actor"]["kind"] != "local_recovery"):
                    raise ProtocolViolation("authority recovery identity mismatch")
                validate_receipt(registration["receipt"], registration=intent)
            receipt = await self._central_api.register_control_authority(change)
            authority.validate_receipt(receipt, change=change)
        except AuthenticationError:
            raise
        except TransientAdapterError as error:
            self._defer([item["id"]], now=now, error=error)
            return
        except (ConflictAdapterError, PermanentAdapterError, ProtocolViolation, KeyError):
            with self._store.transaction():
                self._store.block_authority_publication(item["id"])
                self._store.append_journal("control_authority.publication_blocked",
                                           {"code": "authority.intervention_required"}, aggregate_id=change.get("change_uuid"))
            return
        with self._store.transaction():
            self._store.record_authority_receipt(item["id"], receipt)
            self._store.append_journal("control_authority.registered", {"change_hash": receipt["change_hash"]},
                                       aggregate_id=change["change_uuid"])

    def _defer(
        self, item_ids: Sequence[int], *, now: datetime, error: TransientAdapterError
    ) -> None:
        attempts = []
        for item_id in item_ids:
            record = self._store.outbox_record(item_id)
            if record is None:
                raise ProtocolViolation("attempted sync item disappeared from the outbox")
            attempts.append(int(record["attempts"]))
        self._last_retry_attempts = max(attempts)
        retry_after = (
            error.retry_after_seconds if isinstance(error, RateLimitedError) else None
        )
        delay = _retry_delay_seconds(
            self._last_retry_attempts,
            retry_after=retry_after,
            jitter_ratio=self._jitter_ratio,
            random_unit=self._random_unit,
        )
        next_attempt = _timestamp(now + timedelta(seconds=delay))
        error_code = 'sync.remote_response_invalid' if isinstance(error, RemoteProtocolViolation) else str(error) or type(error).__name__
        with self._store.transaction():
            self._store.defer_outbox(
                item_ids, next_attempt_at=next_attempt, error_code=error_code
            )


def _validate_receipts(
    receipts: Sequence[Mapping[str, object]], events: Sequence[Mapping[str, object]]
) -> None:
    expected = [str(event["event_uuid"]) for event in events]
    actual = [
        str(receipt.get("event_uuid", ""))
        for receipt in receipts
        if isinstance(receipt, Mapping)
    ]
    if len(actual) != len(receipts) or actual != expected:
        raise ProtocolViolation(
            "central sync receipts do not match the submitted events in order"
        )
    for receipt in receipts:
        if frozenset(receipt) != {"event_uuid", "status", "received_at", "error"}:
            raise ProtocolViolation("central sync receipt shape is invalid")
        status = receipt.get("status")
        if status not in {"accepted", "duplicate", "rejected"}:
            raise ProtocolViolation("central sync receipt status is invalid")
        received_at = receipt.get("received_at")
        if not isinstance(received_at, str) or not received_at.endswith("Z"):
            raise ProtocolViolation("central sync receipt timestamp is invalid")
        try:
            datetime.fromisoformat(received_at[:-1] + "+00:00")
        except ValueError as error:
            raise ProtocolViolation("central sync receipt timestamp is invalid") from error
        problem = receipt.get("error")
        if status == "rejected":
            if not isinstance(problem, Mapping) or not isinstance(problem.get("code"), str):
                raise ProtocolViolation("rejected sync receipt requires a coded problem")
        elif problem is not None:
            raise ProtocolViolation("accepted sync receipt cannot contain an error")


def _retry_delay_seconds(
    attempts: int,
    *,
    retry_after: int | None,
    jitter_ratio: float,
    random_unit: Callable[[], float],
) -> float:
    if retry_after is not None:
        return float(min(900, max(1, retry_after)))
    base = min(300.0, float(2 ** min(max(0, attempts - 1), 31)))
    unit = min(1.0, max(0.0, random_unit()))
    return min(300.0, max(0.0, base * (1.0 + jitter_ratio * (2.0 * unit - 1.0))))


def _timestamp(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("sync clock must return a timezone-aware datetime")
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )
