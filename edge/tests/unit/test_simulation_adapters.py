import unittest

from hydrobox_edge.adapters.simulation import FakeMessageBus, FakeSerialTransport
from hydrobox_edge.domain.errors import TransientAdapterError


class SimulationAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_serial_requires_handshake_and_can_inject_disconnect(self) -> None:
        serial = FakeSerialTransport()
        await serial.connect()
        with self.assertRaises(TransientAdapterError):
            await serial.send(b"frame")
        await serial.handshake()
        await serial.send(b"frame")
        await serial.inject(b"incoming")
        events = serial.events()
        self.assertEqual(await anext(events), b"incoming")
        await serial.disconnect()
        with self.assertRaises(StopAsyncIteration):
            await anext(events)
        self.assertEqual(serial.sent, [b"frame"])

    async def test_message_bus_models_duplicates_and_publish_failure(self) -> None:
        bus = FakeMessageBus()
        await bus.connect()
        await bus.inject("commands", b"one", duplicates=2)
        messages = bus.messages()
        self.assertEqual(await anext(messages), ("commands", b"one"))
        self.assertEqual(await anext(messages), ("commands", b"one"))
        await bus.publish("telemetry", b"zero", idempotency_key="event-1")
        bus.fail_next_publish = TransientAdapterError("injected")
        with self.assertRaises(TransientAdapterError):
            await bus.publish("telemetry", b"retry", idempotency_key="event-2")
        self.assertEqual(bus.published, [("telemetry", b"zero", "event-1")])


if __name__ == "__main__":
    unittest.main()
