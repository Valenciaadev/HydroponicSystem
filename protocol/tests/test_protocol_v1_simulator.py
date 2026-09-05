import unittest

from protocol.reference.firmware_simulator import FirmwareSimulator
from protocol.reference.hydrobox_protocol_v1 import ProtocolError, serialize_frame


EDGE_SESSION = "11111111-1111-4111-8111-111111111111"
COMMAND_UUID = "22222222-2222-4222-8222-222222222222"
BOOT_ID = "0123456789abcdef"


def command_fields(**overrides):
    fields = {
        "actuator_key": "flora_micro_pump",
        "boot_id": BOOT_ID,
        "command_uuid": COMMAND_UUID,
        "duration_ms": "3452",
        "edge_session": EDGE_SESSION,
        "expires_uptime_ms": "30000",
        "operation": "run_for",
    }
    fields.update(overrides)
    return fields


class ProtocolV1SimulatorTests(unittest.TestCase):
    def setUp(self):
        self.simulator = FirmwareSimulator(boot_id=BOOT_ID, watchdog_ms=5000)
        self.simulator.activate(EDGE_SESSION)

    def send(self, fields=None, seq=1):
        payload = fields or command_fields()
        return self.simulator.receive(serialize_frame("COMMAND", seq, payload))

    def test_lost_ack_retry_replays_without_reexecution(self):
        first = self.send()
        retry = self.send(seq=2)
        self.assertEqual(first, retry)
        self.assertEqual(1, self.simulator.execution_count)
        self.assertEqual(1, self.simulator.states["flora_micro_pump"])
        self.simulator.heartbeat(EDGE_SESSION, BOOT_ID)
        completed = self.simulator.advance(3452)
        self.assertEqual("completed", completed[-1].fields["stage"])
        replay = self.send(seq=3)
        self.assertEqual("completed", replay[-1].fields["stage"])
        self.assertEqual(1, self.simulator.execution_count)

    def test_accepted_command_still_replays_after_deadline(self):
        first = self.send(command_fields(expires_uptime_ms="100"))
        self.assertEqual("accepted", first[0].fields["stage"])
        self.simulator.heartbeat(EDGE_SESSION, BOOT_ID)
        self.simulator.advance(101)
        replay = self.send(command_fields(expires_uptime_ms="100"), seq=2)
        self.assertEqual(first, replay)
        self.assertEqual(1, self.simulator.execution_count)

    def test_same_uuid_with_different_payload_is_rejected(self):
        self.send()
        conflict = self.send(command_fields(duration_ms="4000"), seq=2)
        self.assertEqual("IDEMPOTENCY_CONFLICT", conflict[0].fields["code"])
        self.assertEqual(1, self.simulator.execution_count)

    def test_unknown_actuator_and_safety_limit_are_rejected(self):
        unknown = self.send(command_fields(actuator_key="legacy_b1"))
        self.assertEqual("UNKNOWN_ACTUATOR", unknown[0].fields["code"])
        oversized = self.send(
            command_fields(
                command_uuid="44444444-4444-4444-8444-444444444444",
                duration_ms="60001",
            ),
            seq=2,
        )
        self.assertEqual("SAFETY_LIMIT", oversized[0].fields["code"])
        self.assertEqual(0, self.simulator.execution_count)

    def test_expired_command_is_rejected_without_side_effect(self):
        self.simulator.now_ms = 40000
        self.simulator.activate(EDGE_SESSION)
        result = self.send()
        self.assertEqual("COMMAND_EXPIRED", result[0].fields["code"])
        self.assertEqual(0, self.simulator.execution_count)
        self.assertEqual(0, self.simulator.states["flora_micro_pump"])

    def test_expiry_comparison_is_uint32_wrap_safe(self):
        self.simulator.now_ms = 0xFFFFFFF0
        self.simulator.activate(EDGE_SESSION)
        accepted = self.send(command_fields(expires_uptime_ms="16"))
        self.assertEqual("accepted", accepted[0].fields["stage"])

        after_wrap = FirmwareSimulator(boot_id=BOOT_ID)
        after_wrap.now_ms = 32
        after_wrap.activate(EDGE_SESSION)
        expired_wire = serialize_frame(
            "COMMAND", 1, command_fields(expires_uptime_ms="16")
        )
        expired = after_wrap.receive(expired_wire)
        self.assertEqual("COMMAND_EXPIRED", expired[0].fields["code"])

    def test_reset_invalidates_old_session_and_keeps_safe_state(self):
        self.send()
        executions_before_reset = self.simulator.execution_count
        self.simulator.reset("fedcba9876543210")
        result = self.send(seq=2)
        self.assertEqual("SESSION_MISMATCH", result[0].fields["code"])
        self.assertEqual(0, self.simulator.states["flora_micro_pump"])
        self.assertEqual(executions_before_reset, self.simulator.execution_count)

    def test_watchdog_applies_safe_state_and_fails_active_command(self):
        self.send(command_fields(duration_ms="10000"))
        events = self.simulator.advance(5000)
        self.assertEqual(0, self.simulator.states["flora_micro_pump"])
        self.assertIn("WATCHDOG_TIMEOUT", [event.fields.get("code") for event in events])
        self.assertIsNone(self.simulator.edge_session)

    def test_all_off_preempts_active_command(self):
        self.send(command_fields(duration_ms="10000"))
        all_off = command_fields(
            command_uuid="33333333-3333-4333-8333-333333333333",
            operation="all_off",
        )
        all_off.pop("actuator_key")
        all_off.pop("duration_ms")
        events = self.send(all_off, seq=2)
        self.assertEqual("completed", events[-1].fields["stage"])
        self.assertEqual(0, self.simulator.states["flora_micro_pump"])
        original = self.simulator.records[COMMAND_UUID]["events"]
        self.assertIn("PREEMPTED", [event.fields.get("code") for event in original])

    def test_invalid_frame_has_no_side_effect(self):
        before = dict(self.simulator.states)
        wire = serialize_frame("COMMAND", 1, command_fields())
        corrupted = wire.replace(b"duration_ms=3452", b"duration_ms=9999")
        with self.assertRaisesRegex(ProtocolError, "BAD_CRC"):
            self.simulator.receive(corrupted)
        self.assertEqual(before, self.simulator.states)
        self.assertEqual(0, self.simulator.execution_count)


if __name__ == "__main__":
    unittest.main()
