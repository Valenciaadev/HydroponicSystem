"""Bounded, fail-closed HTTPS transport for HydroBox Sync v1."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from http.client import HTTPException
import json
from pathlib import Path
import socket
import ssl
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPSHandler, OpenerDirector, Request, build_opener
from uuid import RFC_4122, UUID

from ...config import EdgeConfig, Environment
from ...domain.errors import (
    AuthenticationError,
    ConflictAdapterError,
    PermanentAdapterError,
    ProtocolViolation,
    RemoteProtocolViolation,
    validate_remote_value,
    RateLimitedError,
    TransientAdapterError,
)
from ...domain.sync_v1 import validate_batch
from ...domain import sync_v2
from ...domain.command_registration import contract_for
from ...domain import control_authority as authority
from ...domain.smart_rules import SmartRuleDefinition
from ...ports.central_api import SmartRulePage, AutomationPage
from ...domain.automations import validate_definition
from ...security import InsecurePermissionsError, require_private_file


_MAX_RESPONSE_BYTES = 1_048_576
_TRANSIENT_HTTP = frozenset({408, 425, 500, 502, 503, 504})


@dataclass(frozen=True)
class _JsonResponse:
    status: int
    body: Mapping[str, Any] | None
    headers: Mapping[str, str]


class HttpsCentralApi:
    """Central API adapter; credentials remain memory-only and never enter logs."""

    def __init__(self, config: EdgeConfig, *, opener: OpenerDirector | None = None):
        if config.central_api_adapter != "https":
            raise ValueError("HTTPS central API adapter requires https configuration")
        if config.api_base_url is None or config.api_ca_file is None or config.api_credential_file is None:
            raise ValueError("HTTPS central API configuration is incomplete")
        self._config = config
        self._base_url = config.api_base_url.rstrip("/")
        self._provided_opener = opener
        self._opener: OpenerDirector | None = None
        self._credential: str | None = None
        self._disconnected = asyncio.Event()
        self._request_lock = asyncio.Lock()

    async def connect(self) -> None:
        if self._opener is not None:
            return
        credential = _read_credential(
            self._config.api_credential_file,
            require_private=self._config.environment is Environment.PRODUCTION,
        )
        opener = self._provided_opener
        if opener is None:
            ca_file = self._config.api_ca_file
            if not ca_file.is_file():
                raise PermanentAdapterError("https.ca_file_unavailable")
            try:
                context = ssl.create_default_context(cafile=str(ca_file))
                context.check_hostname = True
                context.verify_mode = ssl.CERT_REQUIRED
                opener = build_opener(HTTPSHandler(context=context))
            except (OSError, ssl.SSLError) as error:
                raise PermanentAdapterError("https.tls_configuration_invalid") from error
        self._credential = credential
        self._opener = opener
        self._disconnected.clear()

    async def wait_until_disconnected(self) -> None:
        await self._disconnected.wait()

    async def close(self) -> None:
        self._credential = None
        self._opener = None
        self._disconnected.set()

    async def sync_batch(self, items: Sequence[Mapping[str, Any]]) -> Sequence[str]:
        raise ProtocolViolation("sync.v1 mapper must submit a canonical batch via ingest_events")

    async def ingest_events(
        self, batch: Mapping[str, Any]
    ) -> Sequence[Mapping[str, Any]]:
        if batch.get("payload_version") == 2:
            sync_v2.validate_batch(batch, expected_device_key=self._config.device_id)
        else:
            validate_batch(batch, expected_device_key=self._config.device_id)
        payload = _json_bytes(batch)
        body = await self._request(
            "POST",
            self._site_path("sync/events"),
            body=payload,
            headers={"Content-Type": "application/json", "Idempotency-Key": str(batch["batch_uuid"])},
        )
        data, _ = _success_envelope(body, paged=False)
        receipts = _receipts(data)
        expected = [str(event["event_uuid"]) for event in batch["events"]]
        if [str(receipt["event_uuid"]) for receipt in receipts] != expected:
            raise RemoteProtocolViolation("sync receipt identities or order do not match the submitted batch")
        return receipts

    async def register_local_command(self, registration: Mapping[str, Any], *, site_key: str) -> Mapping[str, Any]:
        if site_key != self._config.site_id:
            raise ProtocolViolation("local registration site mismatch")
        contract = contract_for(registration)
        contract.validate_registration(registration, expected_device_key=self._config.device_id)
        response = await self._request_response(
            "POST", self._site_path("sync/local-commands"), body=_json_bytes(registration),
            headers={"Content-Type": "application/json", "Idempotency-Key": registration["command_uuid"]},
        )
        data, _ = _success_envelope(response.body, paged=False)
        validate_remote_value(contract.validate_receipt, data, registration=registration)
        if response.status != (201 if data["status"] == "registered" else 200):
            raise RemoteProtocolViolation("local registration HTTP status mismatch")
        return dict(data)

    async def register_control_authority(self, change: Mapping[str, Any]) -> Mapping[str, Any]:
        authority.validate_change(change)
        if change["site_key"] != self._config.site_id or change["device_key"] != self._config.device_id:
            raise ProtocolViolation("control authority identity mismatch")
        response = await self._request_response(
            "POST", self._site_path("sync/control-authority"), body=_json_bytes(change),
            headers={"Content-Type": "application/json", "Idempotency-Key": change["change_uuid"]},
        )
        data, _ = _success_envelope(response.body, paged=False)
        validate_remote_value(authority.validate_receipt, data, change=change)
        if response.status != (201 if data["status"] == "registered" else 200):
            raise RemoteProtocolViolation("control authority HTTP status mismatch")
        return dict(data)

    async def fetch_commands(
        self, cursor: str | None
    ) -> tuple[Sequence[Mapping[str, Any]], str | None]:
        query: dict[str, str | int] = {"limit": 100}
        if cursor is not None:
            if not isinstance(cursor, str) or not cursor:
                raise ValueError("catch-up cursor must be nonempty when present")
            query["cursor"] = cursor
        body = await self._request(
            "GET", self._site_path("sync/commands") + "?" + urlencode(query)
        )
        data, meta = _success_envelope(body, paged=True)
        if not isinstance(data, list) or any(not isinstance(item, Mapping) for item in data):
            raise RemoteProtocolViolation("catch-up response data must be an array of objects")
        next_cursor = meta["next_cursor"]
        return [dict(item) for item in data], next_cursor

    async def fetch_smart_rules(
        self, cursor: str | None, revision: str | None
    ) -> SmartRulePage:
        query: dict[str, str | int] = {"limit": 100}
        if cursor is not None:
            if not isinstance(cursor, str) or not cursor:
                raise ValueError("Smart Rule cursor must be nonempty when present")
            query["cursor"] = cursor
        headers: dict[str, str] = {}
        if cursor is None and revision is not None:
            if not _is_sha256(revision):
                raise ValueError("Smart Rule revision must be lowercase SHA-256")
            headers["If-None-Match"] = f'"{revision}"'
        try:
            response = await self._request_response(
                "GET",
                self._site_path("sync/smart-rules") + "?" + urlencode(query),
                headers=headers,
                allow_not_modified=True,
            )
        except ConflictAdapterError as error:
            raise TransientAdapterError("https.smart_rule_snapshot_changed") from error
        if response.status == 304:
            if revision is None:
                raise RemoteProtocolViolation("Smart Rule 304 requires a known revision")
            return SmartRulePage((), None, revision, not_modified=True)
        if response.body is None:
            raise RemoteProtocolViolation("Smart Rule response body is absent")
        data, meta = _snapshot_envelope(response.body)
        etag = _header(response.headers, "etag")
        if etag != f'"{meta["revision"]}"':
            raise RemoteProtocolViolation("Smart Rule ETag does not match snapshot revision")
        rules: list[Mapping[str, Any]] = []
        for item in data:
            rule = validate_remote_value(SmartRuleDefinition.from_mapping, item)
            if not rule.is_enabled:
                raise RemoteProtocolViolation("Smart Rule feed cannot contain disabled definitions")
            rules.append(rule.to_payload())
        return SmartRulePage(rules, meta["next_cursor"], meta["revision"])

    async def fetch_automations(
        self, cursor: str | None, revision: str | None
    ) -> AutomationPage:
        query: dict[str, str | int] = {"limit": 100}
        if cursor is not None:
            if type(cursor) is not str or not 1 <= len(cursor) <= 512:
                raise ValueError("Automation cursor must be nonempty when present")
            query["cursor"] = cursor
        headers: dict[str, str] = {}
        if cursor is None and revision is not None:
            if not _is_sha256(revision):
                raise ValueError("Automation revision must be lowercase SHA-256")
            headers["If-None-Match"] = f'"{revision}"'
        try:
            response = await self._request_response(
                "GET",
                self._site_path("sync/automations") + "?" + urlencode(query),
                headers=headers,
                allow_not_modified=True,
            )
        except ConflictAdapterError as error:
            raise TransientAdapterError("https.automation_snapshot_changed") from error
        if response.status == 304:
            if (cursor is not None or revision is None
                    or _header(response.headers, 'etag') != f'"{revision}"'):
                raise RemoteProtocolViolation("Automation 304 requires a known revision")
            return AutomationPage((), None, revision, not_modified=True)
        if response.body is None:
            raise RemoteProtocolViolation("Automation response body is absent")
        data, meta = _snapshot_envelope(response.body, "Automation")
        etag = _header(response.headers, "etag")
        if etag != f'"{meta["revision"]}"':
            raise RemoteProtocolViolation("Automation ETag does not match snapshot revision")
        if len(data) > 100:
            raise RemoteProtocolViolation("Automation page exceeds accepted limit")
        rules = [validate_remote_value(validate_definition, item) for item in data]
        identifiers = [rule['rule_uuid'] for rule in rules]
        if identifiers != sorted(set(identifiers)):
            raise RemoteProtocolViolation("Automation page order or identity is invalid")
        return AutomationPage(rules, meta["next_cursor"], meta["revision"])

    def _site_path(self, suffix: str) -> str:
        return f"/api/v1/sites/{quote(self._config.site_id, safe='')}/{suffix}"

    async def _request(
        self,
        method: str,
        path: str,
        *,
        body: bytes | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> Mapping[str, Any]:
        response = await self._request_response(
            method, path, body=body, headers=headers
        )
        if response.body is None:
            raise RemoteProtocolViolation("central API response body is absent")
        return response.body

    async def _request_response(
        self,
        method: str,
        path: str,
        *,
        body: bytes | None = None,
        headers: Mapping[str, str] | None = None,
        allow_not_modified: bool = False,
    ) -> _JsonResponse:
        async with self._request_lock:
            if self._opener is None or self._credential is None:
                raise TransientAdapterError("https.not_connected")
            request_headers = {
                "Accept": "application/json",
                "Authorization": f"Bearer {self._credential}",
                "User-Agent": "hydrobox-edge/1",
                **(headers or {}),
            }
            request = Request(
                self._base_url + path,
                data=body,
                headers=request_headers,
                method=method,
            )
            return await asyncio.to_thread(
                self._request_blocking, request, allow_not_modified
            )

    def _request_blocking(
        self, request: Request, allow_not_modified: bool = False
    ) -> _JsonResponse:
        opener = self._opener
        if opener is None:
            raise TransientAdapterError("https.not_connected")
        try:
            with opener.open(request, timeout=self._config.api_request_timeout_seconds) as response:
                status = int(response.getcode())
                response_headers = dict(response.headers.items())
                if status == 304 and allow_not_modified:
                    return _JsonResponse(status, None, response_headers)
                if not 200 <= status < 300:
                    raise PermanentAdapterError("https.unexpected_status")
                content_type = str(response.headers.get("Content-Type", "")).lower()
                if "application/json" not in content_type:
                    raise RemoteProtocolViolation("central API response is not JSON")
                raw = response.read(_MAX_RESPONSE_BYTES + 1)
        except HTTPError as error:
            if error.code == 304 and allow_not_modified:
                return _JsonResponse(
                    304, None, {} if error.headers is None else dict(error.headers.items())
                )
            retry_after = None if error.headers is None else error.headers.get("Retry-After")
            self._raise_http(error.code, retry_after)
        except (TimeoutError, socket.timeout, HTTPException, URLError, OSError) as error:
            raise TransientAdapterError("https.transport_failure") from error
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise RemoteProtocolViolation("central API response exceeds the accepted limit")
        try:
            value = json.loads(raw.decode("utf-8"), parse_constant=_reject_json_constant)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
            raise RemoteProtocolViolation("central API response contains invalid JSON") from error
        if not isinstance(value, Mapping):
            raise RemoteProtocolViolation("central API response must be an object")
        return _JsonResponse(status, dict(value), response_headers)

    @staticmethod
    def _raise_http(status: int, retry_after: str | None) -> None:
        if status in {401, 403}:
            raise AuthenticationError("https.authentication_rejected")
        if status == 409:
            raise ConflictAdapterError("https.idempotency_conflict")
        if status == 429:
            raise RateLimitedError(
                "https.rate_limited", retry_after_seconds=_retry_after(retry_after)
            )
        if status in _TRANSIENT_HTTP:
            raise TransientAdapterError(f"https.http_{status}")
        raise PermanentAdapterError(f"https.http_{status}")


def _read_credential(path: Path, *, require_private: bool = False) -> str:
    if not path.is_file():
        raise PermanentAdapterError("https.credential_file_unavailable")
    if require_private:
        try:
            require_private_file(path)
        except InsecurePermissionsError as error:
            raise PermanentAdapterError(
                "https.credential_file_permissions"
            ) from error
    try:
        credential = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as error:
        raise PermanentAdapterError("https.credential_file_unreadable") from error
    if not credential or len(credential) > 4096 or any(character.isspace() for character in credential):
        raise PermanentAdapterError("https.credential_invalid")
    return credential


def _json_bytes(value: Mapping[str, Any]) -> bytes:
    try:
        return json.dumps(
            value, separators=(",", ":"), sort_keys=True, ensure_ascii=True, allow_nan=False
        ).encode("ascii")
    except (TypeError, ValueError) as error:
        raise ProtocolViolation("sync batch is not canonical JSON") from error


def _success_envelope(
    body: Mapping[str, Any], *, paged: bool
) -> tuple[Any, Mapping[str, Any]]:
    if frozenset(body) != {"data", "meta"} or not isinstance(body["meta"], Mapping):
        raise RemoteProtocolViolation("central API success envelope is invalid")
    meta = body["meta"]
    required = {"api_version", "request_id"}
    if paged:
        required |= {"has_more", "next_cursor"}
    if frozenset(meta) != required or meta.get("api_version") != "1" or not _is_uuid(meta.get("request_id")):
        raise RemoteProtocolViolation("central API response metadata is invalid")
    if paged:
        has_more = meta.get("has_more")
        next_cursor = meta.get("next_cursor")
        if type(has_more) is not bool or (next_cursor is not None and (not isinstance(next_cursor, str) or not next_cursor)):
            raise RemoteProtocolViolation("catch-up pagination metadata is invalid")
        if has_more and next_cursor is None:
            raise RemoteProtocolViolation("catch-up continuation requires a cursor")
    return body["data"], meta


def _snapshot_envelope(
    body: Mapping[str, Any], label: str = "Smart Rule",
) -> tuple[list[Mapping[str, Any]], Mapping[str, Any]]:
    if frozenset(body) != {"data", "meta"} or not isinstance(body["meta"], Mapping):
        raise RemoteProtocolViolation(f"{label} success envelope is invalid")
    data = body["data"]
    meta = body["meta"]
    if not isinstance(data, list) or any(not isinstance(item, Mapping) for item in data):
        raise RemoteProtocolViolation(f"{label} response data must be an array of objects")
    if frozenset(meta) != {
        "api_version",
        "request_id",
        "has_more",
        "next_cursor",
        "revision",
    }:
        raise RemoteProtocolViolation(f"{label} response metadata is invalid")
    if meta.get("api_version") != "1" or not _is_uuid(meta.get("request_id")):
        raise RemoteProtocolViolation(f"{label} response metadata is invalid")
    has_more = meta.get("has_more")
    next_cursor = meta.get("next_cursor")
    if type(has_more) is not bool or (
        next_cursor is not None
        and (not isinstance(next_cursor, str) or not next_cursor)
    ):
        raise RemoteProtocolViolation(f"{label} pagination metadata is invalid")
    if has_more != (next_cursor is not None):
        raise RemoteProtocolViolation(f"{label} continuation metadata is inconsistent")
    if not _is_sha256(meta.get("revision")):
        raise RemoteProtocolViolation(f"{label} snapshot revision is invalid")
    return [dict(item) for item in data], meta


def _receipts(value: Any) -> list[Mapping[str, Any]]:
    if not isinstance(value, list) or not value:
        raise RemoteProtocolViolation("sync response must contain receipts")
    receipts: list[Mapping[str, Any]] = []
    for receipt in value:
        if not isinstance(receipt, Mapping) or frozenset(receipt) != {"event_uuid", "status", "received_at", "error"}:
            raise RemoteProtocolViolation("sync receipt shape is invalid")
        if not _is_uuid(receipt.get("event_uuid")) or receipt.get("status") not in {"accepted", "duplicate", "rejected"}:
            raise RemoteProtocolViolation("sync receipt identity or status is invalid")
        if not _is_utc_timestamp(receipt.get("received_at")):
            raise RemoteProtocolViolation("sync receipt timestamp is invalid")
        error = receipt.get("error")
        if receipt["status"] == "rejected":
            if not isinstance(error, Mapping) or not isinstance(error.get("code"), str):
                raise RemoteProtocolViolation("rejected sync receipt requires a coded problem")
        elif error is not None:
            raise RemoteProtocolViolation("accepted sync receipt cannot contain an error")
        receipts.append(dict(receipt))
    return receipts


def _is_uuid(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = UUID(value)
    except ValueError:
        return False
    return str(parsed) == value and parsed.variant == RFC_4122 and parsed.version in {1, 2, 3, 4, 5}


def _is_sha256(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _header(headers: Mapping[str, str], name: str) -> str | None:
    expected = name.casefold()
    for key, value in headers.items():
        if key.casefold() == expected:
            return value
    return None


def _is_utc_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value.endswith("Z"):
        return False
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        return False
    return parsed.utcoffset() is not None


def _retry_after(value: str | None) -> int | None:
    if value is None or not value.isascii() or not value.isdecimal():
        return None
    return min(int(value), 900)


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant {value}")
