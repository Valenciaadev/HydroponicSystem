from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.domain.errors import StoreError


class SQLiteEventStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "state" / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)

    def tearDown(self) -> None:
        self.store.close()
        self.temp_dir.cleanup()

    def test_open_migrates_wal_store_and_survives_restart(self) -> None:
        self.store.open()
        self.assertTrue(self.store.integrity_check())
        self.assertEqual(self.store.schema_version, 1)
        journal_id = self.store.append_journal("runtime.started", {"safe": True})
        self.store.close()

        self.store.open()
        events = list(self.store.journal_events())
        self.assertEqual(events[0]["id"], journal_id)
        self.assertEqual(events[0]["payload"], {"safe": True})

    def test_transaction_rolls_back_every_write(self) -> None:
        self.store.open()
        with self.assertRaisesRegex(RuntimeError, "inject"):
            with self.store.transaction():
                self.store.append_journal("before.failure", {"value": 1})
                raise RuntimeError("inject")
        self.assertEqual(list(self.store.journal_events()), [])

    def test_outbox_is_ordered_and_idempotent(self) -> None:
        self.store.open()
        first = self.store.enqueue_outbox("telemetry", {"value": 0}, "event-1")
        replay = self.store.enqueue_outbox("telemetry", {"value": 0}, "event-1")
        second = self.store.enqueue_outbox("health", {"ready": False}, "event-2")
        self.assertEqual(first, replay)
        self.assertEqual([item["id"] for item in self.store.pending_outbox(10)], [first, second])
        with self.assertRaises(StoreError):
            self.store.enqueue_outbox("telemetry", {"value": 1}, "event-1")
        self.store.mark_outbox_sent(first)
        self.assertEqual([item["id"] for item in self.store.pending_outbox(10)], [second])

    def test_nested_transactions_and_closed_store_fail_explicitly(self) -> None:
        with self.assertRaises(StoreError):
            self.store.integrity_check()
        self.store.open()
        with self.store.transaction():
            with self.assertRaises(StoreError):
                with self.store.transaction():
                    pass

    def test_pending_commands_and_attempt_state_are_durable(self) -> None:
        self.store.open()
        payload = {"request": {"command_uuid": "one"}, "ttl_ms": 1000, "wire_fields": {}}
        self.store.register_command("one", payload)
        self.store.register_command("two", {**payload, "request": {"command_uuid": "two"}})
        self.store.append_journal(
            "command.dispatch_attempt", {"attempt": 1, "uptime_ms": 10}, aggregate_id="one"
        )
        self.store.append_journal(
            "command.query_attempt", {"attempt": 1, "uptime_ms": 20}, aggregate_id="one"
        )
        self.store.transition_command("two", "failed", {"code": "TEST"})
        self.store.close()
        self.store.open()
        self.assertEqual([item["command_uuid"] for item in self.store.pending_commands(10)], ["one"])
        self.assertEqual(self.store.command_attempt_state("one"), {
            "dispatch_count": 1, "last_dispatch_uptime_ms": 10,
            "query_count": 1, "last_query_uptime_ms": 20,
        })


if __name__ == "__main__":
    unittest.main()
