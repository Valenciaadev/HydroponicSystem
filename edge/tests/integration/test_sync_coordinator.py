import asyncio
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.simulation import FakeCentralApi
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.domain.errors import ProtocolViolation, StoreError


class FailingMarkStore(SQLiteEventStore):
    def __init__(self, database_path: Path):
        super().__init__(database_path)
        self.fail_mark_once = False

    def mark_outbox_sent(self, item_id: int) -> None:
        if self.fail_mark_once:
            self.fail_mark_once = False
            raise StoreError("injected local commit failure")
        super().mark_outbox_sent(item_id)


class BlockingCentralApi(FakeCentralApi):
    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.active_syncs = 0
        self.max_active_syncs = 0

    async def sync_batch(self, items):
        self.active_syncs += 1
        self.max_active_syncs = max(self.max_active_syncs, self.active_syncs)
        self.started.set()
        try:
            await self.release.wait()
            return await super().sync_batch(items)
        finally:
            self.active_syncs -= 1


class SyncCoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.store = FailingMarkStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.api = FakeCentralApi()
        await self.api.connect()
        self.sync = SyncCoordinator(store=self.store, central_api=self.api)

    async def asyncTearDown(self) -> None:
        await self.api.close()
        self.store.close()
        self.directory.cleanup()

    def enqueue(self, key: str) -> None:
        self.store.enqueue_outbox("telemetry", {"key": key}, key)

    async def test_partial_ack_keeps_order_and_resumes_only_deferred_items(self) -> None:
        for key in ("event-1", "event-2", "event-3"):
            self.enqueue(key)
        self.api.next_sync_accepted_keys = ["event-1", "event-3"]

        first = await self.sync.flush_once()

        self.assertEqual((first.attempted, first.accepted, first.deferred), (3, 2, 1))
        pending = list(self.store.pending_outbox(10))
        self.assertEqual([item["idempotency_key"] for item in pending], ["event-2"])
        self.assertEqual(pending[0]["attempts"], 1)

        second = await self.sync.flush_once()

        self.assertEqual((second.attempted, second.accepted, second.deferred), (1, 1, 0))
        self.assertEqual(self.api.sync_calls[0][1], self.api.sync_calls[1][0])
        self.assertEqual(list(self.store.pending_outbox(10)), [])

    async def test_invalid_or_duplicate_ack_marks_nothing_and_is_retryable(self) -> None:
        self.enqueue("event-1")
        self.api.next_sync_accepted_keys = ["event-1", "unknown"]
        with self.assertRaisesRegex(ProtocolViolation, "does not match"):
            await self.sync.flush_once()
        pending = list(self.store.pending_outbox(10))
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["attempts"], 1)

        self.api.next_sync_accepted_keys = ["event-1", "event-1"]
        with self.assertRaisesRegex(ProtocolViolation, "does not match"):
            await self.sync.flush_once()
        self.assertEqual(list(self.store.pending_outbox(10))[0]["attempts"], 2)

        result = await self.sync.flush_once()
        self.assertEqual(result.accepted, 1)
        self.assertEqual(list(self.store.pending_outbox(10)), [])

    async def test_remote_accept_then_local_failure_retries_idempotently(self) -> None:
        self.enqueue("event-1")
        self.store.fail_mark_once = True

        with self.assertRaisesRegex(StoreError, "local commit"):
            await self.sync.flush_once()

        pending = list(self.store.pending_outbox(10))
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["attempts"], 1)
        result = await self.sync.flush_once()
        self.assertEqual(result.accepted, 1)
        self.assertEqual(self.api.sync_calls[0], self.api.sync_calls[1])

    async def test_empty_and_invalid_limits_never_call_remote(self) -> None:
        result = await self.sync.flush_once()
        self.assertEqual((result.attempted, result.accepted, result.deferred), (0, 0, 0))
        self.assertEqual(self.api.sync_calls, [])
        for limit in (0, 1001, True):
            with self.assertRaises(ValueError):
                await self.sync.flush_once(limit=limit)

    async def test_concurrent_flushes_are_serialized(self) -> None:
        await self.api.close()
        api = BlockingCentralApi()
        await api.connect()
        self.api = api
        self.sync = SyncCoordinator(store=self.store, central_api=api)
        self.enqueue("event-1")
        self.enqueue("event-2")

        first = asyncio.create_task(self.sync.flush_once(limit=1))
        await asyncio.wait_for(api.started.wait(), 1)
        second = asyncio.create_task(self.sync.flush_once(limit=1))
        await asyncio.sleep(0.01)
        self.assertEqual(api.max_active_syncs, 1)
        self.assertEqual(len(api.sync_calls), 0)
        api.release.set()
        results = await asyncio.wait_for(asyncio.gather(first, second), 1)

        self.assertEqual([result.accepted for result in results], [1, 1])
        self.assertEqual(api.max_active_syncs, 1)
        self.assertEqual(len(api.sync_calls), 2)


if __name__ == "__main__":
    unittest.main()
