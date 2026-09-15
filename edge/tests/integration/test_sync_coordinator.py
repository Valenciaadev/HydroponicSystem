import asyncio
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.simulation import FakeCentralApi, FakeClock
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain.errors import (
    ProtocolViolation,
    RateLimitedError,
    StoreError,
    TransientAdapterError,
)


NOW = datetime(2026, 9, 15, 12, 0, tzinfo=timezone.utc)
RECEIVED_AT = "2026-09-15T12:00:01.000Z"


class FailingReceiptStore(SQLiteEventStore):
    def __init__(self, database_path: Path):
        super().__init__(database_path)
        self.fail_receipt_once = False

    def record_outbox_receipt(self, item_id, receipt) -> None:
        if self.fail_receipt_once:
            self.fail_receipt_once = False
            raise StoreError("injected local receipt commit failure")
        super().record_outbox_receipt(item_id, receipt)


class BlockingCentralApi(FakeCentralApi):
    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.active_syncs = 0
        self.max_active_syncs = 0

    async def ingest_events(self, batch):
        self.active_syncs += 1
        self.max_active_syncs = max(self.max_active_syncs, self.active_syncs)
        self.started.set()
        try:
            await self.release.wait()
            return await super().ingest_events(batch)
        finally:
            self.active_syncs -= 1


class SyncCoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.store = FailingReceiptStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()
        self.clock = FakeClock(NOW)
        self.api = FakeCentralApi()
        await self.api.connect()
        self.mapper = SyncV1EventMapper(
            store=self.store, site_key="university-lab", device_key="edge_main"
        )
        self.sync = self._coordinator(self.api)

    async def asyncTearDown(self) -> None:
        await self.api.close()
        self.store.close()
        self.directory.cleanup()

    def _coordinator(self, api):
        return SyncCoordinator(
            store=self.store,
            central_api=api,
            mapper=self.mapper,
            clock=self.clock,
            random_unit=lambda: 0.5,
            jitter_ratio=0,
        )

    def enqueue_health(self, key: str) -> int:
        return self.store.enqueue_outbox(
            "health",
            {
                "status": "ready",
                "observed_at": "2026-09-15T12:00:00.000Z",
                "components": [
                    {
                        "component_key": "remote_api",
                        "state": "online",
                        "detail_code": "ONLINE",
                        "updated_at": "2026-09-15T12:00:00.000Z",
                    }
                ],
            },
            key,
        )

    def receipts(self, statuses):
        mapped = self.mapper.pending_batch(due_at="2026-09-15T12:00:00.000Z")
        self.assertIsNotNone(mapped)
        return [
            {
                "event_uuid": event["event_uuid"],
                "status": status,
                "received_at": RECEIVED_AT,
                "error": (
                    {"code": "sync.payload_invalid", "detail": "rejected by test"}
                    if status == "rejected"
                    else None
                ),
            }
            for event, status in zip(mapped.batch["events"], statuses)
        ]

    def enqueue_partial_telemetry(self):
        sample_ids = []
        samples = [
            {
                "sensor_key": "water_level",
                "unit": "cm",
                "status": "ok",
                "uptime_ms": 100,
                "value": 0.0,
            },
            {
                "sensor_key": "ph",
                "unit": "pH",
                "status": "missing",
                "uptime_ms": 100,
                "error_code": "SENSOR_TIMEOUT",
            },
        ]
        for index, reading in enumerate(samples):
            sample = {
                **reading,
                "boot_id": "0123456789abcdef",
                "edge_session": "22222222-2222-4222-8222-222222222222",
                "batch_seq": 7,
                "batch_size": 6,
                "index": index,
            }
            self.store.register_telemetry_sample(
                sample, "2026-09-15T12:00:00.000Z"
            )
            sample_ids.append(
                self.store.enqueue_outbox(
                    "telemetry", sample, f"telemetry:batch-7:{index}"
                )
            )
        summary = self.store.close_telemetry_batch(
            "0123456789abcdef", 7, "partial", "2026-09-15T12:00:00.000Z"
        )
        summary_id = self.store.enqueue_outbox(
            "telemetry_batch", summary, "telemetry:batch-7:summary"
        )
        return sample_ids + [summary_id]

    async def test_persists_terminal_receipts_with_their_original_status(self) -> None:
        item_ids = [self.enqueue_health(f"health-{index}") for index in range(3)]
        self.api.next_ingest_receipts = self.receipts(
            ["accepted", "duplicate", "rejected"]
        )

        result = await self.sync.flush_once()

        self.assertEqual(
            (
                result.attempted,
                result.accepted,
                result.duplicate,
                result.rejected,
                result.covered_items,
            ),
            (3, 1, 1, 1, 3),
        )
        self.assertEqual(list(self.store.pending_outbox(10)), [])
        self.assertEqual(
            [self.store.outbox_record(item_id)["receipt_status"] for item_id in item_ids],
            ["accepted", "duplicate", "rejected"],
        )

    async def test_one_telemetry_receipt_releases_every_covered_item(self) -> None:
        telemetry_ids = self.enqueue_partial_telemetry()
        health_id = self.enqueue_health("health-after-telemetry")
        self.api.next_ingest_receipts = self.receipts(["accepted", "rejected"])

        result = await self.sync.flush_once()

        self.assertEqual((result.attempted, result.covered_items), (2, 4))
        self.assertEqual(
            [self.store.outbox_record(item_id)["receipt_status"] for item_id in telemetry_ids],
            ["accepted", "accepted", "accepted"],
        )
        self.assertEqual(self.store.outbox_record(health_id)["receipt_status"], "rejected")

    async def test_rate_limit_defers_the_whole_batch_until_retry_after(self) -> None:
        item_id = self.enqueue_health("health-rate-limited")
        self.api.fail_next_ingest = RateLimitedError(
            "https.rate_limited", retry_after_seconds=4
        )

        with self.assertRaises(RateLimitedError):
            await self.sync.flush_once()

        record = self.store.outbox_record(item_id)
        self.assertEqual(record["attempts"], 1)
        self.assertEqual(self.sync.last_retry_attempts, 1)
        self.assertEqual(record["next_attempt_at"], "2026-09-15T12:00:04.000Z")
        self.assertEqual(record["last_error_code"], "https.rate_limited")
        self.assertEqual((await self.sync.flush_once()).attempted, 0)
        self.clock.advance_ms(4_000)
        result = await self.sync.flush_once()
        self.assertEqual(result.accepted, 1)
        self.assertEqual(self.sync.last_retry_attempts, 0)
        self.assertEqual(self.store.outbox_record(item_id)["attempts"], 2)

    async def test_exponential_retry_is_derived_from_durable_attempt_count(self) -> None:
        item_id = self.enqueue_health("health-backoff")
        for expected_delay in (1, 2, 4):
            self.api.fail_next_ingest = TransientAdapterError(
                "https.transport_failure"
            )
            with self.assertRaises(TransientAdapterError):
                await self.sync.flush_once()
            record = self.store.outbox_record(item_id)
            expected = self.clock.now_utc().timestamp() + expected_delay
            actual = datetime.fromisoformat(
                record["next_attempt_at"].replace("Z", "+00:00")
            ).timestamp()
            self.assertEqual(actual, expected)
            self.clock.advance_ms(expected_delay * 1_000)

    async def test_invalid_receipts_mark_nothing_and_are_retryable(self) -> None:
        item_id = self.enqueue_health("health-invalid-receipt")
        receipt = self.receipts(["accepted"])[0]
        receipt["event_uuid"] = "99999999-9999-4999-8999-999999999999"
        self.api.next_ingest_receipts = [receipt]

        with self.assertRaisesRegex(ProtocolViolation, "do not match"):
            await self.sync.flush_once()

        record = self.store.outbox_record(item_id)
        self.assertEqual(record["status"], "pending")
        self.assertEqual(record["attempts"], 1)
        result = await self.sync.flush_once()
        self.assertEqual(result.accepted, 1)

    async def test_remote_accept_then_local_failure_retries_same_batch(self) -> None:
        item_id = self.enqueue_health("health-local-failure")
        self.store.fail_receipt_once = True

        with self.assertRaisesRegex(StoreError, "local receipt"):
            await self.sync.flush_once()

        first_batch = self.api.ingest_calls[0]
        record = self.store.outbox_record(item_id)
        self.assertEqual(record["status"], "pending")
        self.assertEqual(record["attempts"], 1)
        self.api.next_ingest_receipts = self.receipts(["duplicate"])
        result = await self.sync.flush_once()
        self.assertEqual(result.duplicate, 1)
        self.assertEqual(self.api.ingest_calls[1], first_batch)

    async def test_empty_invalid_limits_and_concurrent_flushes(self) -> None:
        empty = await self.sync.flush_once()
        self.assertEqual(
            (
                empty.attempted,
                empty.accepted,
                empty.duplicate,
                empty.rejected,
                empty.covered_items,
            ),
            (0, 0, 0, 0, 0),
        )
        for limit in (0, 101, True):
            with self.assertRaises(ValueError):
                await self.sync.flush_once(limit=limit)

        await self.api.close()
        api = BlockingCentralApi()
        await api.connect()
        self.api = api
        self.sync = self._coordinator(api)
        self.enqueue_health("health-concurrent-1")
        self.enqueue_health("health-concurrent-2")
        first = asyncio.create_task(self.sync.flush_once(limit=1))
        await asyncio.wait_for(api.started.wait(), 1)
        second = asyncio.create_task(self.sync.flush_once(limit=1))
        await asyncio.sleep(0.01)
        self.assertEqual(api.max_active_syncs, 1)
        api.release.set()
        results = await asyncio.wait_for(asyncio.gather(first, second), 1)
        self.assertEqual([result.accepted for result in results], [1, 1])
        self.assertEqual(api.max_active_syncs, 1)
        self.assertEqual(len(api.ingest_calls), 2)


if __name__ == "__main__":
    unittest.main()
