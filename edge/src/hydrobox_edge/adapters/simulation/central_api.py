"""In-memory central API fake with idempotency and fault injection."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Iterable, Mapping, Sequence
import json
from typing import Any

from ...domain.errors import ConflictAdapterError, TransientAdapterError
from ...domain import local_command_registration as local_registration
from ...domain import automation_registration as calendar_registration
from ...domain import control_authority as authority
from ...ports.central_api import SmartRulePage, AutomationPage


class FakeCentralApi:
    def __init__(self, *, connect_failures: Iterable[Exception] = ()):
        self._connect_failures = deque(connect_failures)
        self._disconnected = asyncio.Event()
        self._commands: list[tuple[Mapping[str, Any], str]] = []
        self._accepted: dict[str, str] = {}
        self.connected = False
        self.connect_attempts = 0
        self.close_calls = 0
        self.fail_next_sync: Exception | None = None
        self.next_sync_accepted_keys: Sequence[str] | None = None
        self.sync_calls: list[list[Mapping[str, Any]]] = []
        self.ingest_calls: list[Mapping[str, Any]] = []
        self.fail_next_ingest: Exception | None = None
        self.next_ingest_receipts: Sequence[Mapping[str, Any]] | None = None
        self._smart_rules: list[Mapping[str, Any]] = []
        self._smart_rule_revision = "0" * 64
        self._automations = []
        self._automation_revision = "0" * 64
        self.registration_calls: list[Mapping[str, Any]] = []
        self.fail_next_registration: Exception | None = None
        self.next_registration_receipt: Mapping[str, Any] | None = None
        self._local_registered: dict[tuple[str, str], Mapping[str, Any]] = {}
        self.authority_calls: list[Mapping[str, Any]] = []
        self._authority_receipts: dict[str, Mapping[str, Any]] = {}
        self._authority_heads: dict[tuple[str, str, str], Mapping[str, Any]] = {}

    async def connect(self) -> None:
        self.connect_attempts += 1
        if self._connect_failures:
            raise self._connect_failures.popleft()
        self.connected = True
        self._disconnected.clear()

    async def wait_until_disconnected(self) -> None:
        await self._disconnected.wait()

    async def sync_batch(self, items: Sequence[Mapping[str, Any]]) -> Sequence[str]:
        if not self.connected:
            raise TransientAdapterError("central API is disconnected")
        if self.fail_next_sync is not None:
            failure = self.fail_next_sync
            self.fail_next_sync = None
            raise failure
        copied_items = json.loads(json.dumps(list(items), allow_nan=False))
        self.sync_calls.append(copied_items)
        configured = self.next_sync_accepted_keys
        self.next_sync_accepted_keys = None
        accepted: list[str] = []
        for item in items:
            key = str(item.get("idempotency_key", ""))
            if not key:
                raise ValueError("idempotency_key is required")
            if configured is not None and key not in configured:
                continue
            canonical = json.dumps(item, separators=(",", ":"), sort_keys=True, ensure_ascii=True, allow_nan=False)
            existing = self._accepted.get(key)
            if existing is not None and existing != canonical:
                raise ConflictAdapterError("central API idempotency conflict")
            self._accepted[key] = canonical
            accepted.append(key)
        return list(configured) if configured is not None else accepted

    async def fetch_commands(self, cursor: str | None) -> tuple[Sequence[Mapping[str, Any]], str | None]:
        if not self.connected:
            raise TransientAdapterError("central API is disconnected")
        commands: list[Mapping[str, Any]] = []
        next_cursor = cursor
        start = 0
        if cursor is not None:
            matches = [index for index, (_, saved_cursor) in enumerate(self._commands) if saved_cursor == cursor]
            if not matches:
                raise ValueError("unknown command cursor")
            start = matches[0] + 1
        for command, next_cursor in self._commands[start:]:
            commands.append(json.loads(json.dumps(command)))
        return commands, next_cursor

    async def ingest_events(
        self, batch: Mapping[str, Any]
    ) -> Sequence[Mapping[str, Any]]:
        if not self.connected:
            raise TransientAdapterError("central API is disconnected")
        if self.fail_next_ingest is not None:
            failure = self.fail_next_ingest
            self.fail_next_ingest = None
            raise failure
        copied = json.loads(json.dumps(batch, allow_nan=False))
        self.ingest_calls.append(copied)
        configured = self.next_ingest_receipts
        self.next_ingest_receipts = None
        if configured is not None:
            return json.loads(json.dumps(list(configured), allow_nan=False))
        return [
            {
                "event_uuid": event["event_uuid"],
                "status": "accepted",
                "received_at": event["occurred_at"],
                "error": None,
            }
            for event in copied["events"]
        ]

    async def register_local_command(self, registration: Mapping[str, Any], *, site_key: str) -> Mapping[str, Any]:
        if not self.connected:
            raise TransientAdapterError("central API is disconnected")
        contract = (calendar_registration if registration.get("schema") == calendar_registration.SCHEMA
                    else local_registration)
        contract.validate_registration(registration)
        self.registration_calls.append(json.loads(json.dumps(registration)))
        if self.fail_next_registration is not None:
            error = self.fail_next_registration
            self.fail_next_registration = None
            raise error
        if self.next_registration_receipt is not None:
            receipt = self.next_registration_receipt
            self.next_registration_receipt = None
            return receipt
        key = (site_key, registration["command_uuid"])
        digest = contract.intent_hash(registration)
        existing = self._local_registered.get(key)
        if existing is not None:
            if existing["intent_hash"] != digest:
                raise ConflictAdapterError("registration conflict")
            return {**existing, "status": "duplicate"}
        receipt = {"command_uuid": registration["command_uuid"], "intent_hash": digest,
                   "status": "registered", "registered_at": registration["admitted_at"][:23] + "Z"}
        self._local_registered[key] = receipt
        return dict(receipt)

    async def register_control_authority(self, change: Mapping[str, Any]) -> Mapping[str, Any]:
        if not self.connected:
            raise TransientAdapterError("central API is disconnected")
        digest = authority.change_hash(change)
        self.authority_calls.append(json.loads(json.dumps(change)))
        existing = self._authority_receipts.get(change["change_uuid"])
        if existing is not None:
            if existing["change_hash"] != digest:
                raise ConflictAdapterError("control authority conflict")
            return {**existing, "status": "duplicate"}
        scope = tuple(change[key] for key in ("site_key", "device_key", "actuator_key"))
        authority.validate_transition(change, current=self._authority_heads.get(scope))
        if change["command_uuid"] is not None and (change["site_key"], change["command_uuid"]) not in self._local_registered:
            raise ConflictAdapterError("local fact absent")
        receipt = {"change_uuid": change["change_uuid"], "change_hash": digest,
                   "status": "registered", "registered_at": change["occurred_at"]}
        self._authority_heads[scope] = json.loads(json.dumps(change))
        self._authority_receipts[change["change_uuid"]] = receipt
        return dict(receipt)

    async def fetch_smart_rules(
        self, cursor: str | None, revision: str | None
    ) -> SmartRulePage:
        if not self.connected:
            raise TransientAdapterError("central API is disconnected")
        if cursor is None and revision == self._smart_rule_revision:
            return SmartRulePage((), None, self._smart_rule_revision, not_modified=True)
        start = 0 if cursor is None else int(cursor)
        page = self._smart_rules[start : start + 100]
        next_index = start + len(page)
        next_cursor = str(next_index) if next_index < len(self._smart_rules) else None
        return SmartRulePage(
            json.loads(json.dumps(page, allow_nan=False)),
            next_cursor,
            self._smart_rule_revision,
        )

    def set_smart_rules(
        self, definitions: Sequence[Mapping[str, Any]], *, revision: str
    ) -> None:
        if len(revision) != 64:
            raise ValueError("Smart Rule revision must be SHA-256")
        self._smart_rules = json.loads(json.dumps(list(definitions), allow_nan=False))
        self._smart_rule_revision = revision

    async def fetch_automations(
        self, cursor: str | None, revision: str | None
    ) -> AutomationPage:
        if not self.connected:
            raise TransientAdapterError("central API is disconnected")
        if cursor is None and revision == self._automation_revision:
            return AutomationPage((), None, self._automation_revision, not_modified=True)
        start = 0 if cursor is None else int(cursor)
        page = self._automations[start : start + 100]
        next_index = start + len(page)
        next_cursor = str(next_index) if next_index < len(self._automations) else None
        return AutomationPage(
            json.loads(json.dumps(page, allow_nan=False)),
            next_cursor,
            self._automation_revision,
        )

    def set_automations(
        self, definitions: Sequence[Mapping[str, Any]], *, revision: str
    ) -> None:
        if len(revision) != 64:
            raise ValueError("Automation revision must be SHA-256")
        self._automations = json.loads(json.dumps(list(definitions), allow_nan=False))
        self._automation_revision = revision

    def inject_command(self, command: Mapping[str, Any], cursor: str) -> None:
        if not cursor or any(saved_cursor == cursor for _, saved_cursor in self._commands):
            raise ValueError("command cursor must be nonempty and unique")
        self._commands.append((json.loads(json.dumps(command, allow_nan=False)), cursor))

    async def disconnect(self) -> None:
        if self.connected:
            self.connected = False
            self._disconnected.set()

    async def close(self) -> None:
        self.close_calls += 1
        await self.disconnect()
