from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import _MIGRATION_1, _MIGRATIONS
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.security import InsecurePermissionsError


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
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        journal_id = self.store.append_journal("runtime.started", {"safe": True})
        self.store.close()

        self.store.open()
        events = list(self.store.journal_events())
        self.assertEqual(events[0]["id"], journal_id)
        self.assertEqual(events[0]["payload"], {"safe": True})

    def test_private_store_rejects_insecure_state_before_sqlite_opens(self) -> None:
        private_store = SQLiteEventStore(self.path, private=True)
        with patch(
            "hydrobox_edge.adapters.sqlite.event_store.prepare_private_database",
            side_effect=InsecurePermissionsError("unsafe"),
        ), self.assertRaisesRegex(StoreError, "permissions are insecure"):
            private_store.open()

    def test_transaction_rolls_back_every_write(self) -> None:
        self.store.open()
        with self.assertRaisesRegex(RuntimeError, "inject"):
            with self.store.transaction():
                self.store.append_journal("before.failure", {"value": 1})
                raise RuntimeError("inject")
        self.assertEqual(list(self.store.journal_events()), [])

    def test_journal_trace_is_filtered_bounded_and_chronological(self) -> None:
        self.store.open()
        first = self.store.append_journal(
            "command.accepted", {"secret_payload": "not-for-diagnostics"}, aggregate_id="command-1"
        )
        second = self.store.append_journal(
            "command.completed", {"state": 1}, aggregate_id="command-1"
        )
        self.store.append_journal("command.completed", {"state": 0}, aggregate_id="command-2")

        events = list(self.store.journal_events(aggregate_id="command-1", limit=1))
        self.assertEqual([event["id"] for event in events], [second])
        accepted = list(self.store.journal_events(event_type="command.accepted", limit=10))
        self.assertEqual([event["id"] for event in accepted], [first])
        with self.assertRaises(ValueError):
            list(self.store.journal_events(limit=0))

    def test_operational_metrics_are_low_cardinality_and_durable(self) -> None:
        self.store.open()
        payload = {"request": {"command_uuid": "one"}, "ttl_ms": 1000, "wire_fields": {}}
        self.store.register_command("one", payload)
        self.store.append_journal("command.received", {"safe": True}, aggregate_id="one")
        item_id = self.store.enqueue_outbox("telemetry", {"event_uuid": "event-1"}, "event-1")
        self.store.record_outbox_attempts([item_id])
        self.store.close()
        self.store.open()

        metrics = self.store.operational_metrics()
        self.assertEqual(metrics["journal_total"], 1)
        self.assertEqual(metrics["commands_by_status"], {"received": 1})
        self.assertEqual(metrics["outbox_by_status"], {"pending": 1})
        self.assertEqual(metrics["outbox_receipts_by_status"], {})
        self.assertEqual(metrics["outbox_retrying"], 1)
        self.assertNotIn("one", str(metrics))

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

    def test_metadata_upsert_is_durable_and_transactional(self) -> None:
        self.store.open()
        self.assertIsNone(self.store.metadata("sync.commands.cursor.v1"))
        self.store.set_metadata("sync.commands.cursor.v1", "cursor-1")
        self.store.set_metadata("sync.commands.cursor.v1", "cursor-2")
        self.store.close()
        self.store.open()
        self.assertEqual(self.store.metadata("sync.commands.cursor.v1"), "cursor-2")
        with self.assertRaisesRegex(RuntimeError, "inject"):
            with self.store.transaction():
                self.store.set_metadata("sync.commands.cursor.v1", "cursor-3")
                raise RuntimeError("inject")
        self.assertEqual(self.store.metadata("sync.commands.cursor.v1"), "cursor-2")

    def test_sync_retry_and_terminal_receipt_are_durable(self) -> None:
        self.store.open()
        item_id = self.store.enqueue_outbox("health", {"ready": False}, "event-1")
        self.store.record_outbox_attempts([item_id])
        self.store.defer_outbox(
            [item_id],
            next_attempt_at="2026-09-15T10:00:00.000Z",
            error_code="https.http_503",
        )
        self.assertEqual(list(self.store.pending_outbox(10, due_at="2026-09-15T09:59:59.000Z")), [])
        self.assertEqual(len(list(self.store.pending_outbox(10, due_at="2026-09-15T10:00:00.000Z"))), 1)
        receipt = {
            "event_uuid": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "status": "accepted",
            "received_at": "2026-09-15T10:00:01.000Z",
            "error": None,
        }
        self.store.record_outbox_receipt(item_id, receipt)
        self.store.record_outbox_receipt(item_id, receipt)
        self.store.close()
        self.store.open()
        record = self.store.outbox_record(item_id)
        self.assertEqual(record["status"], "sent")
        self.assertEqual(record["receipt_status"], "accepted")
        self.assertEqual(record["receipt"], receipt)
        self.assertEqual(record["attempts"], 1)
        self.assertEqual(list(self.store.pending_outbox(10)), [])
        with self.assertRaisesRegex(StoreError, "conflicting terminal"):
            self.store.record_outbox_receipt(item_id, {**receipt, "status": "duplicate"})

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

    def test_existing_schema_v1_upgrades_to_v8_without_losing_journal(self) -> None:
        self.path.parent.mkdir(parents=True)
        connection = sqlite3.connect(self.path)
        connection.executescript(_MIGRATION_1)
        connection.execute(
            "INSERT INTO edge_schema_versions(version, applied_at) VALUES (1, ?)",
            ("2026-01-01T00:00:00.000Z",),
        )
        connection.execute(
            "INSERT INTO journal(event_type, payload_json, created_at) VALUES (?, ?, ?)",
            ("before.upgrade", "{\"safe\":true}", "2026-01-01T00:00:00.000Z"),
        )
        connection.commit()
        connection.close()

        self.store.open()

        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.assertEqual(list(self.store.journal_events())[0]["event_type"], "before.upgrade")
        self.assertEqual(list(self.store.open_telemetry_batches(10)), [])

    def _create_v5(self):
        self.path.parent.mkdir(parents=True)
        connection = sqlite3.connect(self.path)
        for version in range(1, 6):
            connection.executescript(_MIGRATIONS[version])
            connection.execute("INSERT INTO edge_schema_versions VALUES (?, ?)",
                               (version, "2026-01-01T00:00:00.000Z"))
            connection.commit()
        return connection

    def test_v5_upgrade_preserves_report_and_outbox_without_fabricating_identity(self):
        connection = self._create_v5()
        connection.execute("INSERT INTO reported_states VALUES (?, ?, ?, ?, ?)",
                           ("fan", 1, "output_applied", "2026-01-01T00:00:00.000Z", None))
        connection.execute("INSERT INTO outbox(topic, payload_json, idempotency_key, created_at) "
                           "VALUES ('health', '{}', 'old-key', '2026-01-01T00:00:00.000Z')")
        connection.commit()
        connection.close()
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        report = self.store.reported_state("fan")
        self.assertEqual(report["state"], 1)
        self.assertEqual(report["observed_at"], "2026-01-01T00:00:00.000Z")
        for key in ("boot_id", "edge_session", "uptime_ms", "frame_seq"):
            self.assertIsNone(report[key])
        self.assertEqual(list(self.store.pending_outbox(10))[0]["idempotency_key"], "old-key")
        self.store.close()
        self.store.open()
        self.assertEqual(self.store.reported_state("fan"), report)
        self.assertTrue(self.store.integrity_check())

    def test_failed_v6_migration_rolls_back_columns_and_version(self):
        connection = self._create_v5()
        connection.execute("ALTER TABLE reported_states ADD COLUMN uptime_ms INTEGER")
        connection.commit()
        connection.close()
        with self.assertRaises(StoreError):
            self.store.open()
        self.assertIsNone(self.store._connection)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute("SELECT MAX(version) FROM edge_schema_versions").fetchone()[0], 5)
            columns = {row[1] for row in connection.execute("PRAGMA table_info(reported_states)")}
            self.assertIn("uptime_ms", columns)
            self.assertNotIn("boot_id", columns)
            self.assertNotIn("edge_session", columns)

    def test_smart_rule_snapshot_runtime_holds_and_intents_survive_restart(self) -> None:
        self.store.open()
        rule = {
            "rule_uuid": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "version": 1,
            "sensor_key": "air_temperature",
            "direction": "above",
            "threshold": 30.0,
            "hysteresis": 2.0,
            "debounce_seconds": 0,
            "cooldown_seconds": 60,
            "freshness_seconds": 30,
            "priority": 50,
            "actuator_key": "fan",
            "actuator_type": "fan",
            "active_state": 1,
            "inactive_state": 0,
            "is_enabled": True,
        }
        now = "2026-09-27T12:00:00.000Z"
        self.store.replace_smart_rules([rule], updated_at=now)
        runtime = self.store.smart_rule_runtime(rule["rule_uuid"], 1, updated_at=now)
        self.assertFalse(runtime["is_active"])
        self.store.save_smart_rule_runtime(
            rule["rule_uuid"],
            1,
            is_active=True,
            evidence_key="telemetry:boot:1:0",
            last_activated_at=now,
            updated_at=now,
        )
        self.store.record_external_hold(
            "fan",
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            hold_until="2026-09-27T12:05:00.000Z",
            updated_at=now,
        )
        self.store.record_smart_rule_intent(
            "fan",
            1,
            "cccccccc-cccc-5ccc-8ccc-cccccccccccc",
            rule["rule_uuid"],
            1,
            "telemetry:boot:1:0",
            requested_at=now,
        )
        self.store.close()
        self.store.open()

        self.assertEqual(list(self.store.smart_rules()), [rule])
        self.assertTrue(
            self.store.smart_rule_runtime(rule["rule_uuid"], 1, updated_at=now)[
                "is_active"
            ]
        )
        self.assertIsNotNone(
            self.store.active_external_hold("fan", now="2026-09-27T12:04:59.000Z")
        )
        self.assertIsNone(
            self.store.active_external_hold("fan", now="2026-09-27T12:05:00.000Z")
        )
        self.assertEqual(self.store.smart_rule_intent("fan")["target_state"], 1)

        changed = {**rule, "version": 2, "threshold": 31.0}
        self.store.replace_smart_rules([changed], updated_at=now)
        reset = self.store.smart_rule_runtime(rule["rule_uuid"], 2, updated_at=now)
        self.assertFalse(reset["is_active"])

    def test_mqtt_inbox_is_byte_idempotent_and_survives_restart(self) -> None:
        self.store.open()
        payload = b'{"message_id":"one","value":0}'
        first = self.store.register_mqtt_message(
            "one", "hydrobox/v1/test", payload, "test.v1", "2099-01-01T00:00:00.000000Z"
        )
        duplicate = self.store.register_mqtt_message(
            "one", "hydrobox/v1/test", payload, "test.v1", "2099-01-01T00:00:00.000000Z"
        )
        conflict = self.store.register_mqtt_message(
            "one", "hydrobox/v1/test", payload + b" ", "test.v1", "2099-01-01T00:00:00.000000Z"
        )
        self.assertEqual(first["disposition"], "inserted")
        self.assertEqual(duplicate["disposition"], "duplicate")
        self.assertEqual(conflict["disposition"], "conflict")
        self.store.close()
        self.store.open()
        self.assertEqual(self.store.mqtt_message_record("one")["payload"], payload)
        self.assertEqual([item["message_id"] for item in self.store.pending_mqtt_messages(10)], ["one"])


if __name__ == "__main__":
    unittest.main()
