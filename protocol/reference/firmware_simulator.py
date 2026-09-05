"""Deterministic, hardware-free behavioral simulator for protocol v1.

It is a review aid, not production firmware. It models command idempotency,
sessions, completion, ALL_OFF and watchdog safety with a fake monotonic clock.
"""

from __future__ import annotations

from dataclasses import dataclass

from .hydrobox_protocol_v1 import Frame, decode_and_validate


SAFE_ACTUATOR_KEYS = (
    "fan",
    "flora_bloom_pump",
    "flora_grow_pump",
    "flora_micro_pump",
    "led_lamp",
    "water_pump",
)


@dataclass(frozen=True)
class SimEvent:
    message_type: str
    fields: dict[str, str]


class FirmwareSimulator:
    """Small state machine used to prove v1 lifecycle rules."""

    def __init__(self, *, boot_id: str = "0123456789abcdef", watchdog_ms: int = 5000):
        self.boot_id = boot_id
        self.watchdog_ms = watchdog_ms
        self.now_ms = 0
        self.edge_session: str | None = None
        self.last_heartbeat_ms: int | None = None
        self.states = {key: 0 for key in SAFE_ACTUATOR_KEYS}
        self.max_on_ms = {key: 60_000 for key in SAFE_ACTUATOR_KEYS}
        self.records: dict[str, dict] = {}
        self.execution_count = 0

    def activate(self, edge_session: str) -> None:
        self.edge_session = edge_session
        self.last_heartbeat_ms = self.now_ms

    def reset(self, new_boot_id: str) -> None:
        self.boot_id = new_boot_id
        self.edge_session = None
        self.last_heartbeat_ms = None
        self.records.clear()
        for key in self.states:
            self.states[key] = 0

    def heartbeat(self, edge_session: str, boot_id: str) -> SimEvent:
        if edge_session != self.edge_session or boot_id != self.boot_id:
            return self._error("SESSION_MISMATCH", terminal="0")
        self.last_heartbeat_ms = self.now_ms
        return SimEvent("HEARTBEAT", {"safety": "armed", "uptime_ms": str(self.now_ms)})

    def receive(self, wire: bytes | str) -> tuple[SimEvent, ...]:
        """Validate one wire command before allowing any state transition."""

        frame = decode_and_validate(wire)
        if frame.message_type != "COMMAND":
            return (self._error("UNSUPPORTED_TYPE", terminal="0"),)
        return self.handle_command(frame)

    def handle_command(self, frame: Frame) -> tuple[SimEvent, ...]:
        fields = frame.fields
        if fields["edge_session"] != self.edge_session or fields["boot_id"] != self.boot_id:
            return (self._error("SESSION_MISMATCH", terminal="1", command_uuid=fields["command_uuid"]),)

        command_uuid = fields["command_uuid"]
        payload = tuple(sorted(fields.items()))
        existing = self.records.get(command_uuid)
        if existing is not None:
            if existing["payload"] != payload:
                return (self._error("IDEMPOTENCY_CONFLICT", terminal="1", command_uuid=command_uuid),)
            return tuple(existing["events"])
        if self._deadline_reached(int(fields["expires_uptime_ms"])):
            return (self._error("COMMAND_EXPIRED", terminal="1", command_uuid=command_uuid),)

        operation = fields["operation"]
        actuator_key = fields.get("actuator_key")
        if actuator_key is not None and actuator_key not in self.states:
            return (self._error("UNKNOWN_ACTUATOR", terminal="1", command_uuid=command_uuid),)
        if operation == "run_for" and int(fields["duration_ms"]) > self.max_on_ms[actuator_key]:
            return (self._error("SAFETY_LIMIT", terminal="1", command_uuid=command_uuid),)

        accepted = SimEvent("ACK", {"command_uuid": command_uuid, "stage": "accepted"})
        record = {
            "payload": payload,
            "events": [accepted],
            "active": False,
            "due_ms": None,
            "actuator_key": fields.get("actuator_key"),
        }
        self.records[command_uuid] = record
        self.execution_count += 1

        if operation == "all_off":
            events = [accepted]
            for other_uuid, other in self.records.items():
                if other_uuid != command_uuid and other["active"]:
                    other["active"] = False
                    other["events"].append(
                        self._error("PREEMPTED", terminal="1", command_uuid=other_uuid)
                    )
            for key in self.states:
                if self.states[key] != 0:
                    self.states[key] = 0
                    events.append(self._state(key, 0, command_uuid, "safe_state_applied"))
            events.append(self._completed(command_uuid, "safe_state_applied"))
            record["events"] = events
        elif operation == "set_state":
            key = fields["actuator_key"]
            self.states[key] = int(fields["state"])
            record["events"].append(self._state(key, self.states[key], command_uuid, "output_applied"))
            record["events"].append(self._completed(command_uuid, "output_applied"))
        else:
            key = fields["actuator_key"]
            self.states[key] = 1
            record["active"] = True
            record["due_ms"] = self.now_ms + int(fields["duration_ms"])
            record["events"].append(self._state(key, 1, command_uuid, "output_applied"))
        return tuple(record["events"])

    def advance(self, milliseconds: int) -> tuple[SimEvent, ...]:
        if milliseconds < 0:
            raise ValueError("time cannot move backwards")
        target = self.now_ms + milliseconds
        emitted: list[SimEvent] = []
        watchdog_at = None
        if self.last_heartbeat_ms is not None:
            watchdog_at = self.last_heartbeat_ms + self.watchdog_ms

        self.now_ms = target
        for command_uuid, record in self.records.items():
            if not record["active"]:
                continue
            due_ms = record["due_ms"]
            if watchdog_at is not None and watchdog_at <= target and watchdog_at < due_ms:
                key = record["actuator_key"]
                self.states[key] = 0
                record["active"] = False
                state = self._state(key, 0, command_uuid, "safe_state_applied")
                error = self._error("WATCHDOG_TIMEOUT", terminal="1", command_uuid=command_uuid)
                record["events"].extend([state, error])
                emitted.extend([state, error])
            elif due_ms <= target:
                key = record["actuator_key"]
                self.states[key] = 0
                record["active"] = False
                state = self._state(key, 0, command_uuid, "safe_state_applied")
                completed = self._completed(command_uuid, "safe_state_applied")
                record["events"].extend([state, completed])
                emitted.extend([state, completed])

        if watchdog_at is not None and watchdog_at <= target:
            for key in self.states:
                if self.states[key] != 0:
                    self.states[key] = 0
                    emitted.append(self._state(key, 0, None, "safe_state_applied"))
            self.edge_session = None
            self.last_heartbeat_ms = None
        return tuple(emitted)

    def _state(self, key: str, state: int, command_uuid: str | None, basis: str) -> SimEvent:
        fields = {
            "actuator_key": key,
            "basis": basis,
            "state": str(state),
            "uptime_ms": str(self.now_ms),
        }
        if command_uuid is not None:
            fields["command_uuid"] = command_uuid
        return SimEvent("STATE", fields)

    def _completed(self, command_uuid: str, basis: str) -> SimEvent:
        return SimEvent(
            "ACK",
            {
                "basis": basis,
                "command_uuid": command_uuid,
                "stage": "completed",
                "uptime_ms": str(self.now_ms),
            },
        )

    def _error(self, code: str, *, terminal: str, command_uuid: str | None = None) -> SimEvent:
        fields = {"code": code, "terminal": terminal, "uptime_ms": str(self.now_ms)}
        if command_uuid is not None:
            fields["command_uuid"] = command_uuid
        return SimEvent("ERROR", fields)

    def _deadline_reached(self, deadline_ms: int) -> bool:
        """Unsigned 32-bit wrap-safe comparison for horizons below 2^31 ms."""

        return ((self.now_ms - deadline_ms) & 0xFFFFFFFF) < 0x80000000
