import unittest

from hydrobox_edge.adapters.simulation import FakeCentralApi, FakeMessageBus, FakeSerialTransport
from hydrobox_edge.domain.errors import ConflictAdapterError, RateLimitedError, TransientAdapterError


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
        first = await anext(messages)
        second = await anext(messages)
        self.assertEqual((first.topic, first.payload), ("commands", b"one"))
        self.assertEqual((second.topic, second.payload), ("commands", b"one"))
        await bus.acknowledge(first)
        await bus.acknowledge(second)
        self.assertEqual(bus.acknowledged, [1, 2])
        await bus.publish("telemetry", b"zero", idempotency_key="event-1")
        bus.fail_next_publish = TransientAdapterError("injected")
        with self.assertRaises(TransientAdapterError):
            await bus.publish("telemetry", b"retry", idempotency_key="event-2")
        self.assertEqual(bus.published, [("telemetry", b"zero", "event-1")])

    async def test_central_api_models_idempotency_conflicts_rate_limit_and_commands(self) -> None:
        api = FakeCentralApi()
        await api.connect()
        item = {"idempotency_key": "event-1", "payload": {"value": 0}}
        self.assertEqual(await api.sync_batch([item]), ["event-1"])
        self.assertEqual(await api.sync_batch([item]), ["event-1"])
        with self.assertRaises(ConflictAdapterError):
            await api.sync_batch([{"idempotency_key": "event-1", "payload": {"value": 1}}])

        api.next_sync_accepted_keys = []
        self.assertEqual(await api.sync_batch([
            {"idempotency_key": "deferred", "payload": {"value": 2}}
        ]), [])
        self.assertEqual(len(api.sync_calls), 4)

        api.fail_next_sync = RateLimitedError("injected")
        with self.assertRaises(RateLimitedError):
            await api.sync_batch([{"idempotency_key": "event-2", "payload": {}}])
        api.inject_command({"command_uuid": "example"}, "cursor-1")
        commands, cursor = await api.fetch_commands(None)
        self.assertEqual(commands, [{"command_uuid": "example"}])
        self.assertEqual(cursor, "cursor-1")
        self.assertEqual(await api.fetch_commands(None), (commands, cursor))
        self.assertEqual(await api.fetch_commands(cursor), ([], cursor))
        with self.assertRaises(ValueError):
            await api.fetch_commands("unknown")
        await api.close()


if __name__ == "__main__":
    unittest.main()
