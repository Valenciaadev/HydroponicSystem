import asyncio
from pathlib import Path
import sys
import tempfile
import unittest


EDGE_SOURCE = Path(__file__).resolve().parents[1] / "edge" / "src"
sys.path.insert(0, str(EDGE_SOURCE))

from hydrobox_edge.adapters.serial.protocol_v1 import (
    ProtocolV1Codec,
    decode_frame,
    encode_frame,
)
from hydrobox_edge.adapters.simulation.clock import FakeClock
from hydrobox_edge.adapters.simulation.serial import FakeSerialTransport
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.command_coordinator import CommandCoordinator
from hydrobox_edge.application.desktop_command_ingress import (
    DesktopCommandIngress,
)
from hydrobox_edge.application.physical_session import PhysicalSession

from services.actuator_command_service import ActuatorCommandService
from services.dosing_service import DosingService
from services.edge_command_gateway import InProcessSimulatedEdgeGateway


EDGE_SESSION = "11111111-1111-4111-8111-111111111111"
BOOT_ID = "0123456789abcdef"
SET_UUID = "22222222-2222-4222-8222-222222222222"
RUN_UUID = "33333333-3333-4333-8333-333333333333"


class FakeDesktopActuatorRepository:
    def __init__(self):
        self.statuses = {}
        self.commands = {}

    def get_by_key(self, actuator_key):
        return {
            "actuator_key": actuator_key,
            "desired_state": 0,
        }

    def create_set_state_command(self, actuator_key, target_state, **kwargs):
        del kwargs
        return self._command(
            SET_UUID,
            actuator_key,
            "set_state",
            target_state=target_state,
        )

    def create_run_for_command(self, actuator_key, duration_ms, **kwargs):
        del kwargs
        return self._command(
            RUN_UUID,
            actuator_key,
            "run_for",
            duration_ms=duration_ms,
        )

    def _command(
        self,
        command_uuid,
        actuator_key,
        command_key,
        *,
        target_state=None,
        duration_ms=None,
    ):
        self.statuses[command_uuid] = "pending"
        command = {
            "actuator_command_id": len(self.statuses),
            "command_uuid": command_uuid,
            "actuator_key": actuator_key,
            "command_key": command_key,
            "target_state": target_state,
            "duration_ms": duration_ms,
            "status_key": "pending",
        }
        self.commands[command_uuid] = command
        return dict(command)

    def mark_sent(self, command_uuid):
        self.statuses[command_uuid] = "sent"
        self.commands[command_uuid]["status_key"] = "sent"
        return dict(self.commands[command_uuid])

    def mark_failed(self, command_uuid, message, **kwargs):
        del message, kwargs
        self.statuses[command_uuid] = "failed"
        self.commands[command_uuid]["status_key"] = "failed"
        return dict(self.commands[command_uuid])


class FakeDesktopNutrientRepository:
    def get_by_actuator_key(self, actuator_key):
        return {
            "nutrient_id": 1,
            "nutrient_key": "flora_micro",
            "name": "FloraMicro",
            "actuator_key": actuator_key,
            "actuator_type": "dosing_pump",
        }


class DesktopEdgeCommandContractTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(
            Path(self.directory.name) / "edge.sqlite3"
        )
        self.store.open()
        self.serial = FakeSerialTransport()
        asyncio.run(self.serial.connect())
        asyncio.run(self.serial.handshake())
        self.clock = FakeClock()
        self.session = _active_session(self.clock)
        coordinator = CommandCoordinator(
            serial=self.serial,
            store=self.store,
            session=self.session,
            maximum_ttl_ms=10_000,
        )
        self.ingress = DesktopCommandIngress(coordinator, ttl_ms=2_000)
        self.gateway = InProcessSimulatedEdgeGateway(self.ingress.submit)
        self.gateway.start()

    def tearDown(self):
        self.gateway.close()
        asyncio.run(self.serial.close())
        self.store.close()
        self.directory.cleanup()

    def test_set_state_and_run_for_reach_edge_with_same_uuid(self):
        repository = FakeDesktopActuatorRepository()
        service = ActuatorCommandService(repository)

        state_result = service.request_set_state(
            "fan",
            1,
            self.gateway,
        )
        duration_result = service.request_run_for(
            "flora_micro_pump",
            3,
            self.gateway,
        )

        self.assertTrue(state_result["accepted"])
        self.assertTrue(duration_result["accepted"])
        self.assertEqual(repository.statuses[SET_UUID], "sent")
        self.assertEqual(repository.statuses[RUN_UUID], "sent")
        self.assertEqual(len(self.serial.sent), 2)

        state_frame = decode_frame(self.serial.sent[0])
        duration_frame = decode_frame(self.serial.sent[1])
        self.assertEqual(state_frame.message_type, "COMMAND")
        self.assertEqual(state_frame.fields["command_uuid"], SET_UUID)
        self.assertEqual(state_frame.fields["operation"], "set_state")
        self.assertEqual(state_frame.fields["state"], "1")
        self.assertEqual(duration_frame.fields["command_uuid"], RUN_UUID)
        self.assertEqual(duration_frame.fields["operation"], "run_for")
        self.assertEqual(duration_frame.fields["duration_ms"], "3000")
        self.assertEqual(self.store.command_record(SET_UUID)["status"], "received")
        self.assertEqual(self.store.command_record(RUN_UUID)["status"], "received")

    def test_manual_dosing_reaches_edge_as_run_for_without_fake_application(self):
        repository = FakeDesktopActuatorRepository()
        service = DosingService(
            nutrient_repository=FakeDesktopNutrientRepository(),
            actuator_repository=repository,
        )

        result = service.request_manual_dose(
            "flora_micro_pump",
            "8.3",
            self.gateway,
            requested_by_user_id=7,
        )

        frame = decode_frame(self.serial.sent[0])
        self.assertTrue(result["accepted"])
        self.assertEqual(result["command_uuid"], RUN_UUID)
        self.assertEqual(result["duration_ms"], 3452)
        self.assertEqual(repository.statuses[RUN_UUID], "sent")
        self.assertEqual(frame.message_type, "COMMAND")
        self.assertEqual(frame.fields["command_uuid"], RUN_UUID)
        self.assertEqual(frame.fields["operation"], "run_for")
        self.assertEqual(frame.fields["duration_ms"], "3452")
        self.assertEqual(self.store.command_record(RUN_UUID)["status"], "received")


def _active_session(clock):
    codec = ProtocolV1Codec()
    session = PhysicalSession(
        EDGE_SESSION,
        clock=clock,
        codec=codec,
        session_id_factory=lambda: EDGE_SESSION,
        required_capability_keys=frozenset(
            {"fan", "flora_micro_pump"}
        ),
    )
    session.start()
    session.receive_handshake(
        decode_frame(
            encode_frame(
                "READY",
                1,
                {
                    "boot_id": BOOT_ID,
                    "capability_count": "2",
                    "dedupe_capacity": "64",
                    "dedupe_window_ms": "3600000",
                    "device_id": "hydrobox_controller",
                    "firmware": "1.0.0",
                    "max_frame": "512",
                    "version": "1",
                    "watchdog_ms": "5000",
                },
            )
        )
    )
    for sequence, key in enumerate(("fan", "flora_micro_pump"), start=2):
        session.receive_handshake(
            decode_frame(
                encode_frame(
                    "CAPABILITY",
                    sequence,
                    {
                        "feedback": "output",
                        "key": key,
                        "kind": "actuator",
                        "max_on_ms": "60000",
                        "operations": "run_for,set_state",
                        "safe_state": "0",
                    },
                )
            )
        )
    activation = session.receive_handshake(
        decode_frame(encode_frame("CAPS_END", 4, {"count": "2"}))
    )
    if activation is None:
        raise AssertionError("La sesión simulada no produjo SESSION.")
    session.confirm_activation_sent()
    session.observe_heartbeat(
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
    return session


if __name__ == "__main__":
    unittest.main()
