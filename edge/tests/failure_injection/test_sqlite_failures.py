from pathlib import Path
import sqlite3
import tempfile
import unittest

from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.domain.errors import StoreError


class SQLiteFailureInjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "state" / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)

    def tearDown(self) -> None:
        self.store.close()
        self.directory.cleanup()

    def test_query_only_store_rejects_writes_with_typed_error(self) -> None:
        self.store.open()
        connection = self.store._require_connection()
        connection.execute("PRAGMA query_only = ON")

        with self.assertRaises(StoreError) as raised:
            self.store.append_journal("injected.read_only", {"safe": True})

        self.assertIsInstance(raised.exception.__cause__, sqlite3.OperationalError)
        self.assertEqual(list(self.store.journal_events()), [])

    def test_full_store_rejects_write_with_typed_error_and_remains_closeable(self) -> None:
        self.store.open()
        connection = self.store._require_connection()
        page_count = int(connection.execute("PRAGMA page_count").fetchone()[0])
        configured_limit = int(
            connection.execute(f"PRAGMA max_page_count = {page_count}").fetchone()[0]
        )
        self.assertEqual(configured_limit, page_count)

        with self.assertRaises(StoreError) as raised:
            with self.store.transaction():
                self.store.append_journal("injected.full", {"blob": "x" * 1_000_000})

        self.assertIsInstance(raised.exception.__cause__, sqlite3.OperationalError)
        self.assertIn("full", str(raised.exception.__cause__).lower())
        self.assertFalse(connection.in_transaction)
        self.assertEqual(list(self.store.journal_events()), [])
        self.store.close()
        self.assertFalse(self.store._connection)

    def test_future_schema_is_rejected_and_connection_is_closed(self) -> None:
        self.path.parent.mkdir(parents=True)
        connection = sqlite3.connect(self.path)
        connection.execute(
            "CREATE TABLE edge_schema_versions (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO edge_schema_versions(version, applied_at) VALUES (?, ?)",
            (SCHEMA_VERSION + 1, "2026-01-01T00:00:00.000Z"),
        )
        connection.commit()
        connection.close()

        with self.assertRaisesRegex(StoreError, f"unsupported Edge store schema version {SCHEMA_VERSION + 1}"):
            self.store.open()

        with self.assertRaisesRegex(StoreError, "not open"):
            self.store.integrity_check()


if __name__ == "__main__":
    unittest.main()
