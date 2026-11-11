"""Bounded local IPC: read V1, control V2, camera V3, installed policies V4."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
import re
from uuid import UUID

from .local_snapshot import LocalSnapshot
from .local_policies import validate_page_request

MAX_REQUEST_BYTES = 4096
MAX_RESPONSE_BYTES = 32768
_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_TOKEN = re.compile(r"[0-9a-f]{64}\Z")
_FIELDS = {"login": {"password"}, "snapshot": {"token"}, "logout": {"token"}}
CONTROL_SCOPE = "actuators.local.control"
CONTROL_ACTUATORS = frozenset({'fan', 'led_lamp', 'water_pump'})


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


def decode_request(wire: bytes, *, allow_control: bool = False, allow_camera: bool = False,
                   allow_policies: bool = False) -> dict:
    if type(wire) is not bytes or not 1 <= len(wire) <= MAX_REQUEST_BYTES or not wire.endswith(b"\n"):
        raise InvalidLocalRequest()
    try:
        request = json.loads(wire.decode("utf-8"), object_pairs_hook=_unique_pairs,
                             parse_constant=_bad_constant)
        versions = ((1,) + ((2,) if allow_control else ()) + ((3,) if allow_camera else ())
                    + ((4,) if allow_policies else ()))
        if type(request) is not dict or type(request.get("v")) is not int or request['v'] not in versions:
            raise InvalidLocalRequest()
        correlation = request.get("id")
        operation = request.get("op")
        fields = _FIELDS
        if request['v'] == 2 or (request['v'] in (3, 4) and allow_control):
            fields = {**_FIELDS, 'set_state': {'token', 'command_uuid', 'actuator_key', 'state'},
                      'command_status': {'token', 'command_uuid'}}
        if request['v'] == 3 or (request['v'] == 4 and allow_camera):
            fields = {**fields, 'camera_ticket': {'token'}}
        if request['v'] == 4:
            fields = {**fields, 'policy_page': {'token', 'collection', 'after', 'revision'}}
        if (type(correlation) is not str or not _ID.fullmatch(correlation)
                or type(operation) is not str or operation not in fields
                or set(request) != {"v", "id", "op"} | fields[operation]):
            raise InvalidLocalRequest()
        if operation == "login":
            if type(request["password"]) is not str or len(request["password"]) > 128:
                raise InvalidLocalRequest()
        elif type(request["token"]) is not str or not _TOKEN.fullmatch(request["token"]):
            raise InvalidLocalRequest()
        if operation in ('set_state', 'command_status'):
            value = request['command_uuid']
            if type(value) is not str or str(UUID(value)) != value or UUID(value).version not in (1, 2, 3, 4, 5):
                raise InvalidLocalRequest()
        if operation == 'set_state' and (
            type(request['actuator_key']) is not str or request['actuator_key'] not in CONTROL_ACTUATORS
            or type(request['state']) is not int or request['state'] not in (0, 1)
        ):
            raise InvalidLocalRequest()
        if operation == 'policy_page':
            validate_page_request(request['collection'], request['after'], request['revision'])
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
