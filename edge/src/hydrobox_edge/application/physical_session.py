"""Protocol-v1 handshake and session state independent from serial I/O."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from uuid import uuid4

from ..adapters.serial.protocol_v1 import ProtocolFrame, encode_frame
from ..adapters.simulation.clock import SystemClock
from ..domain.errors import ProtocolViolation, TransientAdapterError
from ..domain.commands import CommandOperation, PhysicalCommand
from ..ports.clock import Clock


CANONICAL_CAPABILITIES = frozenset(
    {
        "air_humidity",
        "air_temperature",
        "fan",
        "flora_bloom_pump",
        "flora_grow_pump",
        "flora_micro_pump",
        "led_lamp",
        "orp",
        "ph",
        "water_level",
        "water_pump",
        "water_temperature",
    }
)


class SessionPhase(str, Enum):
    DISCONNECTED = "disconnected"
    AWAIT_READY = "await_ready"
    AWAIT_CAPABILITIES = "await_capabilities"
    AWAIT_ACTIVATION = "await_activation"
    ACTIVE = "active"


@dataclass
class PhysicalSession:
    edge_session: str
    heartbeat_ms: int = 1_000
    required_capability_keys: frozenset[str] = CANONICAL_CAPABILITIES
    clock: Clock = field(default_factory=SystemClock)
    uncertainty_ms: int = 100
    phase: SessionPhase = SessionPhase.DISCONNECTED
    boot_id: str | None = None
    last_uptime_ms: int | None = None
    capabilities: dict[str, dict[str, str]] = field(default_factory=dict)
    _expected_capabilities: int | None = None
    _next_seq: int = 0
    _heartbeat_received_ms: int | None = None
    _watchdog_ms: int = 0
    _dedupe_window_ms: int = 0
    _armed: bool = False
    _started: bool = False

    def start(self) -> bytes:
        if self._started:
            self.edge_session = str(uuid4())
        self._started = True
        self._heartbeat_received_ms = None
        self._armed = False
        self.phase = SessionPhase.AWAIT_READY
        self.boot_id = None
        self.last_uptime_ms = None
        self.capabilities.clear()
        self._expected_capabilities = None
        return encode_frame(
            "HELLO",
            self.next_seq(),
            {
                "edge_session": self.edge_session,
                "heartbeat_ms": str(self.heartbeat_ms),
                "max_frame": "512",
                "versions": "1",
            },
        )

    def receive_handshake(self, frame: ProtocolFrame) -> bytes | None:
        if self.phase is SessionPhase.AWAIT_READY:
            if frame.message_type != "READY":
                raise ProtocolViolation("READY required before capabilities")
            self.boot_id = frame.fields["boot_id"]
            self._watchdog_ms = int(frame.fields["watchdog_ms"])
            self._dedupe_window_ms = int(frame.fields["dedupe_window_ms"])
            if self._watchdog_ms < 3 * self.heartbeat_ms or frame.fields["max_frame"] != "512":
                raise ProtocolViolation("incompatible physical session safety limits")
            self._expected_capabilities = int(frame.fields["capability_count"])
            self.phase = SessionPhase.AWAIT_CAPABILITIES
            return None
        if self.phase is not SessionPhase.AWAIT_CAPABILITIES:
            raise ProtocolViolation("handshake frame is not expected")
        if frame.message_type == "CAPABILITY":
            key = frame.fields["key"]
            sensors = {"air_humidity", "air_temperature", "orp", "ph", "water_level", "water_temperature"}
            expected_kind = "sensor" if key in sensors else "actuator"
            if key not in self.required_capability_keys or frame.fields["kind"] != expected_kind:
                raise ProtocolViolation("unexpected capability identity or kind")
            if key in self.capabilities:
                raise ProtocolViolation("duplicate capability")
            self.capabilities[key] = dict(frame.fields)
            if len(self.capabilities) > (self._expected_capabilities or 0):
                raise ProtocolViolation("capability count exceeded")
            return None
        if frame.message_type != "CAPS_END":
            raise ProtocolViolation("CAPABILITY or CAPS_END required")
        declared = int(frame.fields["count"])
        if declared != self._expected_capabilities or declared != len(self.capabilities):
            raise ProtocolViolation("capability count mismatch")
        if set(self.capabilities) != self.required_capability_keys:
            raise ProtocolViolation("required capability set mismatch")
        if self.boot_id is None:
            raise ProtocolViolation("READY did not establish boot_id")
        activation = encode_frame(
            "SESSION",
            self.next_seq(),
            {"action": "activate", "boot_id": self.boot_id, "edge_session": self.edge_session},
        )
        self.phase = SessionPhase.AWAIT_ACTIVATION
        return activation

    def confirm_activation_sent(self) -> None:
        if self.phase is not SessionPhase.AWAIT_ACTIVATION:
            raise ProtocolViolation("session activation is not pending")
        self.phase = SessionPhase.ACTIVE

    def observe_heartbeat(self, frame: ProtocolFrame) -> None:
        self.require_active()
        if frame.message_type != "HEARTBEAT" or frame.fields["role"] != "arduino":
            raise ProtocolViolation("Arduino heartbeat required")
        self._verify_session(frame)
        uptime = int(frame.fields["uptime_ms"])
        if self.last_uptime_ms is not None and ((uptime - self.last_uptime_ms) & 0xFFFFFFFF) >= 0x80000000:
            self.disconnect()
            raise ProtocolViolation("Arduino uptime regressed; renegotiation required")
        self.last_uptime_ms = uptime
        self._heartbeat_received_ms = self.clock.monotonic_ms()
        self._armed = frame.fields["safety"] == "armed"

    def command_envelope(self, ttl_ms: int) -> dict[str, str]:
        self.require_active()
        uptime = self.current_uptime_ms()
        if type(ttl_ms) is not int or not 100 <= ttl_ms <= min(3_600_000, self._dedupe_window_ms):
            raise ProtocolViolation("command TTL is outside negotiated protocol limits")
        if ttl_ms - self.uncertainty_ms < 100:
            raise ProtocolViolation("command TTL has insufficient uncertainty margin")
        return {
            "boot_id": self.boot_id or "",
            "edge_session": self.edge_session,
            "expires_uptime_ms": str((uptime + ttl_ms - self.uncertainty_ms) & 0xFFFFFFFF),
        }

    def current_uptime_ms(self) -> int:
        self.require_active()
        if self.last_uptime_ms is None or self._heartbeat_received_ms is None or not self._armed:
            raise TransientAdapterError("Arduino armed uptime is unknown")
        elapsed = self.clock.monotonic_ms() - self._heartbeat_received_ms
        if elapsed < 0 or elapsed >= self._watchdog_ms:
            raise TransientAdapterError("Arduino heartbeat is stale")
        return (self.last_uptime_ms + elapsed) & 0xFFFFFFFF

    def validate_command(self, command: PhysicalCommand) -> None:
        command.validate()
        if command.operation is CommandOperation.ALL_OFF:
            return
        capability = self.capabilities.get(command.actuator_key or "")
        if capability is None or capability.get("kind") != "actuator":
            raise ProtocolViolation("command actuator was not negotiated")
        if command.operation.value not in capability["operations"].split(","):
            raise ProtocolViolation("command operation was not negotiated")
        if command.duration_ms is not None and command.duration_ms > int(capability["max_on_ms"]):
            raise ProtocolViolation("command exceeds negotiated max_on_ms")

    def verify_active_frame(self, frame: ProtocolFrame) -> None:
        self.require_active()
        self._verify_session(frame)

    def disconnect(self) -> None:
        self.phase = SessionPhase.DISCONNECTED
        self.boot_id = None
        self.last_uptime_ms = None
        self.capabilities.clear()
        self._expected_capabilities = None
        self._heartbeat_received_ms = None
        self._armed = False

    def next_seq(self) -> int:
        value = self._next_seq
        self._next_seq = (self._next_seq + 1) & 0xFFFFFFFF
        return value

    def require_active(self) -> None:
        if self.phase is not SessionPhase.ACTIVE or self.boot_id is None:
            raise TransientAdapterError("physical session is not active")

    def _verify_session(self, frame: ProtocolFrame) -> None:
        if frame.fields.get("edge_session") != self.edge_session or frame.fields.get("boot_id") != self.boot_id:
            raise ProtocolViolation("frame belongs to another physical session")
