"""Bounded reference codec for the accepted HydroBox physical protocol v1.

This module is intentionally transport-only and has no serial or hardware I/O.
Firmware and Edge implementations must be independent and pass the same golden
fixtures; they must not embed this Python module as their production contract.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Mapping


MAX_FRAME_BYTES = 512
PROTOCOL_MARKER = "HBX"
PROTOCOL_VERSION = "1"

MESSAGE_TYPES = frozenset(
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

_TYPE_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,31}$")
_FIELD_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
_VALUE_RE = re.compile(r"^[A-Za-z0-9._,:+/@-]{1,160}$")
_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-"
    r"[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_BOOT_ID_RE = re.compile(r"^[0-9a-f]{16}$")
_LOGICAL_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
_VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.-]+)?$")
_ERROR_CODE_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,47}$")
_SENSOR_UNITS = {
    "air_humidity": "percent",
    "air_temperature": "degC",
    "orp": "mV",
    "ph": "pH",
    "water_level": "cm",
    "water_temperature": "degC",
}


@dataclass(frozen=True)
class ProtocolError(ValueError):
    """Stable validation failure suitable for negative fixtures."""

    code: str
    detail: str

    def __str__(self) -> str:
        return f"{self.code}: {self.detail}"


@dataclass(frozen=True)
class Frame:
    message_type: str
    seq: int
    fields: dict[str, str]


def crc16_ccitt_false(data: bytes) -> int:
    """CRC-16/CCITT-FALSE: poly 0x1021, init 0xFFFF, xorout 0."""

    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def _protocol_error(code: str, detail: str) -> ProtocolError:
    return ProtocolError(code=code, detail=detail)


def _validate_type(message_type: str) -> None:
    if not _TYPE_RE.fullmatch(message_type):
        raise _protocol_error("BAD_TYPE", "message type syntax")
    if message_type not in MESSAGE_TYPES:
        raise _protocol_error("UNSUPPORTED_TYPE", message_type)


def _validate_seq(seq: int) -> None:
    if isinstance(seq, bool) or not isinstance(seq, int) or not 0 <= seq <= 0xFFFFFFFF:
        raise _protocol_error("INVALID_VALUE", "seq")


def _validate_field(key: str, value: str) -> None:
    if key in {"seq", "crc"} or not _FIELD_RE.fullmatch(key):
        raise _protocol_error("BAD_FIELD", key)
    if not isinstance(value, str) or not _VALUE_RE.fullmatch(value):
        raise _protocol_error("INVALID_VALUE", key)


def serialize_frame(message_type: str, seq: int, fields: Mapping[str, str]) -> bytes:
    """Serialize one canonical LF-terminated frame."""

    _validate_type(message_type)
    _validate_seq(seq)
    normalized = dict(fields)
    for key, value in normalized.items():
        _validate_field(key, value)

    segments = [PROTOCOL_MARKER, PROTOCOL_VERSION, message_type, f"seq={seq}"]
    segments.extend(f"{key}={normalized[key]}" for key in sorted(normalized))
    body = "|".join(segments).encode("ascii")
    wire = body + f"|crc={crc16_ccitt_false(body):04X}\n".encode("ascii")
    if len(wire) > MAX_FRAME_BYTES:
        raise _protocol_error("FRAME_TOO_LONG", str(len(wire)))
    return wire


def parse_frame(wire: bytes | str) -> Frame:
    """Parse framing and CRC. Semantic validation is explicit and separate."""

    if isinstance(wire, str):
        try:
            raw = wire.encode("ascii")
        except UnicodeEncodeError as error:
            raise _protocol_error("NON_ASCII", "frame") from error
    elif isinstance(wire, bytes):
        raw = wire
    else:
        raise _protocol_error("BAD_SYNTAX", "frame must be bytes or str")

    if len(raw) > MAX_FRAME_BYTES:
        raise _protocol_error("FRAME_TOO_LONG", str(len(raw)))
    if not raw.endswith(b"\n"):
        raise _protocol_error("TRUNCATED_FRAME", "missing LF")
    content = raw[:-1]
    if content.endswith(b"\r"):
        content = content[:-1]
    try:
        text = content.decode("ascii")
    except UnicodeDecodeError as error:
        raise _protocol_error("NON_ASCII", "frame") from error

    segments = text.split("|")
    if len(segments) < 5 or segments[0] != PROTOCOL_MARKER:
        raise _protocol_error("BAD_SYNTAX", "marker/segments")
    if segments[1] != PROTOCOL_VERSION:
        raise _protocol_error("UNSUPPORTED_VERSION", segments[1])
    _validate_type(segments[2])
    if not segments[-1].startswith("crc=") or len(segments[-1]) != 8:
        raise _protocol_error("BAD_SYNTAX", "crc field")
    expected_crc = segments[-1][4:]
    if not re.fullmatch(r"[0-9A-F]{4}", expected_crc):
        raise _protocol_error("BAD_SYNTAX", "crc value")
    body_text = "|".join(segments[:-1])
    actual_crc = crc16_ccitt_false(body_text.encode("ascii"))
    if expected_crc != f"{actual_crc:04X}":
        raise _protocol_error("BAD_CRC", expected_crc)

    raw_fields = segments[3:-1]
    if not raw_fields or not raw_fields[0].startswith("seq="):
        raise _protocol_error("MISSING_FIELD", "seq")
    parsed: dict[str, str] = {}
    for item in raw_fields:
        if item.count("=") != 1:
            raise _protocol_error("BAD_SYNTAX", "field")
        key, value = item.split("=", 1)
        if key in parsed:
            raise _protocol_error("DUPLICATE_FIELD", key)
        if key != "seq":
            _validate_field(key, value)
        parsed[key] = value

    try:
        seq = int(parsed.pop("seq"), 10)
    except ValueError as error:
        raise _protocol_error("INVALID_VALUE", "seq") from error
    _validate_seq(seq)
    if list(parsed) != sorted(parsed):
        raise _protocol_error("NON_CANONICAL", "field order")
    return Frame(message_type=segments[2], seq=seq, fields=parsed)


def _required(fields: Mapping[str, str], *names: str) -> None:
    for name in names:
        if name not in fields:
            raise _protocol_error("MISSING_FIELD", name)


def _only(fields: Mapping[str, str], allowed: set[str]) -> None:
    for name in fields:
        if name not in allowed and not name.startswith("x_"):
            raise _protocol_error("UNEXPECTED_FIELD", name)


def _uint(fields: Mapping[str, str], name: str, minimum: int, maximum: int) -> int:
    try:
        value = int(fields[name], 10)
    except (KeyError, ValueError) as error:
        raise _protocol_error("INVALID_VALUE", name) from error
    if not minimum <= value <= maximum:
        raise _protocol_error("INVALID_VALUE", name)
    return value


def _enum(fields: Mapping[str, str], name: str, values: set[str]) -> None:
    if fields.get(name) not in values:
        raise _protocol_error("INVALID_VALUE", name)


def _uuid(fields: Mapping[str, str], name: str) -> None:
    if not _UUID_RE.fullmatch(fields.get(name, "")):
        raise _protocol_error("INVALID_VALUE", name)


def _session(fields: Mapping[str, str]) -> None:
    _uuid(fields, "edge_session")
    if not _BOOT_ID_RE.fullmatch(fields.get("boot_id", "")):
        raise _protocol_error("INVALID_VALUE", "boot_id")


def validate_message(frame: Frame) -> None:
    """Validate required fields and bounded v1 message semantics."""

    f = frame.fields
    t = frame.message_type
    if t == "HELLO":
        allowed = {"edge_session", "heartbeat_ms", "max_frame", "versions"}
        _required(f, *allowed)
        _only(f, allowed)
        _uuid(f, "edge_session")
        _uint(f, "heartbeat_ms", 250, 60_000)
        _uint(f, "max_frame", 128, MAX_FRAME_BYTES)
        if f["versions"] != "1":
            raise _protocol_error("UNSUPPORTED_VERSION", f["versions"])
    elif t == "READY":
        allowed = {"boot_id", "capability_count", "dedupe_capacity", "dedupe_window_ms", "device_id", "firmware", "max_frame", "version", "watchdog_ms"}
        _required(f, *allowed)
        _only(f, allowed)
        if not _BOOT_ID_RE.fullmatch(f["boot_id"]):
            raise _protocol_error("INVALID_VALUE", "boot_id")
        if not _LOGICAL_KEY_RE.fullmatch(f["device_id"]):
            raise _protocol_error("INVALID_VALUE", "device_id")
        if not _VERSION_RE.fullmatch(f["firmware"]):
            raise _protocol_error("INVALID_VALUE", "firmware")
        _uint(f, "capability_count", 1, 64)
        _uint(f, "dedupe_capacity", 1, 4096)
        _uint(f, "dedupe_window_ms", 1_000, 86_400_000)
        _uint(f, "max_frame", 128, MAX_FRAME_BYTES)
        _uint(f, "watchdog_ms", 1_000, 120_000)
        if f["version"] != "1":
            raise _protocol_error("UNSUPPORTED_VERSION", f["version"])
    elif t == "CAPABILITY":
        common = {"feedback", "key", "kind", "max_on_ms", "min_period_ms", "operations", "safe_state", "unit"}
        _required(f, "key", "kind")
        _only(f, common)
        if not _LOGICAL_KEY_RE.fullmatch(f["key"]):
            raise _protocol_error("INVALID_VALUE", "key")
        _enum(f, "kind", {"actuator", "sensor"})
        if f["kind"] == "sensor":
            _required(f, "min_period_ms", "unit")
            _uint(f, "min_period_ms", 100, 3_600_000)
            if any(name in f for name in {"feedback", "max_on_ms", "operations", "safe_state"}):
                raise _protocol_error("UNEXPECTED_FIELD", "actuator capability field")
            if _SENSOR_UNITS.get(f["key"]) != f["unit"]:
                raise _protocol_error("INVALID_VALUE", "unit")
        else:
            _required(f, "feedback", "max_on_ms", "operations", "safe_state")
            if any(name in f for name in {"min_period_ms", "unit"}):
                raise _protocol_error("UNEXPECTED_FIELD", "sensor capability field")
            _enum(f, "safe_state", {"0"})
            _enum(f, "feedback", {"none", "output", "physical"})
            _uint(f, "max_on_ms", 1, 86_400_000)
            operations = f["operations"].split(",")
            if not operations or len(set(operations)) != len(operations) or not set(operations) <= {"run_for", "set_state"}:
                raise _protocol_error("INVALID_VALUE", "operations")
    elif t == "CAPS_END":
        _required(f, "count")
        _only(f, {"count"})
        _uint(f, "count", 1, 64)
    elif t == "SESSION":
        allowed = {"action", "boot_id", "edge_session"}
        _required(f, *allowed)
        _only(f, allowed)
        _session(f)
        _enum(f, "action", {"activate"})
    elif t == "HEARTBEAT":
        allowed = {"boot_id", "edge_session", "queue_depth", "role", "safety", "uptime_ms"}
        _required(f, "boot_id", "edge_session", "role", "safety", "uptime_ms")
        _only(f, allowed)
        _session(f)
        _enum(f, "role", {"arduino", "edge"})
        _enum(f, "safety", {"armed", "safe"})
        _uint(f, "uptime_ms", 0, 0xFFFFFFFF)
        if "queue_depth" in f:
            _uint(f, "queue_depth", 0, 65535)
    elif t == "COMMAND":
        allowed = {"actuator_key", "boot_id", "command_uuid", "duration_ms", "edge_session", "expires_uptime_ms", "operation", "state"}
        _required(f, "boot_id", "command_uuid", "edge_session", "expires_uptime_ms", "operation")
        _only(f, allowed)
        _session(f)
        _uuid(f, "command_uuid")
        _enum(f, "operation", {"all_off", "run_for", "set_state"})
        _uint(f, "expires_uptime_ms", 0, 0xFFFFFFFF)
        if f["operation"] == "all_off":
            if any(name in f for name in {"actuator_key", "duration_ms", "state"}):
                raise _protocol_error("UNEXPECTED_FIELD", "all_off argument")
        elif f["operation"] == "set_state":
            _required(f, "actuator_key", "state")
            _enum(f, "state", {"0", "1"})
            if "duration_ms" in f:
                raise _protocol_error("UNEXPECTED_FIELD", "duration_ms")
        else:
            _required(f, "actuator_key", "duration_ms")
            _uint(f, "duration_ms", 1, 86_400_000)
            if "state" in f:
                raise _protocol_error("UNEXPECTED_FIELD", "state")
        if "actuator_key" in f and not _LOGICAL_KEY_RE.fullmatch(f["actuator_key"]):
            raise _protocol_error("INVALID_VALUE", "actuator_key")
    elif t == "ACK":
        allowed = {"basis", "boot_id", "command_uuid", "edge_session", "stage", "uptime_ms"}
        _required(f, "boot_id", "command_uuid", "edge_session", "stage", "uptime_ms")
        _only(f, allowed)
        _session(f)
        _uuid(f, "command_uuid")
        _enum(f, "stage", {"accepted", "completed"})
        _uint(f, "uptime_ms", 0, 0xFFFFFFFF)
        if f["stage"] == "completed":
            _required(f, "basis")
            _enum(f, "basis", {"feedback_verified", "output_applied", "safe_state_applied"})
        elif "basis" in f:
            raise _protocol_error("UNEXPECTED_FIELD", "basis")
    elif t == "ERROR":
        allowed = {"boot_id", "code", "command_uuid", "edge_session", "ref_seq", "scope", "stage", "terminal", "uptime_ms"}
        _required(f, "code", "scope", "terminal", "uptime_ms")
        _only(f, allowed)
        _enum(f, "scope", {"command", "frame", "link"})
        _enum(f, "terminal", {"0", "1"})
        _uint(f, "uptime_ms", 0, 0xFFFFFFFF)
        if not _ERROR_CODE_RE.fullmatch(f["code"]):
            raise _protocol_error("INVALID_VALUE", "code")
        if "boot_id" in f or "edge_session" in f:
            _required(f, "boot_id", "edge_session")
            _session(f)
        if "command_uuid" in f:
            _uuid(f, "command_uuid")
        if "ref_seq" in f:
            _uint(f, "ref_seq", 0, 0xFFFFFFFF)
        if "stage" in f:
            _enum(f, "stage", {"accept", "execute", "link"})
    elif t == "STATE":
        allowed = {"actuator_key", "basis", "boot_id", "command_uuid", "edge_session", "state", "uptime_ms"}
        _required(f, "actuator_key", "basis", "boot_id", "edge_session", "state", "uptime_ms")
        _only(f, allowed)
        _session(f)
        if not _LOGICAL_KEY_RE.fullmatch(f["actuator_key"]):
            raise _protocol_error("INVALID_VALUE", "actuator_key")
        _enum(f, "basis", {"feedback_verified", "output_applied", "safe_state_applied"})
        _enum(f, "state", {"0", "1"})
        _uint(f, "uptime_ms", 0, 0xFFFFFFFF)
        if "command_uuid" in f:
            _uuid(f, "command_uuid")
    elif t == "TELEMETRY":
        allowed = {"batch_seq", "batch_size", "boot_id", "edge_session", "error_code", "index", "sensor_key", "status", "unit", "uptime_ms", "value"}
        _required(f, "batch_seq", "batch_size", "boot_id", "edge_session", "index", "sensor_key", "status", "unit", "uptime_ms")
        _only(f, allowed)
        _session(f)
        _enum(f, "status", {"error", "missing", "ok"})
        _uint(f, "batch_seq", 0, 0xFFFFFFFF)
        size = _uint(f, "batch_size", 1, 64)
        index = _uint(f, "index", 0, 63)
        if index >= size:
            raise _protocol_error("INVALID_VALUE", "index")
        _uint(f, "uptime_ms", 0, 0xFFFFFFFF)
        if not _LOGICAL_KEY_RE.fullmatch(f["sensor_key"]):
            raise _protocol_error("INVALID_VALUE", "sensor_key")
        if _SENSOR_UNITS.get(f["sensor_key"]) != f["unit"]:
            raise _protocol_error("INVALID_VALUE", "unit")
        if f["status"] == "ok":
            _required(f, "value")
            if "error_code" in f:
                raise _protocol_error("UNEXPECTED_FIELD", "error_code")
            try:
                float(f["value"])
            except ValueError as error:
                raise _protocol_error("INVALID_VALUE", "value") from error
        else:
            if "value" in f:
                raise _protocol_error("UNEXPECTED_FIELD", "value")
            _required(f, "error_code")
    elif t == "QUERY":
        allowed = {"boot_id", "command_uuid", "edge_session", "target"}
        _required(f, "boot_id", "edge_session", "target")
        _only(f, allowed)
        _session(f)
        _enum(f, "target", {"command", "states"})
        if f["target"] == "command":
            _required(f, "command_uuid")
            _uuid(f, "command_uuid")
        elif "command_uuid" in f:
            raise _protocol_error("UNEXPECTED_FIELD", "command_uuid")


def decode_and_validate(wire: bytes | str) -> Frame:
    frame = parse_frame(wire)
    validate_message(frame)
    return frame
