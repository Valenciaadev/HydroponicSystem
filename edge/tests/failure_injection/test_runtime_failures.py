import asyncio
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.bootstrap import bootstrap_resources
from hydrobox_edge.config import EdgeConfig
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.instance_lock import ProcessLock
from hydrobox_edge.runtime import EdgeRuntime, RuntimeFailure


def config_for(directory: str) -> EdgeConfig:
    return EdgeConfig.from_environment({
        "HYDROBOX_EDGE_SITE_ID": "site_test",
        "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
        "HYDROBOX_EDGE_ENVIRONMENT": "test",
        "HYDROBOX_EDGE_STATE_DIR": str(Path(directory).resolve()),
        "HYDROBOX_EDGE_SERIAL_ADAPTER": "disabled",
        "HYDROBOX_EDGE_MESSAGE_BUS_ADAPTER": "disabled",
        "HYDROBOX_EDGE_CENTRAL_API_ADAPTER": "disabled",
    })


class IgnoresStopUntilCancelled:
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.cancelled = asyncio.Event()

    async def run(self, stop: asyncio.Event) -> None:
        self.started.set()
        try:
            await asyncio.Event().wait()
        finally:
            self.cancelled.set()


class RuntimeFailureInjectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_shutdown_deadline_cancels_component_and_releases_resources(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = config_for(directory)
            resources = bootstrap_resources(config)
            component = IgnoresStopUntilCancelled()
            runtime = EdgeRuntime(
                resources=resources,
                components={"stubborn": component},
                shutdown_timeout_seconds=0.01,
            )
            stop = asyncio.Event()
            running = asyncio.create_task(runtime.run(stop))
            await asyncio.wait_for(component.started.wait(), 1)

            stop.set()
            with self.assertRaisesRegex(RuntimeFailure, "shutdown exceeded"):
                await asyncio.wait_for(running, 1)

            self.assertTrue(component.cancelled.is_set())
            with self.assertRaises(StoreError):
                resources.store.integrity_check()
            lock = ProcessLock(config.state_dir / ".hydrobox-edge.lock")
            lock.acquire()
            lock.release()

            verification = SQLiteEventStore(config.database_path)
            verification.open()
            try:
                stopped = [
                    event for event in verification.journal_events()
                    if event["event_type"] == "runtime.stopped"
                ]
                self.assertEqual(stopped[-1]["payload"], {"clean": False})
            finally:
                verification.close()


if __name__ == "__main__":
    unittest.main()
