from pathlib import Path
from copy import deepcopy
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec, decode_frame, encode_frame
from hydrobox_edge.adapters.simulation import FakeClock, FakeSerialTransport
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.command_coordinator import CommandCoordinator
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.application.smart_rule_runner import SmartRuleRunner
from hydrobox_edge.domain.commands import CommandOperation, PhysicalCommand
from hydrobox_edge.domain.errors import CommandAuthorityBlocked, CommandHandoffBlocked, StoreError
from hydrobox_edge.domain.local_command_registration import intent_hash, validate_registration
from hydrobox_edge.domain.sync_v1 import SyncContractError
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
            device_key="jetson_test",
            site_key="site_test",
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
        registration = record["payload"]["local_registration"]
        validate_registration(registration, expected_device_key="jetson_test")
        self.assertEqual(registration["actor"], {
            "kind": "smart_rule", "rule_uuid": definition["rule_uuid"],
            "rule_version": 1, "evidence_key": intent["evidence_key"],
        })
        self.assertEqual(registration["admitted_at"], self._now_text())
        self.assertEqual(registration["physical_session"], {
            "boot_id": BOOT_ID, "edge_session": EDGE_SESSION, "uptime_ms": 100,
        })
        self.assertEqual(record["payload"]["local_intent_hash"], intent_hash(registration))
        self.assertEqual(record["payload"]["local_site_key"], "site_test")
        self.assertIsNone(
            self.store.active_external_hold("fan", now=self._now_text())
        )

    async def test_authority_suppression_does_not_record_unsent_intent_or_stop_other_actuators(self):
        self.install(rule(), rule('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
                                 actuator_key='water_pump', actuator_type='water_pump'))
        self.telemetry(35.0)
        submit = self.coordinator.submit

        async def intervene(command, **kwargs):
            if command.actuator_key == 'fan':
                raise CommandAuthorityBlocked('synthetic local authority')
            return await submit(command, **kwargs)

        with patch.object(self.coordinator, 'submit', side_effect=intervene):
            result = await self.runner.tick()
        self.assertEqual((result.dispatched, result.suppressed), (1, 1))
        self.assertIsNone(self.store.smart_rule_intent('fan'))
        self.assertIsNotNone(self.store.smart_rule_intent('water_pump'))
        self.assertEqual([decode_frame(w).fields['actuator_key'] for w in self.serial.sent], ['water_pump'])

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

    async def test_external_hold_also_blocks_pending_rule_redispatch_after_restart(self):
        self.install(rule())
        self.telemetry(35.0)
        await self.runner.tick()
        rule_uuid = decode_frame(self.serial.sent[-1]).fields["command_uuid"]
        original = self.store.command_record(rule_uuid)
        await self.coordinator.submit(
            PhysicalCommand(
                "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                CommandOperation.SET_STATE, actuator_key="fan", state=0,
            ), ttl_ms=10_000,
        )
        sent_before = len(self.serial.sent)
        self.store.close()
        self.store.open()
        self.clock.advance_ms(800)
        self.heartbeat()

        results = await self.coordinator.recover_pending()

        recovered = next(item for item in results if item.command_uuid == rule_uuid)
        self.assertFalse(recovered.sent)
        self.assertEqual(self.store.command_attempt_count(rule_uuid), 1)
        self.assertEqual(self.store.command_record(rule_uuid), original)
        retried = [decode_frame(wire) for wire in self.serial.sent[sent_before:]]
        self.assertTrue(retried)  # The external OFF still advances normally.
        self.assertTrue(all(frame.fields["command_uuid"] != rule_uuid for frame in retried))
        self.assertTrue(all(frame.fields["state"] == "0" for frame in retried))

        # Once the rule TTL elapsed, uncertainty is queried, not hidden by the hold.
        self.clock.advance_ms(5_000)
        self.heartbeat()
        sent_before = len(self.serial.sent)
        await self.coordinator.recover_pending()
        rule_frames = [
            decode_frame(wire) for wire in self.serial.sent[sent_before:]
            if decode_frame(wire).fields.get("command_uuid") == rule_uuid
        ]
        self.assertEqual([frame.message_type for frame in rule_frames], ["QUERY"])
        self.assertEqual(self.store.command_record(rule_uuid)["status"], "received")

    async def test_external_hold_is_scoped_to_its_actuator_during_rule_recovery(self):
        self.install(rule())
        self.telemetry(35.0)
        await self.runner.tick()
        rule_uuid = decode_frame(self.serial.sent[-1]).fields["command_uuid"]
        self.store.record_external_hold(
            "water_pump", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            hold_until="2026-01-01T00:05:00.000Z", updated_at=self._now_text(),
        )
        self.clock.advance_ms(800)
        self.heartbeat()

        results = await self.coordinator.recover_pending()

        self.assertTrue(next(item for item in results if item.command_uuid == rule_uuid).sent)
        self.assertEqual(self.store.command_attempt_count(rule_uuid), 2)

    async def test_rule_recovery_cannot_bypass_an_unreadable_authority_hold(self):
        self.install(rule())
        self.telemetry(35.0)
        await self.runner.tick()
        rule_uuid = decode_frame(self.serial.sent[-1]).fields["command_uuid"]
        sent_before = len(self.serial.sent)
        self.clock.advance_ms(800)
        self.heartbeat()

        with patch.object(self.store, "active_external_hold", side_effect=StoreError("unavailable")):
            with self.assertRaises(StoreError):
                await self.coordinator.recover_pending()

        self.assertEqual(len(self.serial.sent), sent_before)
        self.assertEqual(self.store.command_attempt_count(rule_uuid), 1)
        self.assertEqual(self.store.command_record(rule_uuid)["status"], "received")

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

    def local_command(self):
        return PhysicalCommand(
            "22222222-2222-4222-8222-222222222222", CommandOperation.SET_STATE,
            actuator_key="fan", state=1,
        )

    def actor(self):
        return {
            "kind": "smart_rule", "rule_uuid": rule()["rule_uuid"],
            "rule_version": 1, "evidence_key": "telemetry:0123456789abcdef:0:0",
        }

    async def admit(self, *, actor=None):
        return await self.coordinator.submit(
            self.local_command(), ttl_ms=5_000, origin="smart_rule",
            local_actor=self.actor() if actor is None else actor,
        )

    async def test_provenance_committed_for_other_reader_before_first_io(self):
        send = self.serial.send

        async def inspect_then_send(wire):
            observer = SQLiteEventStore(Path(self.temp_dir.name) / "edge.sqlite3")
            observer.open()
            try:
                record = observer.command_record(self.local_command().command_uuid)
                registration = record["payload"]["local_registration"]
                self.assertEqual(registration["actor"], self.actor())
                self.assertEqual(record["status"], "received")
                self.assertIsNone(record["result"])
                self.assertEqual(record["payload"]["local_intent_hash"], intent_hash(registration))
            finally:
                observer.close()
            await send(wire)

        with patch.object(self.serial, "send", side_effect=inspect_then_send):
            await self.admit()
        self.assertEqual(len(self.serial.sent), 1)

    async def test_admission_failure_rolls_back_command_and_actor_without_io(self):
        register = self.store.register_command

        def fail_after_insert(*args, **kwargs):
            register(*args, **kwargs)
            raise StoreError("injected admission failure")

        with patch.object(self.store, "register_command", side_effect=fail_after_insert):
            with self.assertRaises(StoreError):
                await self.admit()
        self.assertIsNone(self.store.command_record(self.local_command().command_uuid))
        self.assertEqual(self.serial.sent, [])

    async def test_commit_failure_rolls_back_before_any_io(self):
        execute = self.store._execute

        def fail_commit(statement, *args, **kwargs):
            if statement == "COMMIT":
                raise StoreError("injected commit failure")
            return execute(statement, *args, **kwargs)

        with patch.object(self.store, "_execute", side_effect=fail_commit):
            with self.assertRaises(StoreError):
                await self.admit()
        self.assertIsNone(self.store.command_record(self.local_command().command_uuid))
        self.assertEqual(self.serial.sent, [])

    async def test_lost_physical_send_preserves_original_facts_on_retry(self):
        with patch.object(self.serial, "send", side_effect=OSError("uncertain write")):
            with self.assertRaises(OSError):
                await self.admit()
        original = self.store.command_record(self.local_command().command_uuid)["payload"]
        self.clock.advance_ms(800)
        await self.admit()
        self.assertEqual(
            self.store.command_record(self.local_command().command_uuid)["payload"], original
        )
        self.assertEqual(len(self.serial.sent), 1)

    async def test_actor_cannot_be_changed_or_removed_on_retry(self):
        await self.admit()
        original = self.store.command_record(self.local_command().command_uuid)
        for actor in ({**self.actor(), "rule_version": 2},
                      {**self.actor(), "evidence_key": "other-evidence"}, None):
            with self.subTest(actor=actor), self.assertRaises(CommandHandoffBlocked):
                await self.coordinator.submit(
                    self.local_command(), ttl_ms=5_000, origin="smart_rule", local_actor=actor
                )
        self.assertEqual(self.store.command_record(self.local_command().command_uuid), original)
        self.assertEqual(len(self.serial.sent), 1)

    async def test_retry_actor_is_validated_without_numeric_coercion(self):
        await self.admit()
        for version in (True, 1.0, "1"):
            with self.subTest(version=version), self.assertRaises(SyncContractError):
                await self.admit(actor={**self.actor(), "rule_version": version})
        self.assertEqual(len(self.serial.sent), 1)

    async def test_invalid_actor_or_unsupported_local_operation_never_reaches_io(self):
        bad_actors = [
            {**self.actor(), "rule_version": True}, {**self.actor(), "extra": "forbidden"},
            {**self.actor(), "evidence_key": "bad\n"},
        ]
        for actor in bad_actors:
            with self.subTest(actor=actor), self.assertRaises(SyncContractError):
                await self.admit(actor=actor)
        with self.assertRaises(SyncContractError):
            await self.coordinator.submit(
                self.local_command(), ttl_ms=5_000, origin="smart_rule"
            )
        self.session.capabilities["fan"]["operations"] = "set_state,run_for"
        with self.assertRaises(SyncContractError):
            await self.coordinator.submit(
                PhysicalCommand(self.local_command().command_uuid, CommandOperation.RUN_FOR,
                                actuator_key="fan", duration_ms=100),
                ttl_ms=5_000, origin="smart_rule", local_actor=self.actor(),
            )
        self.assertEqual(self.serial.sent, [])
        self.assertIsNone(self.store.command_record(self.local_command().command_uuid))

    async def test_no_recovery_write_or_relabelling_external_command(self):
        with self.assertRaises(CommandHandoffBlocked):
            await self.admit(actor={
                "kind": "local_recovery", "principal_uuid": rule()["rule_uuid"],
                "generation": EDGE_SESSION,
            })
        with self.assertRaises(CommandHandoffBlocked):
            await self.coordinator.submit(
                self.local_command(), ttl_ms=5_000, local_actor=self.actor()
            )
        await self.coordinator.submit(self.local_command(), ttl_ms=5_000)
        record = self.store.command_record(self.local_command().command_uuid)
        self.assertNotIn("local_registration", record["payload"])
        with self.assertRaises(CommandHandoffBlocked):
            await self.admit()
        self.assertEqual(len(self.serial.sent), 1)

    async def test_device_identity_cannot_be_rebound_on_retry(self):
        await self.admit()
        other = CommandCoordinator(
            serial=self.serial, store=self.store, session=self.session,
            device_key="other_jetson", site_key="site_test",
        )
        with self.assertRaises(CommandHandoffBlocked):
            await other.submit(self.local_command(), ttl_ms=5_000, origin="smart_rule",
                               local_actor=self.actor())
        self.assertEqual(len(self.serial.sent), 1)

    async def test_site_identity_cannot_retarget_original_history(self):
        await self.admit()
        other = CommandCoordinator(
            serial=self.serial, store=self.store, session=self.session,
            device_key="jetson_test", site_key="other_site",
        )
        with self.assertRaises(CommandHandoffBlocked):
            await other.submit(self.local_command(), ttl_ms=5_000, origin="smart_rule",
                               local_actor=self.actor())
        self.assertEqual(len(self.serial.sent), 1)

    async def test_missing_device_identity_blocks_local_admission_only(self):
        other = CommandCoordinator(serial=self.serial, store=self.store, session=self.session,
                                   site_key="site_test")
        with self.assertRaises(SyncContractError):
            await other.submit(self.local_command(), ttl_ms=5_000, origin="smart_rule",
                               local_actor=self.actor())
        self.assertEqual(self.serial.sent, [])
        await other.submit(self.local_command(), ttl_ms=5_000)
        self.assertEqual(len(self.serial.sent), 1)

    async def test_missing_site_identity_never_admits_local_command(self):
        other = CommandCoordinator(serial=self.serial, store=self.store, session=self.session,
                                   device_key="jetson_test")
        with self.assertRaises(SyncContractError):
            await other.submit(self.local_command(), ttl_ms=5_000, origin="smart_rule",
                               local_actor=self.actor())
        self.assertEqual(self.serial.sent, [])
        self.assertIsNone(self.store.command_record(self.local_command().command_uuid))

    async def test_existing_inbox_rejects_rewriting_or_removing_original_actor(self):
        await self.admit()
        original = self.store.command_record(self.local_command().command_uuid)["payload"]
        altered = deepcopy(original)
        altered["local_registration"]["actor"]["rule_version"] = 2
        altered["local_intent_hash"] = intent_hash(altered["local_registration"])
        removed = deepcopy(original)
        del removed["local_registration"]
        for payload in (altered, removed):
            with self.subTest(payload=payload), self.store.transaction(), self.assertRaisesRegex(StoreError, "idempotency conflict"):
                self.store.register_command(self.local_command().command_uuid, payload,
                                            origin="smart_rule", actuator_key="fan")
        self.assertEqual(self.store.command_record(self.local_command().command_uuid)["payload"],
                         original)

    async def test_restart_recovers_same_session_without_retiming_or_actor_lookup(self):
        await self.admit()
        original = self.store.command_record(self.local_command().command_uuid)["payload"]
        self.store.close()
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.clock.advance_ms(800)
        await self.coordinator.recover_pending()
        self.assertEqual(len(self.serial.sent), 2)
        self.assertEqual(decode_frame(self.serial.sent[0]).fields,
                         decode_frame(self.serial.sent[1]).fields)
        self.assertEqual(self.store.command_record(self.local_command().command_uuid)["payload"],
                         original)
        # Returned mappings cannot mutate the durable original.
        original["local_registration"]["actor"]["rule_version"] = 99
        self.assertEqual(self.store.command_record(self.local_command().command_uuid)
                         ["payload"]["local_registration"]["actor"]["rule_version"], 1)

    async def test_new_physical_session_does_not_replay_or_rewrite_provenance(self):
        await self.admit()
        original = self.store.command_record(self.local_command().command_uuid)["payload"]
        self.session.edge_session = "99999999-9999-4999-8999-999999999999"
        results = await self.coordinator.recover_pending()
        self.assertFalse(results[0].sent)
        self.assertEqual(len(self.serial.sent), 1)
        self.assertEqual(self.store.command_record(self.local_command().command_uuid)["payload"],
                         original)

    async def test_existing_v7_record_is_not_backfilled_or_reinterpreted(self):
        await self.admit()
        original = self.store.command_record(self.local_command().command_uuid)["payload"]
        old = deepcopy(original)
        del old["local_registration"]
        del old["local_intent_hash"]
        del old["local_site_key"]
        old_uuid = "33333333-3333-4333-8333-333333333333"
        old["request"]["command_uuid"] = old_uuid
        old["wire_fields"]["command_uuid"] = old_uuid
        self.store.register_command(old_uuid, old, origin="smart_rule", actuator_key="fan")
        self.store.close()
        self.store.open()
        with self.assertRaises(CommandHandoffBlocked):
            await self.coordinator.submit(
                PhysicalCommand(old_uuid, CommandOperation.SET_STATE, actuator_key="fan", state=1),
                ttl_ms=5_000, origin="smart_rule", local_actor=self.actor(),
            )
        self.assertEqual(self.store.command_record(old_uuid)["payload"], old)
        await self.coordinator.recover_pending()
        self.assertEqual(self.store.command_record(old_uuid)["payload"], old)

    async def test_terminal_evidence_cannot_rewrite_or_resend_original_facts(self):
        await self.admit()
        original = self.store.command_record(self.local_command().command_uuid)["payload"]
        self.store.transition_command(self.local_command().command_uuid, "completed", {"test": True})
        self.clock.advance_ms(800)
        result = await self.admit()
        self.assertFalse(result.sent)
        self.assertEqual(result.status, "completed")
        self.assertEqual(len(self.serial.sent), 1)
        self.assertEqual(self.store.command_record(self.local_command().command_uuid)["payload"],
                         original)


if __name__ == "__main__":
    unittest.main()
