"""Protocol-v1 Arduino peer for DEV simulation; never opens hardware."""

from __future__ import annotations

from ..serial.protocol_v1 import decode_frame, encode_frame
from .serial import FakeSerialTransport


SENSOR_UNITS = {
    "air_humidity": "percent",
    "air_temperature": "degC",
    "orp": "mV",
    "ph": "pH",
    "water_level": "cm",
    "water_temperature": "degC",
}
ACTUATORS = (
    "fan",
    "flora_bloom_pump",
    "flora_grow_pump",
    "flora_micro_pump",
    "led_lamp",
    "water_pump",
)


class SimulatedArduinoTransport(FakeSerialTransport):
    def __init__(self, *, fragment_size: int = 64):
        if fragment_size < 1:
            raise ValueError("fragment_size must be positive")
        super().__init__()
        self.fragment_size = fragment_size
        self.boot_id = "0123456789abcdef"
        self.edge_session: str | None = None
        self._seq = 0
        self._uptime_ms = 100

    async def send(self, wire: bytes) -> None:
        await super().send(wire)
        frame = decode_frame(wire)
        if frame.message_type == "HELLO":
            self.edge_session = frame.fields["edge_session"]
            await self._emit("READY", {
                "boot_id": self.boot_id, "capability_count": "12",
                "dedupe_capacity": "64", "dedupe_window_ms": "3600000",
                "device_id": "simulated_controller", "firmware": "1.0.0",
                "max_frame": "512", "version": "1", "watchdog_ms": "5000",
            })
            for key, unit in SENSOR_UNITS.items():
                await self._emit("CAPABILITY", {
                    "key": key, "kind": "sensor", "unit": unit, "min_period_ms": "1000",
                })
            for key in ACTUATORS:
                await self._emit("CAPABILITY", {
                    "key": key, "kind": "actuator", "feedback": "output",
                    "operations": "run_for,set_state", "safe_state": "0",
                    "max_on_ms": "60000",
                })
            await self._emit("CAPS_END", {"count": "12"})
        elif frame.message_type == "SESSION":
            await self._heartbeat()
        elif frame.message_type == "HEARTBEAT" and frame.fields["role"] == "edge":
            self._uptime_ms = (self._uptime_ms + 1000) & 0xFFFFFFFF
            await self._heartbeat()

    async def _heartbeat(self) -> None:
        await self._emit("HEARTBEAT", {
            "boot_id": self.boot_id, "edge_session": self.edge_session or "",
            "role": "arduino", "safety": "armed", "uptime_ms": str(self._uptime_ms),
        })

    async def _emit(self, message_type: str, fields: dict[str, str]) -> None:
        self._seq = (self._seq + 1) & 0xFFFFFFFF
        wire = encode_frame(message_type, self._seq, fields)
        for start in range(0, len(wire), self.fragment_size):
            await self.inject(wire[start:start + self.fragment_size])
