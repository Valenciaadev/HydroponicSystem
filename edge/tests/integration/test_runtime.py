import asyncio
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.bootstrap import bootstrap_resources
from hydrobox_edge.composition import compose_simulated_runtime
from hydrobox_edge.config import EdgeConfig
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.health import RuntimeState
from hydrobox_edge.instance_lock import ProcessLock
from hydrobox_edge.runtime import EdgeRuntime


def config_for(directory: str) -> EdgeConfig:
    return EdgeConfig.from_environment({
        "HYDROBOX_EDGE_SITE_ID": "site_test",
        "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
        "HYDROBOX_EDGE_ENVIRONMENT": "test",
        "HYDROBOX_EDGE_STATE_DIR": str(Path(directory).resolve()),
        "HYDROBOX_EDGE_SERIAL_ADAPTER": "fake",
        "HYDROBOX_EDGE_MESSAGE_BUS_ADAPTER": "disabled",
        "HYDROBOX_EDGE_CENTRAL_API_ADAPTER": "fake",
        "HYDROBOX_EDGE_RETRY_INITIAL_MS": "10",
        "HYDROBOX_EDGE_RETRY_MAX_MS": "20",
        "HYDROBOX_EDGE_RETRY_JITTER_RATIO": "0",
    })


async def eventually(predicate, timeout: float = 3.0) -> None:
    async def wait() -> None:
        while not predicate():
            await asyncio.sleep(0.005)
    await asyncio.wait_for(wait(), timeout)


class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_simulated_runtime_starts_syncs_and_releases_every_owner(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = config_for(directory)
            resources = bootstrap_resources(config)
            resources.store.enqueue_outbox(
                "health",
                {
                    "status": "starting",
                    "observed_at": "2026-01-01T00:00:00.000Z",
                    "components": [
                        {
                            "component_key": "remote_api",
                            "state": "starting",
                            "detail_code": "STARTING",
                            "updated_at": "2026-01-01T00:00:00.000Z",
                        }
                    ],
                },
                "health-1",
            )
            assembly = compose_simulated_runtime(resources)
            stop = asyncio.Event()
            running = asyncio.create_task(assembly.runtime.run(stop))

            await eventually(lambda: resources.health.snapshot().state is RuntimeState.READY)
            await eventually(lambda: len(list(resources.store.pending_outbox(10))) == 0)
            self.assertTrue(assembly.physical_link.ready)
            self.assertTrue(assembly.central_api.connected)
            stop.set()
            await asyncio.wait_for(running, 3)

            self.assertFalse(assembly.physical_link.ready)
            self.assertFalse(assembly.central_api.connected)
            with self.assertRaises(StoreError):
                resources.store.integrity_check()
            lock = ProcessLock(config.state_dir / ".hydrobox-edge.lock")
            lock.acquire()
            lock.release()

            verification = SQLiteEventStore(config.database_path)
            verification.open()
            try:
                event_types = [item["event_type"] for item in verification.journal_events()]
                self.assertIn("runtime.started", event_types)
                self.assertIn("runtime.stopped", event_types)
                self.assertEqual(list(verification.pending_outbox(10)), [])
            finally:
                verification.close()

    async def test_unexpected_component_failure_still_closes_store_and_lock(self) -> None:
        class Failure:
            async def run(self, stop: asyncio.Event) -> None:
                raise RuntimeError("injected component failure")

        with tempfile.TemporaryDirectory() as directory:
            config = config_for(directory)
            resources = bootstrap_resources(config)
            runtime = EdgeRuntime(resources=resources, components={"failure": Failure()})
            with self.assertRaisesRegex(RuntimeError, "injected"):
                await runtime.run(asyncio.Event())
            with self.assertRaises(StoreError):
                resources.store.integrity_check()
            lock = ProcessLock(config.state_dir / ".hydrobox-edge.lock")
            lock.acquire()
            lock.release()

    async def test_selected_message_bus_is_supervised_and_reconnects(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = replace(
                config_for(directory),
                message_bus_adapter="fake",
                central_api_adapter="disabled",
            )
            resources = bootstrap_resources(config)
            assembly = compose_simulated_runtime(resources)
            self.assertIsNotNone(assembly.message_bus)
            assert assembly.message_bus is not None
            stop = asyncio.Event()
            running = asyncio.create_task(assembly.runtime.run(stop))

            await eventually(lambda: resources.health.snapshot().state is RuntimeState.READY)
            self.assertTrue(assembly.message_bus.connected)
            fixture_path = (
                Path(__file__).parents[3]
                / "protocol"
                / "mqtt"
                / "v1"
                / "fixtures"
                / "golden_messages.json"
            )
            case = json.loads(fixture_path.read_text(encoding="utf-8"))["valid"][0]
            case["payload"]["site_key"] = "site_test"
            case["payload"]["device_key"] = "edge_test"
            case["topic"] = "hydrobox/v1/sites/site_test/devices/edge_test/commands"
            message_id = case["payload"]["message_id"]
            await assembly.message_bus.inject(
                case["topic"],
                json.dumps(case["payload"], separators=(",", ":")).encode("utf-8"),
                duplicates=2,
            )
            await eventually(
                lambda: (
                    (record := resources.store.mqtt_message_record(message_id)) is not None
                    and record["status"] == "handed_off"
                )
            )
            self.assertIsNotNone(resources.store.command_record(message_id))
            self.assertEqual(len(assembly.message_bus.acknowledged), 2)
            await assembly.message_bus.disconnect()
            await eventually(
                lambda: assembly.message_bus.connect_attempts == 2
                and resources.health.snapshot().state is RuntimeState.READY
            )

            stop.set()
            await asyncio.wait_for(running, 3)
            self.assertFalse(assembly.message_bus.connected)

    async def test_start_journal_failure_releases_process_lock(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = config_for(directory)
            resources = bootstrap_resources(config)
            resources.store.close()
            runtime = EdgeRuntime(resources=resources, components={})

            with self.assertRaises(StoreError):
                await runtime.run(asyncio.Event())

            lock = ProcessLock(config.state_dir / ".hydrobox-edge.lock")
            lock.acquire()
            lock.release()


if __name__ == "__main__":
    unittest.main()
