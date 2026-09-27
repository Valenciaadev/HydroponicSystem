import asyncio
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.https import HttpsCentralApi
from hydrobox_edge.adapters.simulation import FakeCentralApi, FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.sync_coordinator import SyncBatchResult
from hydrobox_edge.backoff import ExponentialBackoff
from hydrobox_edge.bootstrap import bootstrap_resources
from hydrobox_edge.composition import compose_simulated_runtime
from hydrobox_edge.config import EdgeConfig
from hydrobox_edge.domain.errors import RateLimitedError, StoreError
from hydrobox_edge.health import ComponentState, HealthMonitor, RuntimeState
from hydrobox_edge.instance_lock import ProcessLock
from hydrobox_edge.runtime import CatchUpWorker, EdgeRuntime, SyncWorker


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
    def test_sync_retry_thresholds_and_rejected_receipts_are_observable(self) -> None:
        health = HealthMonitor()
        health.update("central_api", ComponentState.ONLINE, "ONLINE")
        worker = SyncWorker(
            coordinator=object(), clock=FakeClock(), health=health
        )

        worker._observe_retry(9)
        self.assertEqual(
            health.snapshot().components["central_api"].state,
            ComponentState.ONLINE,
        )
        with self.assertLogs("hydrobox_edge.sync", level="WARNING") as retry_logs:
            worker._observe_retry(10)
            worker._observe_retry(11)
            worker._observe_retry(100)
        self.assertEqual(len(retry_logs.output), 2)
        component = health.snapshot().components["central_api"]
        self.assertEqual(component.state, ComponentState.FAILED)
        self.assertEqual(component.detail_code, "SYNC_RETRY_ERROR")

        with self.assertLogs("hydrobox_edge.sync", level="INFO") as result_logs:
            worker._observe_result(SyncBatchResult(2, 1, 0, 1, 2))
        self.assertTrue(
            any("sync.receipts_rejected" in entry for entry in result_logs.output)
        )
        self.assertTrue(any("sync.recovered" in entry for entry in result_logs.output))
        component = health.snapshot().components["central_api"]
        self.assertEqual(component.state, ComponentState.ONLINE)
        self.assertEqual(component.detail_code, "ONLINE")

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
            assert isinstance(assembly.central_api, FakeCentralApi)
            command = json.loads(
                (
                    Path(__file__).parents[3]
                    / "protocol"
                    / "mqtt"
                    / "v1"
                    / "fixtures"
                    / "golden_messages.json"
                ).read_text(encoding="utf-8")
            )["valid"][0]["payload"]
            command["site_key"] = "site_test"
            command["device_key"] = "edge_test"
            assembly.central_api.inject_command(command, "runtime-cursor")
            stop = asyncio.Event()
            running = asyncio.create_task(assembly.runtime.run(stop))

            await eventually(lambda: resources.health.snapshot().state is RuntimeState.READY)
            await eventually(lambda: len(list(resources.store.pending_outbox(10))) == 0)
            await eventually(
                lambda: resources.store.metadata("sync.commands.cursor.v1")
                == "runtime-cursor"
            )
            await eventually(
                lambda: (
                    resources.store.mqtt_message_record(command["message_id"])[
                        "status"
                    ]
                    == "handed_off"
                )
            )
            await eventually(
                lambda: any(
                    event["event_type"] == "command.received"
                    for batch in assembly.central_api.ingest_calls
                    for event in batch["events"]
                )
            )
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

    async def test_https_adapter_is_composed_without_opening_a_connection(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = replace(
                config_for(directory),
                serial_adapter="disabled",
                central_api_adapter="https",
                api_base_url="https://api.example.invalid",
                api_ca_file=root / "ca.pem",
                api_credential_file=root / "edge.token",
            )
            resources = bootstrap_resources(config)
            try:
                assembly = compose_simulated_runtime(resources)
                self.assertIsInstance(assembly.central_api, HttpsCentralApi)
                self.assertIsNotNone(assembly.mqtt_ingress)
                self.assertEqual(
                    set(assembly.runtime._components),
                    {"central-api", "sync", "catch-up", "smart-rule-feed"},
                )
            finally:
                resources.close()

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

    async def test_catch_up_worker_honors_retry_after_without_spinning(self) -> None:
        stop = asyncio.Event()

        class ThrottledCatchUp:
            calls = 0

            async def pull_once(self, *, now):
                self.calls += 1
                if self.calls == 1:
                    raise RateLimitedError(
                        "https.rate_limited", retry_after_seconds=3
                    )
                stop.set()

        clock = FakeClock()
        coordinator = ThrottledCatchUp()
        worker = CatchUpWorker(
            coordinator=coordinator,
            clock=clock,
            backoff=ExponentialBackoff(1_000, 300_000, 0, lambda: 0.5),
        )

        await worker.run(stop)

        self.assertEqual(coordinator.calls, 2)
        self.assertEqual(clock.sleep_calls[0], 3.0)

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
