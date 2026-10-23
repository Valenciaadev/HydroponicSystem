"""Bounded cycle/telemetry GETs on the shared API identity, for worker use.

List calls read one explicit page; summary reads a fixed projection with SQL
all-history aggregates. Neither silently truncates a full history nor follows
a server URL. No Qt, Core IDs, DB fallback, polling owner, cache or mutations.
"""
from dataclasses import dataclass
import math
import re

from services.api_catalogs import SENSOR_KEYS, _active, _integer, _key, _record, _string
from services.api_client import APIError, _expiry, _page_parts, _text, _uuid


@dataclass(frozen=True)
class APIPage:
    items: tuple
    has_more: bool
    next_cursor: str | None


@dataclass(frozen=True)
class APICycle:
    cycle_uuid: str
    crop_key: str
    started_at: str | None
    ended_at: str | None
    planned_duration_days: int | None
    is_active: bool
    source: str
    notes: str | None
    created_at: str
    updated_at: str | None


@dataclass(frozen=True)
class APIReading:
    sensor_key: str
    value: float


@dataclass(frozen=True)
class APIMeasurement:
    event_uuid: str
    device_key: str
    source_record_key: str | None
    captured_at: str
    ingested_at: str
    crop_key: str | None
    cycle_uuid: str | None
    readings: tuple


@dataclass(frozen=True)
class APILatestReading:
    sensor_key: str
    event_uuid: str
    captured_at: str
    value: float


@dataclass(frozen=True)
class APIAverage:
    sensor_key: str
    value: float | None
    sample_count: int


@dataclass(frozen=True)
class APITelemetrySummary:
    latest: tuple
    averages: tuple
    recent: tuple


def _timestamp(value, nullable=False):
    if nullable and value is None:
        return None
    if (not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value)):
        raise APIError("invalid_response")
    _expiry(value)
    return value


def _limited_string(value, maximum, nullable=False):
    value = _string(value, nullable)
    if value is not None and len(value) > maximum:
        raise APIError("invalid_response")
    return value


def _cycle(row):
    _record(row, ("cycle_uuid", "crop_key", "started_at", "ended_at",
                  "planned_duration_days", "is_active", "source", "created_at"),
            ("notes", "updated_at"))
    return APICycle(_uuid(row["cycle_uuid"]), _key(row["crop_key"]),
                    _timestamp(row["started_at"], True), _timestamp(row["ended_at"], True),
                    _integer(row["planned_duration_days"], nullable=True),
                    _active(row["is_active"]), _string(row["source"]),
                    _limited_string(row.get("notes"), 500, True),
                    _timestamp(row["created_at"]), _timestamp(row.get("updated_at"), True))


def _measurement(row, *, allow_empty=False):
    _record(row, ("event_uuid", "device_key", "source_record_key", "captured_at",
                  "ingested_at", "crop_key", "cycle_uuid", "readings"))
    readings = row["readings"]
    # TelemetryRepository.page serializes its empty PHP map as []. Only the
    # empty wire form is compatible; arbitrary arrays remain invalid.
    if allow_empty and readings == []:
        readings = {}
    if not isinstance(readings, dict) or (not readings and not allow_empty):
        raise APIError("invalid_response")
    values = []
    for key, value in readings.items():
        if type(value) not in (int, float) or not math.isfinite(value):
            raise APIError("invalid_response")
        values.append(APIReading(_key(key, SENSOR_KEYS), value))
    return APIMeasurement(_uuid(row["event_uuid"]), _key(row["device_key"]),
                          _limited_string(row["source_record_key"], 100, True),
                          _timestamp(row["captured_at"]), _timestamp(row["ingested_at"]),
                          None if row["crop_key"] is None else _key(row["crop_key"]),
                          None if row["cycle_uuid"] is None else _uuid(row["cycle_uuid"]),
                          tuple(values))


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise APIError("invalid_response")
    return value


def _summary(row):
    _record(row, ("latest", "averages", "recent"))
    for field, maximum in (("latest", 6), ("averages", 6), ("recent", 10)):
        if not isinstance(row[field], list) or len(row[field]) > maximum:
            raise APIError("invalid_response")
    latest, averages = [], []
    for item in row["latest"]:
        _record(item, ("sensor_key", "event_uuid", "captured_at", "value"))
        latest.append(APILatestReading(_key(item["sensor_key"], SENSOR_KEYS),
                                       _uuid(item["event_uuid"]), _timestamp(item["captured_at"]),
                                       _number(item["value"])))
    for item in row["averages"]:
        _record(item, ("sensor_key", "value", "sample_count"))
        count = item["sample_count"]
        if (type(count) is not int or count < 0
                or (item["value"] is None) != (count == 0)):
            raise APIError("invalid_response")
        averages.append(APIAverage(_key(item["sensor_key"], SENSOR_KEYS),
                                   None if count == 0 else _number(item["value"]), count))
    if (len({item.sensor_key for item in latest}) != len(latest)
            or len(averages) != 6 or {item.sensor_key for item in averages} != SENSOR_KEYS):
        raise APIError("invalid_response")
    recent = tuple(_measurement(item, allow_empty=True) for item in row["recent"])
    order = [(_expiry(item.captured_at), item.event_uuid) for item in recent]
    if (len({item.event_uuid for item in recent}) != len(recent)
            or order != sorted(order, reverse=True)):
        raise APIError("invalid_response")
    return APITelemetrySummary(tuple(latest), tuple(averages), recent)


def _query(limit, cursor):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise APIError("invalid_response")
    query = {"limit": limit}
    if cursor is not None:
        query["cursor"] = _text(cursor, 512)
    return query


class APIMonitoring:
    def __init__(self, session):
        self.session = session
        self._client, self._config = session.api, session.api.config

    def _read(self, resource, scope, parser, expected_generation, *, query=None,
              key_field=None):
        client, config = self._client, self._config
        if self.session.api is not client or client.config != config:
            raise APIError("cancelled")
        path = "sites/" + config.site_key + "/" + resource

        def operation(access):
            if self.session.api is not client or client.config != config:
                raise APIError("cancelled")
            # Only explicit list calls request pagination; show uses object data.
            options = {"page": True, "query": query} if query is not None else {}
            result = client._call("GET", path, bearer=access, **options)
            if self.session.api is not client or client.config != config:
                raise APIError("cancelled")
            try:
                if query is None:
                    return parser(result)
                rows, has_more, cursor = _page_parts(result)
                if len(rows) > query["limit"]:
                    raise APIError("invalid_response")
                items = tuple(parser(row) for row in rows)
                if len({getattr(item, key_field) for item in items}) != len(items):
                    raise APIError("invalid_response")
                if has_more and cursor == query.get("cursor"):
                    raise APIError("invalid_response")
                if resource == "cycles" and "active" in query:
                    active = query["active"] == "true"
                    if any(item.is_active != active for item in items):
                        raise APIError("invalid_response")
                    if active and (len(items) > 1 or has_more):
                        raise APIError("invalid_response")
                if resource == "telemetry/measurements":
                    for item in items:
                        captured = _expiry(item.captured_at)
                        if (("captured_from" in query and captured < _expiry(query["captured_from"]))
                                or ("captured_before" in query and captured >= _expiry(query["captured_before"]))):
                            raise APIError("invalid_response")
                return APIPage(items, has_more, cursor)
            except (KeyError, TypeError, ValueError, OverflowError):
                raise APIError("invalid_response") from None

        return self.session.read(operation, scope=scope, expected_generation=expected_generation)

    def cycles(self, *, active=None, limit=25, cursor=None, expected_generation=None):
        query = _query(limit, cursor)
        if active is not None:
            if type(active) is not bool:
                raise APIError("invalid_response")
            query["active"] = "true" if active else "false"
        return self._read("cycles", "cycle:read", _cycle, expected_generation,
                          query=query, key_field="cycle_uuid")

    def active_cycle(self, *, expected_generation=None):
        page = self.cycles(active=True, limit=2, expected_generation=expected_generation)
        return page.items[0] if page.items else None

    def summary(self, *, expected_generation=None):
        return self._read("telemetry/summary", "telemetry:read", _summary, expected_generation)

    def cycle(self, cycle_uuid, *, expected_generation=None):
        key = _uuid(cycle_uuid)

        def parse(row):
            item = _cycle(row)
            if item.cycle_uuid != key:
                raise APIError("invalid_response")
            return item

        return self._read("cycles/" + key, "cycle:read", parse, expected_generation)

    def measurements(self, *, captured_from=None, captured_before=None, limit=25,
                     cursor=None, expected_generation=None):
        query = _query(limit, cursor)
        for key, value in (("captured_from", captured_from), ("captured_before", captured_before)):
            if value is not None:
                query[key] = _timestamp(value)
        if (captured_from is not None and captured_before is not None
                and _expiry(captured_from) >= _expiry(captured_before)):
            raise APIError("invalid_response")
        return self._read("telemetry/measurements", "telemetry:read",
                          lambda row: _measurement(row, allow_empty=True),
                          expected_generation, query=query, key_field="event_uuid")
