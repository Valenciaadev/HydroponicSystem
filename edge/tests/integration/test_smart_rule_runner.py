from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec, decode_frame, encode_frame
from hydrobox_edge.adapters.simulation import FakeClock, FakeSerialTransport
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.command_coordinator import CommandCoordinator
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.application.smart_rule_runner import SmartRuleRunner
from tests.unit.test_physical_session import activate_session


EDGE_SESSION = "11111111-1111-4111-8111-111111111111"
BOOT_ID = "0123456789abcdef"


def rule(rule_uuid="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", **overrides):
    value = {
        "rule_uuid": rule_uuid,
        "version": 1,
        "sensor_key": "air_temperature",
        "direction": "above",
        "threshold": 30.0,
        "hysteresis": 2.0,
        "debounce_seconds": 0,
        "cooldown_seconds": 60,
        "freshness_seconds": 30,
        "priority": 50,
        "actuator_key": "fan",
        "actuator_type": "fan",
        "active_state": 1,
        "inactive_state": 0,
        "is_enabled": True,
    }
    value.update(overrides)
    return value


class SmartRuleRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.temp_dir.name) / "edge.sqlite3")
        self.store.open()
        self.clock = FakeClock()
        self.serial = FakeSerialTransport()
        await self.serial.connect()
        await self.serial.handshake()
        self.session = PhysicalSession(
            EDGE_SESSION,
            clock=self.clock,
            codec=ProtocolV1Codec(),
            session_id_factory=lambda: "66666666-6666-4666-8666-666666666666",
            required_capability_keys=frozenset({"water_level", "water_pump"}),
        )
        activate_session(self.session)
        self.session.capabilities["fan"] = {
            "key": "fan",
            "kind": "actuator",
            "operations": "set_state",
            "max_on_ms": "60000",
            "feedback": "output",
            "safe_state": "0",
        }
        self.session.observe_heartbeat(
            decode_frame(
                encode_frame(
                    "HEARTBEAT",
                    5,
                    {
                        "boot_id": BOOT_ID,
                        "edge_session": EDGE_SESSION,
                        "role": "arduino",
                        "safety": "armed",
                        "uptime_ms": "100",
                    },
                )
            )
        )
        self.coordinator = CommandCoordinator(
            serial=self.serial,
            store=self.store,
            session=self.session,
            maximum_ttl_ms=10_000,
        )
        self.runner = SmartRuleRunner(
            store=self.store,
            coordinator=self.coordinator,
            clock=self.clock,
        )
        self.batch_seq = 0

    async def asyncTearDown(self) -> None:
        await self.serial.close()
        self.store.close()
        self.temp_dir.cleanup()

    def install(self, *definitions) -> None:
        self.store.replace_smart_rules(
            list(definitions), updated_at=self._now_text()
        )

    def telemetry(self, value, *, status="ok", sensor_key="air_temperature") -> None:
        payload = {
            "boot_id": BOOT_ID,
            "edge_session": EDGE_SESSION,
            "batch_seq": self.batch_seq,
            "batch_size": 6,
            "index": 0,
            "sensor_key": sensor_key,
            "unit": "degC",
            "status": status,
            "uptime_ms": self.clock.monotonic_ms(),
        }
        if status == "ok":
            payload["value"] = value
        else:
            payload["error_code"] = "TEST"
        self.store.register_telemetry_sample(payload, self._now_text())
        self.batch_seq += 1

    def _now_text(self) -> str:
        return self.clock.now_utc().isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        )

    def heartbeat(self) -> None:
        self.session.observe_heartbeat(
            decode_frame(
                encode_frame(
                    "HEARTBEAT",
                    90,
                    {
                        "boot_id": BOOT_ID,
                        "edge_session": EDGE_SESSION,
                        "role": "arduino",
                        "safety": "armed",
                        "uptime_ms": str(100 + self.clock.monotonic_ms()),
                    },
                )
            )
        )

    async def test_dispatch_is_durable_idempotent_and_uses_smart_rule_origin(self) -> None:
        definition = rule()
        self.install(definition)
        self.telemetry(30.0)

        first = await self.runner.tick()
        second = await self.runner.tick()

        self.assertEqual((first.dispatched, second.dispatched), (1, 0))
        self.assertEqual(len(self.serial.sent), 1)
        frame = decode_frame(self.serial.sent[0])
        self.assertEqual(frame.fields["operation"], "set_state")
        self.assertEqual(frame.fields["state"], "1")
        intent = self.store.smart_rule_intent("fan")
        record = self.store.command_record(intent["command_uuid"])
        self.assertEqual(record["origin"], "smart_rule")
        self.assertEqual(record["actuator_key"], "fan")
        self.assertIsNone(
            self.store.active_external_hold("fan", now=self._now_text())
        )

    async def test_debounce_is_continuous_and_incomplete_state_does_not_survive_restart(self) -> None:
        definition = rule(debounce_seconds=5)
        self.install(definition)
        self.telemetry(31.0)
        self.assertEqual((await self.runner.tick()).dispatched, 0)
        self.clock.advance_ms(4_999)
        self.assertEqual((await self.runner.tick()).dispatched, 0)

        restarted = SmartRuleRunner(
            store=self.store, coordinator=self.coordinator, clock=self.clock
        )
        self.clock.advance_ms(1)
        self.assertEqual((await restarted.tick()).dispatched, 0)
        self.clock.advance_ms(5_000)
        self.heartbeat()
        self.assertEqual((await restarted.tick()).dispatched, 1)

    async def test_external_hold_survives_time_and_then_releases(self) -> None:
        self.install(rule())
        self.telemetry(35.0)
        self.store.record_external_hold(
            "fan",
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            hold_until="2026-01-01T00:00:02.000Z",
            updated_at=self._now_text(),
        )
        held = await self.runner.tick()
        self.assertEqual((held.dispatched, held.suppressed), (0, 1))
        self.clock.advance_ms(2_000)
        self.telemetry(35.0)
        self.assertEqual((await self.runner.tick()).dispatched, 1)

    async def test_conflict_prefers_priority_then_off_then_uuid(self) -> None:
        low_priority_on = rule(priority=10)
        high_priority_off = rule(
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            priority=20,
            active_state=0,
            inactive_state=1,
        )
        self.install(low_priority_on, high_priority_off)
        self.telemetry(35.0)
        result = await self.runner.tick()
        self.assertEqual(result.dispatched, 1)
        self.assertEqual(decode_frame(self.serial.sent[-1]).fields["state"], "0")

        # Equal priority chooses literal OFF before lexical UUID.
        self.store.close()
        self.store.open()
        equal_off = {**high_priority_off, "priority": 10, "version": 2}
        self.install(low_priority_on, equal_off)
        self.telemetry(35.0)
        await self.runner.tick()
        self.assertEqual(self.store.smart_rule_intent("fan")["target_state"], 0)

    async def test_cooldown_blocks_reactivation_but_never_off(self) -> None:
        self.install(rule(cooldown_seconds=60))
        self.telemetry(35.0)
        self.assertEqual((await self.runner.tick()).dispatched, 1)

        self.clock.advance_ms(1_000)
        self.telemetry(27.0)
        self.assertEqual((await self.runner.tick()).dispatched, 1)
        self.assertEqual(decode_frame(self.serial.sent[-1]).fields["state"], "0")

        self.clock.advance_ms(1_000)
        self.telemetry(35.0)
        result = await self.runner.tick()
        self.assertEqual(result.dispatched, 0)
        self.assertGreaterEqual(result.suppressed, 1)


if __name__ == "__main__":
    unittest.main()
