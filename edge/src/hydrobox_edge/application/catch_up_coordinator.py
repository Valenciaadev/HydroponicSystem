"""Persist catch-up intents through the MQTT inbox before advancing its cursor."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from typing import Any

from ..domain.errors import RemoteProtocolViolation
from ..domain.control_authority import COMMAND_SCHEMA, fenced_command_topic
from ..domain.mqtt_v1 import command_topic, dosing_topic
from ..ports.central_api import CentralApi
from ..ports.event_store import EventStore
from .mqtt_ingress import MqttIntentIngress


_CURSOR_KEY = "sync.commands.cursor.v1"


@dataclass(frozen=True)
class CatchUpResult:
    received: int
    inserted: int
    duplicates: int
    cursor_advanced: bool


class CatchUpCoordinator:
    def __init__(
        self,
        *,
        store: EventStore,
        central_api: CentralApi,
        ingress: MqttIntentIngress,
        site_key: str,
        device_key: str,
    ):
        if not site_key or not device_key:
            raise ValueError("catch-up identity is required")
        self._store = store
        self._central_api = central_api
        self._ingress = ingress
        self._site_key = site_key
        self._device_key = device_key
        self._pull_lock = asyncio.Lock()

    async def pull_once(self, *, now: datetime | None = None) -> CatchUpResult:
        clock = now or datetime.now(timezone.utc)
        if clock.tzinfo is None or clock.utcoffset() is None:
            raise ValueError("catch-up clock must be timezone-aware")
        async with self._pull_lock:
            cursor = self._store.metadata(_CURSOR_KEY)
            items, next_cursor = await self._central_api.fetch_commands(cursor)
            page = list(items)
            if len(page) > 100:
                raise RemoteProtocolViolation("catch-up page exceeds the accepted limit")
            if page and (not isinstance(next_cursor, str) or not next_cursor):
                raise RemoteProtocolViolation("nonempty catch-up page requires a next cursor")
            if page and next_cursor == cursor:
                raise RemoteProtocolViolation("nonempty catch-up page must advance its cursor")
            if not page and next_cursor != cursor:
                raise RemoteProtocolViolation("empty catch-up page cannot advance its cursor")

            inserted = 0
            duplicates = 0
            for item in page:
                if not isinstance(item, Mapping):
                    raise RemoteProtocolViolation("catch-up intent must be an object")
                envelope = dict(item)
                if envelope.get("site_key") != self._site_key or envelope.get("device_key") != self._device_key:
                    raise RemoteProtocolViolation("catch-up intent identity does not match this Edge")
                topic = self._topic(envelope)
                result = await self._ingress.handle(
                    topic, _wire(envelope), now=clock, transport="https"
                )
                if result.disposition == "inserted":
                    inserted += 1
                else:
                    duplicates += 1

            advanced = bool(page) and next_cursor != cursor
            if advanced:
                with self._store.transaction():
                    self._store.set_metadata(_CURSOR_KEY, str(next_cursor))
                    self._store.append_journal(
                        "sync.catch_up.cursor_advanced",
                        {"received": len(page), "next_cursor": str(next_cursor)},
                    )
            return CatchUpResult(len(page), inserted, duplicates, advanced)

    @staticmethod
    def _topic(envelope: Mapping[str, Any]) -> str:
        schema = envelope.get("schema")
        site_key = envelope.get("site_key")
        device_key = envelope.get("device_key")
        if not isinstance(site_key, str) or not isinstance(device_key, str):
            raise RemoteProtocolViolation("catch-up intent identity is invalid")
        if schema == "hydrobox.command-request.v1":
            return command_topic(site_key, device_key)
        if schema == COMMAND_SCHEMA:
            return fenced_command_topic(site_key, device_key)
        if schema == "hydrobox.dosing-request.v1":
            return dosing_topic(site_key, device_key)
        raise RemoteProtocolViolation("catch-up intent schema is unsupported")


def _wire(envelope: Mapping[str, Any]) -> bytes:
    try:
        return json.dumps(
            envelope,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as error:
        raise RemoteProtocolViolation("catch-up intent is not JSON encodable") from error
