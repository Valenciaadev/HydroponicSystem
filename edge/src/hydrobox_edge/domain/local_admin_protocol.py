"""Owner-local administration v1; distinct from the reader protocol/API."""
import json
import re
from uuid import UUID

from .local_recovery import password_bytes

MAX_BYTES = 4096


class InvalidAdminDocument(ValueError):
    def __init__(self):
        super().__init__("invalid local administration document")


def canonical_uuid(value):
    try:
        return type(value) is str and str(UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise InvalidAdminDocument()
        result[key] = value
    return result


def _constant(_):
    raise InvalidAdminDocument()


def decode_document(wire):
    try:
        if type(wire) is not bytes or not 1 <= len(wire) <= MAX_BYTES or not wire.endswith(b"\n"):
            raise ValueError
        document = json.loads(wire.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)
        if (type(document) is not dict or type(document.get("v")) is not int or document["v"] != 1
                or type(document.get("id")) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", document["id"])):
            raise ValueError
        return document
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise InvalidAdminDocument() from None


def decode_request(wire):
    request = decode_document(wire)
    operation = request.get("op")
    if operation == "status" and set(request) == {"v", "id", "op"}:
        return request
    if operation == "provision" and set(request) == {"v", "id", "op", "password", "expected_generation"}:
        expected = request["expected_generation"]
        if expected is None or canonical_uuid(expected):
            try:
                password_bytes(request["password"])
                return request
            except ValueError:
                pass
    raise InvalidAdminDocument()


def encode_document(document):
    wire = (json.dumps(document, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n").encode("ascii")
    if len(wire) > MAX_BYTES:
        raise InvalidAdminDocument()
    return wire
