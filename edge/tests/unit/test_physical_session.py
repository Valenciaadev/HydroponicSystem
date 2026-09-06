import unittest

from hydrobox_edge.adapters.serial.protocol_v1 import (
    ProtocolV1Codec,
    decode_frame,
    encode_frame,
)
from hydrobox_edge.application.physical_session import PhysicalSession, SessionPhase
from hydrobox_edge.domain.errors import ProtocolViolation, TransientAdapterError
from hydrobox_edge.adapters.simulation.clock import FakeClock


EDGE_SESSION = "11111111-1111-4111-8111-111111111111"
BOOT_ID = "0123456789abcdef"
CODEC = ProtocolV1Codec()


def next_session_id() -> str:
    return "66666666-6666-4666-8666-666666666666"


def ready_fields(count: int = 2) -> dict[str, str]:
    return {
        "boot_id": BOOT_ID,
        "capability_count": str(count),
        "dedupe_capacity": "64",
        "dedupe_window_ms": "3600000",
        "device_id": "hydrobox_controller",
        "firmware": "1.0.0",
        "max_frame": "512",
        "version": "1",
        "watchdog_ms": "5000",
    }


def activate_session(session: PhysicalSession) -> None:
    session.start()
    session.receive_handshake(decode_frame(encode_frame("READY", 1, ready_fields())))
    session.receive_handshake(
        decode_frame(
            encode_frame(
                "CAPABILITY",
                2,
                {"key": "water_level", "kind": "sensor", "min_period_ms": "1000", "unit": "cm"},
            )
        )
    )
    session.receive_handshake(
        decode_frame(
            encode_frame(
                "CAPABILITY",
                3,
                {
                    "feedback": "output",
                    "key": "water_pump",
                    "kind": "actuator",
                    "max_on_ms": "60000",
                    "operations": "run_for,set_state",
                    "safe_state": "0",
                },
            )
        )
    )
    activation = session.receive_handshake(decode_frame(encode_frame("CAPS_END", 4, {"count": "2"})))
    assert activation is not None
    self_frame = decode_frame(activation)
    assert self_frame.message_type == "SESSION"
    session.confirm_activation_sent()


class PhysicalSessionTests(unittest.TestCase):
    def test_handshake_requires_exact_capability_count_and_explicit_activation_send(self) -> None:
        session = PhysicalSession(
            EDGE_SESSION, clock=FakeClock(), codec=CODEC,
            session_id_factory=next_session_id,
            required_capability_keys=frozenset({"water_level"}),
        )
        hello = decode_frame(session.start())
        self.assertEqual(hello.message_type, "HELLO")
        self.assertEqual(session.phase, SessionPhase.AWAIT_READY)

        session.receive_handshake(decode_frame(encode_frame("READY", 1, ready_fields(count=1))))
        session.receive_handshake(
            decode_frame(
                encode_frame(
                    "CAPABILITY",
                    2,
                    {"key": "water_level", "kind": "sensor", "min_period_ms": "1000", "unit": "cm"},
                )
            )
        )
        activation = session.receive_handshake(decode_frame(encode_frame("CAPS_END", 3, {"count": "1"})))
        self.assertEqual(session.phase, SessionPhase.AWAIT_ACTIVATION)
        self.assertEqual(decode_frame(activation).fields["boot_id"], BOOT_ID)
        with self.assertRaises(TransientAdapterError):
            session.command_envelope(1000)
        session.confirm_activation_sent()
        self.assertEqual(session.phase, SessionPhase.ACTIVE)

    def test_capability_mismatch_and_duplicates_fail(self) -> None:
        session = PhysicalSession(
            EDGE_SESSION, clock=FakeClock(), codec=CODEC,
            session_id_factory=next_session_id,
            required_capability_keys=frozenset({"water_level", "water_pump"}),
        )
        session.start()
        session.receive_handshake(decode_frame(encode_frame("READY", 1, ready_fields(count=2))))
        capability = decode_frame(
            encode_frame(
                "CAPABILITY",
                2,
                {"key": "water_level", "kind": "sensor", "min_period_ms": "1000", "unit": "cm"},
            )
        )
        session.receive_handshake(capability)
        with self.assertRaises(ProtocolViolation):
            session.receive_handshake(capability)

        session = PhysicalSession(
            EDGE_SESSION, clock=FakeClock(), codec=CODEC,
            session_id_factory=next_session_id,
            required_capability_keys=frozenset({"water_level", "water_pump"}),
        )
        session.start()
        session.receive_handshake(decode_frame(encode_frame("READY", 1, ready_fields(count=2))))
        session.receive_handshake(capability)
        with self.assertRaises(ProtocolViolation):
            session.receive_handshake(decode_frame(encode_frame("CAPS_END", 3, {"count": "1"})))

    def test_heartbeat_establishes_wrap_safe_command_deadline(self) -> None:
        session = PhysicalSession(
            EDGE_SESSION, clock=FakeClock(), codec=CODEC,
            session_id_factory=next_session_id,
            required_capability_keys=frozenset({"water_level", "water_pump"}),
        )
        activate_session(session)
        heartbeat = decode_frame(
            encode_frame(
                "HEARTBEAT",
                5,
                {
                    "boot_id": BOOT_ID,
                    "edge_session": EDGE_SESSION,
                    "role": "arduino",
                    "safety": "armed",
                    "uptime_ms": str(0xFFFFFFF0),
                },
            )
        )
        session.observe_heartbeat(heartbeat)
        self.assertEqual(session.command_envelope(200)["expires_uptime_ms"], "84")
        with self.assertRaises(ProtocolViolation):
            session.command_envelope(0x80000000)

    def test_stale_or_safe_heartbeat_blocks_commands_and_restart_changes_session(self) -> None:
        clock = FakeClock()
        session = PhysicalSession(
            EDGE_SESSION, clock=clock, codec=CODEC,
            session_id_factory=next_session_id,
            required_capability_keys=frozenset({"water_level", "water_pump"}),
        )
        activate_session(session)
        fields = {"boot_id": BOOT_ID, "edge_session": EDGE_SESSION, "role": "arduino",
                  "safety": "armed", "uptime_ms": "100"}
        session.observe_heartbeat(decode_frame(encode_frame("HEARTBEAT", 5, fields)))
        clock.advance_ms(100)
        self.assertEqual(session.command_envelope(500)["expires_uptime_ms"], "600")
        clock.advance_ms(4900)
        with self.assertRaises(TransientAdapterError):
            session.command_envelope(500)
        fields.update(safety="safe", uptime_ms="5200")
        session.observe_heartbeat(decode_frame(encode_frame("HEARTBEAT", 6, fields)))
        with self.assertRaises(TransientAdapterError):
            session.command_envelope(500)
        session.disconnect()
        session.start()
        self.assertNotEqual(session.edge_session, EDGE_SESSION)

    def test_uptime_regression_invalidates_session(self) -> None:
        session = PhysicalSession(
            EDGE_SESSION, clock=FakeClock(), codec=CODEC,
            session_id_factory=next_session_id,
            required_capability_keys=frozenset({"water_level", "water_pump"}),
        )
        activate_session(session)
        fields = {"boot_id": BOOT_ID, "edge_session": EDGE_SESSION, "role": "arduino",
                  "safety": "armed", "uptime_ms": "100"}
        session.observe_heartbeat(decode_frame(encode_frame("HEARTBEAT", 5, fields)))
        fields["uptime_ms"] = "99"
        with self.assertRaises(ProtocolViolation):
            session.observe_heartbeat(decode_frame(encode_frame("HEARTBEAT", 6, fields)))
        self.assertEqual(session.phase, SessionPhase.DISCONNECTED)


if __name__ == "__main__":
    unittest.main()
