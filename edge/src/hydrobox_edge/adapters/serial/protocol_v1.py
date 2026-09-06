"""Independent Edge codec for the accepted HydroBox physical protocol v1."""

from __future__ import annotations

import re
from typing import Mapping

from ...domain.errors import ProtocolViolation
from ...ports.protocol import ProtocolFrame


MAX_FRAME_BYTES = 512
_TYPES = frozenset(
    {
        "ACK",
        "CAPABILITY",
        "CAPS_END",
        "COMMAND",
        "ERROR",
        "HEARTBEAT",
        "HELLO",
        "QUERY",
        "READY",
        "SESSION",
        "STATE",
        "TELEMETRY",
    }
)
_TYPE = re.compile(r"^[A-Z][A-Z0-9_]{0,31}$")
_FIELD = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
_VALUE = re.compile(r"^[A-Za-z0-9._,:+/@-]{1,160}$")
_UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_BOOT_ID = re.compile(r"^[0-9a-f]{16}$")
_LOGICAL_KEY = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
_SEMVER = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.-]+)?$")
_ERROR_CODE = re.compile(r"^[A-Z][A-Z0-9_]{0,47}$")
_SENSOR_UNITS = {
    "air_humidity": "percent",
    "air_temperature": "degC",
    "orp": "mV",
    "ph": "pH",
    "water_level": "cm",
    "water_temperature": "degC",
}


class EdgeProtocolError(ProtocolViolation):
    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


def crc16(data: bytes) -> int:
    value = 0xFFFF
    for byte in data:
        value ^= byte << 8
        for _ in range(8):
            value = ((value << 1) ^ 0x1021) & 0xFFFF if value & 0x8000 else (value << 1) & 0xFFFF
    return value


def encode_frame(message_type: str, seq: int, fields: Mapping[str, str]) -> bytes:
    _validate_type(message_type)
    _validate_uint_value(seq, "seq", 0, 0xFFFFFFFF)
    copied = dict(fields)
    for key, value in copied.items():
        _validate_field(key, value)
    body = "|".join(
        ["HBX", "1", message_type, f"seq={seq}"]
        + [f"{key}={copied[key]}" for key in sorted(copied)]
    ).encode("ascii")
    wire = body + f"|crc={crc16(body):04X}\n".encode("ascii")
    if len(wire) > MAX_FRAME_BYTES:
        _fail("FRAME_TOO_LONG", str(len(wire)))
    return wire


def decode_frame(wire: bytes | str) -> ProtocolFrame:
    raw = _to_ascii(wire)
    if len(raw) > MAX_FRAME_BYTES:
        _fail("FRAME_TOO_LONG", str(len(raw)))
    if not raw.endswith(b"\n"):
        _fail("TRUNCATED_FRAME", "missing LF")
    payload = raw[:-1]
    if payload.endswith(b"\r"):
        payload = payload[:-1]
    text = payload.decode("ascii")
    parts = text.split("|")
    if len(parts) < 5 or parts[0] != "HBX":
        _fail("BAD_SYNTAX", "marker/segments")
    if parts[1] != "1":
        _fail("UNSUPPORTED_VERSION", parts[1])
    _validate_type(parts[2])
    if not re.fullmatch(r"crc=[0-9A-F]{4}", parts[-1]):
        _fail("BAD_SYNTAX", "crc")
    body = "|".join(parts[:-1]).encode("ascii")
    if parts[-1][4:] != f"{crc16(body):04X}":
        _fail("BAD_CRC", parts[-1][4:])

    parsed: dict[str, str] = {}
    order: list[str] = []
    for part in parts[3:-1]:
        if part.count("=") != 1:
            _fail("BAD_SYNTAX", "field")
        key, value = part.split("=", 1)
        if key in parsed:
            _fail("DUPLICATE_FIELD", key)
        if key != "seq":
            _validate_field(key, value)
            order.append(key)
        parsed[key] = value
    if not parts[3].startswith("seq=") or "seq" not in parsed:
        _fail("MISSING_FIELD", "seq")
    if order != sorted(order):
        _fail("NON_CANONICAL", "field order")
    try:
        seq = int(parsed.pop("seq"), 10)
    except ValueError:
        _fail("INVALID_VALUE", "seq")
    _validate_uint_value(seq, "seq", 0, 0xFFFFFFFF)
    frame = ProtocolFrame(parts[2], seq, parsed)
    _validate_semantics(frame)
    return frame


class ProtocolV1Codec:
    """Stateless port adapter for the accepted protocol-v1 codec."""

    def encode(self, message_type: str, seq: int, fields: Mapping[str, str]) -> bytes:
        return encode_frame(message_type, seq, fields)

    def decode(self, wire: bytes | str) -> ProtocolFrame:
        return decode_frame(wire)


def _to_ascii(wire: bytes | str) -> bytes:
    if isinstance(wire, bytes):
        try:
            wire.decode("ascii")
        except UnicodeDecodeError:
            _fail("NON_ASCII", "frame")
        return wire
    if isinstance(wire, str):
        try:
            return wire.encode("ascii")
        except UnicodeEncodeError:
            _fail("NON_ASCII", "frame")
    _fail("BAD_SYNTAX", "frame type")


def _validate_type(message_type: str) -> None:
    if not _TYPE.fullmatch(message_type):
        _fail("BAD_TYPE", message_type)
    if message_type not in _TYPES:
        _fail("UNSUPPORTED_TYPE", message_type)


def _validate_field(key: str, value: str) -> None:
    if key in {"seq", "crc"} or not _FIELD.fullmatch(key):
        _fail("BAD_FIELD", key)
    if not isinstance(value, str) or not _VALUE.fullmatch(value):
        _fail("INVALID_VALUE", key)


def _validate_semantics(frame: ProtocolFrame) -> None:
    handlers = {
        "ACK": _ack,
        "CAPABILITY": _capability,
        "CAPS_END": _caps_end,
        "COMMAND": _command,
        "ERROR": _error,
        "HEARTBEAT": _heartbeat,
        "HELLO": _hello,
        "QUERY": _query,
        "READY": _ready,
        "SESSION": _session_message,
        "STATE": _state,
        "TELEMETRY": _telemetry,
    }
    handlers[frame.message_type](frame.fields)


def _hello(fields: Mapping[str, str]) -> None:
    allowed = {"edge_session", "heartbeat_ms", "max_frame", "versions"}
    _shape(fields, allowed, allowed)
    _uuid(fields, "edge_session")
    _uint(fields, "heartbeat_ms", 250, 60_000)
    _uint(fields, "max_frame", 128, MAX_FRAME_BYTES)
    if fields["versions"] != "1":
        _fail("UNSUPPORTED_VERSION", fields["versions"])


def _ready(fields: Mapping[str, str]) -> None:
    allowed = {"boot_id", "capability_count", "dedupe_capacity", "dedupe_window_ms", "device_id", "firmware", "max_frame", "version", "watchdog_ms"}
    _shape(fields, allowed, allowed)
    _boot(fields)
    if not _LOGICAL_KEY.fullmatch(fields["device_id"]) or not _SEMVER.fullmatch(fields["firmware"]):
        _fail("INVALID_VALUE", "device_id/firmware")
    _uint(fields, "capability_count", 1, 64)
    _uint(fields, "dedupe_capacity", 1, 4096)
    _uint(fields, "dedupe_window_ms", 1000, 86_400_000)
    _uint(fields, "max_frame", 128, MAX_FRAME_BYTES)
    _uint(fields, "watchdog_ms", 1000, 120_000)
    if fields["version"] != "1":
        _fail("UNSUPPORTED_VERSION", fields["version"])


def _capability(fields: Mapping[str, str]) -> None:
    allowed = {"feedback", "key", "kind", "max_on_ms", "min_period_ms", "operations", "safe_state", "unit"}
    _shape(fields, {"key", "kind"}, allowed)
    if not _LOGICAL_KEY.fullmatch(fields["key"]):
        _fail("INVALID_VALUE", "key")
    _one_of(fields, "kind", {"actuator", "sensor"})
    if fields["kind"] == "sensor":
        _shape(fields, {"key", "kind", "min_period_ms", "unit"}, allowed)
        if any(item in fields for item in {"feedback", "max_on_ms", "operations", "safe_state"}):
            _fail("UNEXPECTED_FIELD", "actuator capability")
        _uint(fields, "min_period_ms", 100, 3_600_000)
        if _SENSOR_UNITS.get(fields["key"]) != fields["unit"]:
            _fail("INVALID_VALUE", "unit")
    else:
        required = {"feedback", "key", "kind", "max_on_ms", "operations", "safe_state"}
        _shape(fields, required, allowed)
        if "min_period_ms" in fields or "unit" in fields:
            _fail("UNEXPECTED_FIELD", "sensor capability")
        _one_of(fields, "feedback", {"none", "output", "physical"})
        _one_of(fields, "safe_state", {"0"})
        _uint(fields, "max_on_ms", 1, 86_400_000)
        operations = fields["operations"].split(",")
        if len(operations) != len(set(operations)) or not set(operations) <= {"run_for", "set_state"}:
            _fail("INVALID_VALUE", "operations")


def _caps_end(fields: Mapping[str, str]) -> None:
    _shape(fields, {"count"}, {"count"})
    _uint(fields, "count", 1, 64)


def _session_message(fields: Mapping[str, str]) -> None:
    allowed = {"action", "boot_id", "edge_session"}
    _shape(fields, allowed, allowed)
    _session(fields)
    _one_of(fields, "action", {"activate"})


def _heartbeat(fields: Mapping[str, str]) -> None:
    allowed = {"boot_id", "edge_session", "queue_depth", "role", "safety", "uptime_ms"}
    _shape(fields, {"boot_id", "edge_session", "role", "safety", "uptime_ms"}, allowed)
    _session(fields)
    _one_of(fields, "role", {"arduino", "edge"})
    _one_of(fields, "safety", {"armed", "safe"})
    _uint(fields, "uptime_ms", 0, 0xFFFFFFFF)
    if "queue_depth" in fields:
        _uint(fields, "queue_depth", 0, 65_535)


def _command(fields: Mapping[str, str]) -> None:
    allowed = {"actuator_key", "boot_id", "command_uuid", "duration_ms", "edge_session", "expires_uptime_ms", "operation", "state"}
    required = {"boot_id", "command_uuid", "edge_session", "expires_uptime_ms", "operation"}
    _shape(fields, required, allowed)
    _session(fields)
    _uuid(fields, "command_uuid")
    _uint(fields, "expires_uptime_ms", 0, 0xFFFFFFFF)
    _one_of(fields, "operation", {"all_off", "run_for", "set_state"})
    operation = fields["operation"]
    if operation == "all_off":
        if any(item in fields for item in {"actuator_key", "duration_ms", "state"}):
            _fail("UNEXPECTED_FIELD", "all_off argument")
    elif operation == "run_for":
        _shape(fields, required | {"actuator_key", "duration_ms"}, allowed)
        _uint(fields, "duration_ms", 1, 86_400_000)
        if "state" in fields:
            _fail("UNEXPECTED_FIELD", "state")
    else:
        _shape(fields, required | {"actuator_key", "state"}, allowed)
        _one_of(fields, "state", {"0", "1"})
        if "duration_ms" in fields:
            _fail("UNEXPECTED_FIELD", "duration_ms")
    if "actuator_key" in fields and not _LOGICAL_KEY.fullmatch(fields["actuator_key"]):
        _fail("INVALID_VALUE", "actuator_key")


def _ack(fields: Mapping[str, str]) -> None:
    allowed = {"basis", "boot_id", "command_uuid", "edge_session", "stage", "uptime_ms"}
    required = {"boot_id", "command_uuid", "edge_session", "stage", "uptime_ms"}
    _shape(fields, required, allowed)
    _session(fields)
    _uuid(fields, "command_uuid")
    _one_of(fields, "stage", {"accepted", "completed"})
    _uint(fields, "uptime_ms", 0, 0xFFFFFFFF)
    if fields["stage"] == "completed":
        _shape(fields, required | {"basis"}, allowed)
        _one_of(fields, "basis", {"feedback_verified", "output_applied", "safe_state_applied"})
    elif "basis" in fields:
        _fail("UNEXPECTED_FIELD", "basis")


def _error(fields: Mapping[str, str]) -> None:
    allowed = {"boot_id", "code", "command_uuid", "edge_session", "ref_seq", "scope", "stage", "terminal", "uptime_ms"}
    _shape(fields, {"code", "scope", "terminal", "uptime_ms"}, allowed)
    _one_of(fields, "scope", {"command", "frame", "link"})
    _one_of(fields, "terminal", {"0", "1"})
    _uint(fields, "uptime_ms", 0, 0xFFFFFFFF)
    if not _ERROR_CODE.fullmatch(fields["code"]):
        _fail("INVALID_VALUE", "code")
    if "boot_id" in fields or "edge_session" in fields:
        _session(fields)
    if "command_uuid" in fields:
        _uuid(fields, "command_uuid")
    if "ref_seq" in fields:
        _uint(fields, "ref_seq", 0, 0xFFFFFFFF)
    if "stage" in fields:
        _one_of(fields, "stage", {"accept", "execute", "link"})


def _state(fields: Mapping[str, str]) -> None:
    allowed = {"actuator_key", "basis", "boot_id", "command_uuid", "edge_session", "state", "uptime_ms"}
    required = {"actuator_key", "basis", "boot_id", "edge_session", "state", "uptime_ms"}
    _shape(fields, required, allowed)
    _session(fields)
    if not _LOGICAL_KEY.fullmatch(fields["actuator_key"]):
        _fail("INVALID_VALUE", "actuator_key")
    _one_of(fields, "basis", {"feedback_verified", "output_applied", "safe_state_applied"})
    _one_of(fields, "state", {"0", "1"})
    _uint(fields, "uptime_ms", 0, 0xFFFFFFFF)
    if "command_uuid" in fields:
        _uuid(fields, "command_uuid")


def _telemetry(fields: Mapping[str, str]) -> None:
    allowed = {"batch_seq", "batch_size", "boot_id", "edge_session", "error_code", "index", "sensor_key", "status", "unit", "uptime_ms", "value"}
    required = {"batch_seq", "batch_size", "boot_id", "edge_session", "index", "sensor_key", "status", "unit", "uptime_ms"}
    _shape(fields, required, allowed)
    _session(fields)
    _one_of(fields, "status", {"error", "missing", "ok"})
    _uint(fields, "batch_seq", 0, 0xFFFFFFFF)
    size = _uint(fields, "batch_size", 1, 64)
    if _uint(fields, "index", 0, 63) >= size:
        _fail("INVALID_VALUE", "index")
    _uint(fields, "uptime_ms", 0, 0xFFFFFFFF)
    if _SENSOR_UNITS.get(fields["sensor_key"]) != fields["unit"]:
        _fail("INVALID_VALUE", "sensor_key/unit")
    if fields["status"] == "ok":
        _shape(fields, required | {"value"}, allowed)
        if "error_code" in fields:
            _fail("UNEXPECTED_FIELD", "error_code")
        try:
            float(fields["value"])
        except ValueError:
            _fail("INVALID_VALUE", "value")
    else:
        _shape(fields, required | {"error_code"}, allowed)
        if "value" in fields:
            _fail("UNEXPECTED_FIELD", "value")


def _query(fields: Mapping[str, str]) -> None:
    allowed = {"boot_id", "command_uuid", "edge_session", "target"}
    required = {"boot_id", "edge_session", "target"}
    _shape(fields, required, allowed)
    _session(fields)
    _one_of(fields, "target", {"command", "states"})
    if fields["target"] == "command":
        _shape(fields, required | {"command_uuid"}, allowed)
        _uuid(fields, "command_uuid")
    elif "command_uuid" in fields:
        _fail("UNEXPECTED_FIELD", "command_uuid")


def _shape(fields: Mapping[str, str], required: set[str], allowed: set[str]) -> None:
    missing = required - fields.keys()
    if missing:
        _fail("MISSING_FIELD", sorted(missing)[0])
    unexpected = [key for key in fields if key not in allowed and not key.startswith("x_")]
    if unexpected:
        _fail("UNEXPECTED_FIELD", unexpected[0])


def _session(fields: Mapping[str, str]) -> None:
    _shape(fields, {"boot_id", "edge_session"}, set(fields))
    _boot(fields)
    _uuid(fields, "edge_session")


def _boot(fields: Mapping[str, str]) -> None:
    if not _BOOT_ID.fullmatch(fields.get("boot_id", "")):
        _fail("INVALID_VALUE", "boot_id")


def _uuid(fields: Mapping[str, str], name: str) -> None:
    if not _UUID.fullmatch(fields.get(name, "")):
        _fail("INVALID_VALUE", name)


def _uint(fields: Mapping[str, str], name: str, minimum: int, maximum: int) -> int:
    try:
        value = int(fields[name], 10)
    except (KeyError, ValueError):
        _fail("INVALID_VALUE", name)
    _validate_uint_value(value, name, minimum, maximum)
    return value


def _validate_uint_value(value: int, name: str, minimum: int, maximum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        _fail("INVALID_VALUE", name)


def _one_of(fields: Mapping[str, str], name: str, choices: set[str]) -> None:
    if fields.get(name) not in choices:
        _fail("INVALID_VALUE", name)


def _fail(code: str, detail: str) -> None:
    raise EdgeProtocolError(code, detail)
