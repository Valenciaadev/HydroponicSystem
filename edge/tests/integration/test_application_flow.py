from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.serial.protocol_v1 import (
    ProtocolV1Codec,
    decode_frame,
    encode_frame,
)
from hydrobox_edge.adapters.simulation import FakeCentralApi, FakeSerialTransport
from hydrobox_edge.adapters.simulation.clock import FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.command_coordinator import CommandCoordinator
from hydrobox_edge.application.event_router import PhysicalEventRouter
from hydrobox_edge.application.physical_session import PhysicalSession, SessionPhase
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain.commands import CommandOperation, PhysicalCommand
from hydrobox_edge.domain.errors import ProtocolViolation, StoreError, TransientAdapterError
from tests.unit.test_physical_session import activate_session


EDGE_SESSION = "11111111-1111-4111-8111-111111111111"
BOOT_ID = "0123456789abcdef"
COMMAND_UUID = "22222222-2222-4222-8222-222222222222"


class ApplicationFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.temp_dir.name) / "edge.sqlite3")
        self.store.open()
        self.serial = FakeSerialTransport()
        await self.serial.connect()
        await self.serial.handshake()
        self.clock = FakeClock()
        self.session = PhysicalSession(
            EDGE_SESSION, clock=self.clock, codec=ProtocolV1Codec(),
            session_id_factory=lambda: "66666666-6666-4666-8666-666666666666",
            required_capability_keys=frozenset({"water_level", "water_pump"}),
        )
        activate_session(self.session)
        self.session.capabilities["water_temperature"] = {
            "key": "water_temperature", "kind": "sensor", "unit": "degC", "min_period_ms": "1000",
        }
        # Explicit simulated actuator advertisements for coordinator tests.
        for key in ("fan", "flora_micro_pump"):
            self.session.capabilities[key] = {
                "key": key, "kind": "actuator", "operations": "run_for,set_state",
                "max_on_ms": "60000", "feedback": "output", "safe_state": "0",
            }
        self.session.observe_heartbeat(decode_frame(encode_frame("HEARTBEAT", 5, {
            "boot_id": BOOT_ID, "edge_session": EDGE_SESSION, "role": "arduino",
            "safety": "armed", "uptime_ms": "100",
        })))
        self.coordinator = CommandCoordinator(
            serial=self.serial, store=self.store, session=self.session, maximum_ttl_ms=10_000
        )
        self.router = PhysicalEventRouter(store=self.store, session=self.session)

    async def asyncTearDown(self) -> None:
        await self.serial.close()
        self.store.close()
        self.temp_dir.cleanup()

    async def test_incomplete_handshake_defers_new_command_before_capability_validation(self):
        command = PhysicalCommand(
            COMMAND_UUID, CommandOperation.SET_STATE, actuator_key="water_pump", state=1
        )
        self.session.start()
        for phase in (SessionPhase.DISCONNECTED, SessionPhase.AWAIT_READY,
                      SessionPhase.AWAIT_CAPABILITIES, SessionPhase.AWAIT_ACTIVATION):
            self.session.phase = phase
            with self.subTest(phase=phase), self.assertRaises(TransientAdapterError):
                await self.coordinator.submit(command, ttl_ms=500)
            self.assertIsNone(self.store.command_record(COMMAND_UUID))
            self.assertEqual(self.serial.sent, [])
        activate_session(self.session)
        self.session.observe_heartbeat(decode_frame(encode_frame("HEARTBEAT", 5, {
            "boot_id": BOOT_ID, "edge_session": self.session.edge_session, "role": "arduino",
            "safety": "armed", "uptime_ms": "100",
        })))
        result = await self.coordinator.submit(command, ttl_ms=500)
        self.assertTrue(result.sent)
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "received")

    async def test_sent_is_not_ack_and_retry_reuses_the_persisted_envelope(self) -> None:
        command = PhysicalCommand(
            COMMAND_UUID,
            CommandOperation.RUN_FOR,
            actuator_key="flora_micro_pump",
            duration_ms=3452,
        )
        first = await self.coordinator.submit(command, ttl_ms=2000)
        self.assertTrue(first.sent)
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "received")
        first_frame = decode_frame(self.serial.sent[-1])
        self.assertEqual(first_frame.fields["expires_uptime_ms"], "2000")

        self.session.last_uptime_ms = 900
        retry = await self.coordinator.submit(command, ttl_ms=2000)
        self.assertTrue(retry.sent)
        retry_frame = decode_frame(self.serial.sent[-1])
        self.assertEqual(retry_frame.fields, first_frame.fields)
        self.assertNotEqual(retry_frame.seq, first_frame.seq)
        with self.assertRaises(StoreError):
            await self.coordinator.submit(command, ttl_ms=2001)

    async def test_ack_stages_are_durable_and_completed_is_idempotent(self) -> None:
        command = PhysicalCommand(
            COMMAND_UUID, CommandOperation.SET_STATE, actuator_key="fan", state=1
        )
        await self.coordinator.submit(command, ttl_ms=500)
        accepted = encode_frame(
            "ACK",
            10,
            {
                "boot_id": BOOT_ID,
                "command_uuid": COMMAND_UUID,
                "edge_session": EDGE_SESSION,
                "stage": "accepted",
                "uptime_ms": "120",
            },
        )
        completed = encode_frame(
            "ACK",
            11,
            {
                "basis": "output_applied",
                "boot_id": BOOT_ID,
                "command_uuid": COMMAND_UUID,
                "edge_session": EDGE_SESSION,
                "stage": "completed",
                "uptime_ms": "121",
            },
        )
        self.router.handle(accepted)
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "accepted")
        self.router.handle(completed)
        self.router.handle(completed)
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "completed")
        self.assertEqual(
            [item["topic"] for item in self.store.pending_outbox(10)],
            ["command_accepted", "command_result"],
        )

        replay = await self.coordinator.submit(command, ttl_ms=500)
        self.assertFalse(replay.sent)
        self.assertEqual(replay.status, "completed")

    async def test_telemetry_preserves_zero_and_missing_as_distinct_events(self) -> None:
        zero = encode_frame(
            "TELEMETRY",
            20,
            {
                "batch_seq": "7",
                "batch_size": "6",
                "boot_id": BOOT_ID,
                "edge_session": EDGE_SESSION,
                "index": "0",
                "sensor_key": "water_level",
                "status": "ok",
                "unit": "cm",
                "uptime_ms": "200",
                "value": "0",
            },
        )
        missing = encode_frame(
            "TELEMETRY",
            21,
            {
                "batch_seq": "7",
                "batch_size": "6",
                "boot_id": BOOT_ID,
                "edge_session": EDGE_SESSION,
                "error_code": "TIMEOUT",
                "index": "1",
                "sensor_key": "water_temperature",
                "status": "missing",
                "unit": "degC",
                "uptime_ms": "200",
            },
        )
        self.router.handle(zero)
        self.router.handle(missing)
        payloads = [item["payload"] for item in self.store.pending_outbox(10)]
        self.assertEqual(payloads[0]["value"], 0.0)
        self.assertNotIn("value", payloads[1])
        self.assertEqual(payloads[1]["error_code"], "TIMEOUT")

    async def test_wrong_session_and_failed_send_have_no_false_ack(self) -> None:
        command = PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF)
        self.serial.fail_next_send = TransientAdapterError("injected")
        with self.assertRaises(TransientAdapterError):
            await self.coordinator.submit(command, ttl_ms=500)
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "received")

        self.session.edge_session = "44444444-4444-4444-8444-444444444444"
        sent_before = len(self.serial.sent)
        with self.assertRaisesRegex(StoreError, "across physical sessions"):
            await self.coordinator.submit(command, ttl_ms=500)
        self.assertEqual(len(self.serial.sent), sent_before)
        self.session.edge_session = EDGE_SESSION

        wrong = encode_frame(
            "ACK",
            30,
            {
                "boot_id": BOOT_ID,
                "command_uuid": COMMAND_UUID,
                "edge_session": "33333333-3333-4333-8333-333333333333",
                "stage": "accepted",
                "uptime_ms": "300",
            },
        )
        with self.assertRaises(ProtocolViolation):
            self.router.handle(wrong)
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "received")

    async def test_local_expiry_after_send_queries_without_inventing_outcome(self) -> None:
        command = PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF)
        await self.coordinator.submit(command, ttl_ms=500)
        sent_before = len(self.serial.sent)
        self.session.last_uptime_ms = 600

        result = await self.coordinator.submit(command, ttl_ms=500)

        self.assertFalse(result.sent)
        self.assertEqual(result.status, "received")
        self.assertEqual(len(self.serial.sent), sent_before + 1)
        self.assertEqual(decode_frame(self.serial.sent[-1]).message_type, "QUERY")
        record = self.store.command_record(COMMAND_UUID)
        self.assertEqual(record["status"], "received")
        self.assertIsNone(record["result"])
        self.assertEqual(list(self.store.pending_outbox(10)), [])

    def ack(self, stage: str, **overrides: str) -> bytes:
        fields = {"boot_id": BOOT_ID, "edge_session": EDGE_SESSION,
                  "command_uuid": COMMAND_UUID, "stage": stage, "uptime_ms": "120"}
        if stage == "completed":
            fields["basis"] = "output_applied"
        fields.update(overrides)
        return encode_frame("ACK", 40, fields)

    async def test_lost_accepted_and_late_accepted_preserve_real_completion(self) -> None:
        command = PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF)
        await self.coordinator.submit(command, ttl_ms=500)
        self.router.handle(self.ack("completed"))
        self.router.handle(self.ack("accepted"))
        self.router.handle(self.ack("completed"))
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "completed")
        self.assertEqual(len(list(self.store.pending_outbox(10))), 1)
        self.session.disconnect()
        self.store.close()
        self.store.open()
        result = await self.coordinator.submit(command, ttl_ms=500)
        self.assertEqual(result.status, "completed")
        self.assertFalse(result.sent)

    async def test_current_session_ack_cannot_complete_old_session_command(self) -> None:
        await self.coordinator.submit(PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF), ttl_ms=500)
        self.session.edge_session = "44444444-4444-4444-8444-444444444444"
        with self.assertRaisesRegex(ProtocolViolation, "durable command session"):
            self.router.handle(self.ack("completed", edge_session=self.session.edge_session))
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "received")

    async def test_accepted_command_is_queried_not_reexecuted(self) -> None:
        command = PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF)
        await self.coordinator.submit(command, ttl_ms=500)
        self.router.handle(self.ack("accepted"))
        waiting = await self.coordinator.submit(command, ttl_ms=500)
        self.assertFalse(waiting.sent)
        self.assertEqual(decode_frame(self.serial.sent[-1]).message_type, "COMMAND")
        self.session.last_uptime_ms = 2120
        await self.coordinator.submit(command, ttl_ms=500)
        self.assertEqual(decode_frame(self.serial.sent[-1]).message_type, "QUERY")
        self.assertEqual(self.store.command_attempt_count(COMMAND_UUID), 1)

    async def test_accepted_run_for_waits_for_duration_before_query(self) -> None:
        command = PhysicalCommand(
            COMMAND_UUID,
            CommandOperation.RUN_FOR,
            actuator_key="flora_micro_pump",
            duration_ms=3000,
        )
        await self.coordinator.submit(command, ttl_ms=500)
        self.router.handle(self.ack("accepted"))
        self.session.last_uptime_ms = 5119
        waiting = await self.coordinator.submit(command, ttl_ms=500)
        self.assertFalse(waiting.sent)
        self.assertEqual(decode_frame(self.serial.sent[-1]).message_type, "COMMAND")
        self.session.last_uptime_ms = 5120
        await self.coordinator.submit(command, ttl_ms=500)
        self.assertEqual(decode_frame(self.serial.sent[-1]).message_type, "QUERY")

    async def test_retry_budget_survives_reopen_and_failed_send(self) -> None:
        command = PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF)
        self.serial.fail_next_send = TransientAdapterError("uncertain write")
        with self.assertRaises(TransientAdapterError):
            await self.coordinator.submit(command, ttl_ms=5000)
        self.store.close()
        self.store.open()
        self.session.last_uptime_ms = 850
        recovered = await self.coordinator.recover_pending()
        self.assertTrue(recovered[0].sent)
        self.session.last_uptime_ms = 1600
        await self.coordinator.recover_pending()
        self.session.last_uptime_ms = 2350
        await self.coordinator.recover_pending()
        self.assertEqual(self.store.command_attempt_count(COMMAND_UUID), 3)
        self.assertEqual(decode_frame(self.serial.sent[-1]).message_type, "QUERY")

    async def test_recovery_orders_open_commands_and_rate_limits_queries(self) -> None:
        first = PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF)
        second = PhysicalCommand(
            "33333333-3333-4333-8333-333333333333", CommandOperation.ALL_OFF
        )
        await self.coordinator.submit(first, ttl_ms=5000)
        await self.coordinator.submit(second, ttl_ms=5000)
        self.session.last_uptime_ms = 850
        results = await self.coordinator.recover_pending(limit=10)
        self.assertEqual([item.command_uuid for item in results], [COMMAND_UUID, second.command_uuid])
        self.assertTrue(all(item.sent for item in results))
        self.session.last_uptime_ms = 1600
        await self.coordinator.recover_pending()
        self.session.last_uptime_ms = 2350
        await self.coordinator.recover_pending()
        queries = [decode_frame(wire) for wire in self.serial.sent if decode_frame(wire).message_type == "QUERY"]
        self.assertEqual(len(queries), 2)
        self.session.last_uptime_ms = 3000
        await self.coordinator.recover_pending()
        self.assertEqual(
            len([wire for wire in self.serial.sent if decode_frame(wire).message_type == "QUERY"]), 2
        )
        self.session.last_uptime_ms = 4350
        await self.coordinator.recover_pending()
        self.assertEqual(
            len([wire for wire in self.serial.sent if decode_frame(wire).message_type == "QUERY"]), 4
        )

    async def test_recovery_never_replays_a_command_from_an_old_session(self) -> None:
        command = PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF)
        await self.coordinator.submit(command, ttl_ms=5000)
        sent_before = len(self.serial.sent)
        self.session.edge_session = "44444444-4444-4444-8444-444444444444"

        recovered = await self.coordinator.recover_pending()

        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0].command_uuid, COMMAND_UUID)
        self.assertEqual(recovered[0].status, "received")
        self.assertFalse(recovered[0].sent)
        self.assertEqual(len(self.serial.sent), sent_before)
        self.assertEqual(self.store.command_attempt_count(COMMAND_UUID), 1)

    async def test_unknown_query_result_does_not_prove_non_execution(self) -> None:
        await self.coordinator.submit(PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF), ttl_ms=500)
        self.router.handle(encode_frame("ERROR", 41, {
            "boot_id": BOOT_ID, "edge_session": EDGE_SESSION, "command_uuid": COMMAND_UUID,
            "scope": "command", "terminal": "1", "uptime_ms": "200", "code": "UNKNOWN_COMMAND",
        }))
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "received")
        self.assertEqual(list(self.store.pending_outbox(10)), [])

    async def test_conflicting_terminal_evidence_rolls_back(self) -> None:
        await self.coordinator.submit(PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF), ttl_ms=500)
        self.router.handle(self.ack("completed"))
        with self.assertRaises(StoreError):
            self.router.handle(self.ack("completed", basis="feedback_verified"))
        self.assertEqual(self.store.command_record(COMMAND_UUID)["result"]["basis"], "output_applied")
        self.assertEqual(len(list(self.store.pending_outbox(10))), 1)

    async def test_sync_retries_without_inventing_central_acceptance(self) -> None:
        self.store.enqueue_outbox(
            "health",
            {
                "status": "ready",
                "observed_at": "2026-01-01T00:00:00.000Z",
                "components": [
                    {
                        "component_key": "remote_api",
                        "state": "online",
                        "detail_code": "ONLINE",
                        "updated_at": "2026-01-01T00:00:00.000Z",
                    }
                ],
            },
            "health-1",
        )
        api = FakeCentralApi()
        await api.connect()
        sync = SyncCoordinator(
            store=self.store,
            central_api=api,
            mapper=SyncV1EventMapper(
                store=self.store, site_key="site_test", device_key="edge_test"
            ),
            clock=self.clock,
            random_unit=lambda: 0.5,
            jitter_ratio=0,
        )
        api.fail_next_ingest = TransientAdapterError("injected")
        with self.assertRaises(TransientAdapterError):
            await sync.flush_once()
        self.assertEqual(len(list(self.store.pending_outbox(10))), 1)
        self.assertEqual((await sync.flush_once()).attempted, 0)
        self.clock.advance_ms(1_000)
        result = await sync.flush_once()
        self.assertEqual((result.attempted, result.accepted), (1, 1))
        self.assertEqual(list(self.store.pending_outbox(10)), [])
        self.assertEqual(
            api.ingest_calls[-1]["events"][0]["event_type"],
            "device.health_reported",
        )
        await api.close()

    async def test_unnegotiated_or_unsafe_command_is_not_persisted_or_sent(self) -> None:
        for command in (
            PhysicalCommand(COMMAND_UUID, CommandOperation.RUN_FOR, actuator_key="fan", duration_ms=60001),
            PhysicalCommand(COMMAND_UUID, CommandOperation.SET_STATE, actuator_key="unknown", state=1),
            PhysicalCommand(COMMAND_UUID, CommandOperation.SET_STATE, actuator_key="fan", state=True),
        ):
            with self.assertRaises(ProtocolViolation):
                await self.coordinator.submit(command, ttl_ms=500)
        self.assertIsNone(self.store.command_record(COMMAND_UUID))
        self.assertEqual(self.serial.sent, [])

    async def test_real_terminal_error_is_persisted_atomically(self) -> None:
        await self.coordinator.submit(PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF), ttl_ms=500)
        error = encode_frame("ERROR", 42, {
            "boot_id": BOOT_ID, "edge_session": EDGE_SESSION, "command_uuid": COMMAND_UUID,
            "scope": "command", "terminal": "1", "uptime_ms": "501", "code": "COMMAND_EXPIRED",
        })
        self.router.handle(error)
        self.router.handle(error)
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "expired")
        self.assertEqual(len(list(self.store.pending_outbox(10))), 1)

    async def test_reported_state_keeps_evidence_without_completing_command(self) -> None:
        await self.coordinator.submit(PhysicalCommand(COMMAND_UUID, CommandOperation.ALL_OFF), ttl_ms=500)
        state = encode_frame("STATE", 43, {
            "boot_id": BOOT_ID, "edge_session": EDGE_SESSION, "command_uuid": COMMAND_UUID,
            "actuator_key": "fan", "state": "0", "basis": "output_applied", "uptime_ms": "125",
        })
        self.router.handle(state)
        self.router.handle(state)
        self.assertEqual(self.store.command_record(COMMAND_UUID)["status"], "received")
        items = list(self.store.pending_outbox(10))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["payload"]["boot_id"], BOOT_ID)
        reported = self.store.reported_state("fan")
        self.assertEqual(reported["state"], 0)
        self.assertEqual(reported["command_uuid"], COMMAND_UUID)


if __name__ == "__main__":
    unittest.main()
