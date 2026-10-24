"""Bounded local read protocol v1. No shared HTTP/MQTT contract is changed."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
import re

from .local_snapshot import LocalSnapshot

MAX_REQUEST_BYTES = 4096
MAX_RESPONSE_BYTES = 32768
_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_TOKEN = re.compile(r"[0-9a-f]{64}\Z")
_FIELDS = {"login": {"password"}, "snapshot": {"token"}, "logout": {"token"}}


class InvalidLocalRequest(ValueError):
    def __init__(self):
        super().__init__("invalid local read request")


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidLocalRequest()
        result[key] = value
    return result


def _bad_constant(_):
    raise InvalidLocalRequest()


def decode_request(wire: bytes) -> dict:
    if type(wire) is not bytes or not 1 <= len(wire) <= MAX_REQUEST_BYTES or not wire.endswith(b"\n"):
        raise InvalidLocalRequest()
    try:
        request = json.loads(wire.decode("utf-8"), object_pairs_hook=_unique_pairs,
                             parse_constant=_bad_constant)
        if type(request) is not dict or type(request.get("v")) is not int or request["v"] != 1:
            raise InvalidLocalRequest()
        correlation = request.get("id")
        operation = request.get("op")
        if (type(correlation) is not str or not _ID.fullmatch(correlation)
                or type(operation) is not str or operation not in _FIELDS
                or set(request) != {"v", "id", "op"} | _FIELDS[operation]):
            raise InvalidLocalRequest()
        if operation == "login":
            if type(request["password"]) is not str or len(request["password"]) > 128:
                raise InvalidLocalRequest()
        elif type(request["token"]) is not str or not _TOKEN.fullmatch(request["token"]):
            raise InvalidLocalRequest()
    except (ValueError, UnicodeError, TypeError, RecursionError):
        raise InvalidLocalRequest() from None
    return request


def snapshot_document(snapshot: LocalSnapshot) -> dict:
    if type(snapshot) is not LocalSnapshot:
        raise ValueError("local read source did not return a snapshot")
    return asdict(snapshot)


def _json_date(value):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("unsupported local response value")
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def encode_response(response: dict) -> bytes:
    wire = (json.dumps(response, ensure_ascii=True, allow_nan=False, separators=(",", ":"),
                       default=_json_date) + "\n").encode("ascii")
    if len(wire) > MAX_RESPONSE_BYTES:
        raise ValueError("local response is too large")
    return wire
