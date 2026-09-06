"""Small durable Edge journal/outbox store with explicit migrations."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from threading import RLock
from typing import Any

from ...domain.errors import StoreError


SCHEMA_VERSION = 1

_MIGRATION_1 = """
CREATE TABLE IF NOT EXISTS edge_schema_versions (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    aggregate_id TEXT,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS command_inbox (
    command_uuid TEXT PRIMARY KEY,
    payload_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('received', 'accepted', 'completed', 'failed', 'expired')),
    result_json TEXT,
    received_at TEXT NOT NULL,
    expires_at TEXT
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    created_at TEXT NOT NULL,
    sent_at TEXT
);
CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_outbox_pending ON outbox(status, id);
CREATE INDEX IF NOT EXISTS idx_journal_aggregate ON journal(aggregate_id, id);
"""


class SQLiteEventStore:
    def __init__(self, database_path: Path):
        self._path = database_path
        self._connection: sqlite3.Connection | None = None
        self._lock = RLock()
        self._transaction_depth = 0

    def open(self) -> None:
        with self._lock:
            if self._connection is not None:
                return
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                connection = sqlite3.connect(self._path, isolation_level=None, timeout=5.0)
                self._connection = connection
                connection.row_factory = sqlite3.Row
                connection.execute("PRAGMA foreign_keys = ON")
                connection.execute("PRAGMA busy_timeout = 5000")
                connection.execute("PRAGMA journal_mode = WAL")
                connection.execute("PRAGMA synchronous = FULL")
                self._connection = connection
                self._migrate()
                if not self.integrity_check():
                    raise StoreError("SQLite integrity check failed")
            except StoreError:
                self.close()
                raise
            except (OSError, sqlite3.Error) as error:
                self.close()
                raise StoreError("cannot initialize Edge store") from error

    def close(self) -> None:
        with self._lock:
            if self._connection is not None:
                self._connection.close()
                self._connection = None
                self._transaction_depth = 0

    def integrity_check(self) -> bool:
        row = self._require_connection().execute("PRAGMA quick_check").fetchone()
        return row is not None and row[0] == "ok"

    @property
    def schema_version(self) -> int:
        row = self._require_connection().execute(
            "SELECT COALESCE(MAX(version), 0) FROM edge_schema_versions"
        ).fetchone()
        return int(row[0])

    @contextmanager
    def transaction(self) -> Iterator[None]:
        connection = self._require_connection()
        with self._lock:
            if self._transaction_depth:
                raise StoreError("nested transactions are not supported")
            self._transaction_depth = 1
            try:
                connection.execute("BEGIN IMMEDIATE")
                yield
                connection.execute("COMMIT")
            except BaseException:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise
            finally:
                self._transaction_depth = 0

    def append_journal(
        self, event_type: str, payload: Mapping[str, Any], *, aggregate_id: str | None = None
    ) -> int:
        if not event_type:
            raise ValueError("event_type is required")
        cursor = self._require_connection().execute(
            "INSERT INTO journal(event_type, aggregate_id, payload_json, created_at) VALUES (?, ?, ?, ?)",
            (event_type, aggregate_id, _canonical_json(payload), _utc_now()),
        )
        return int(cursor.lastrowid)

    def journal_events(self) -> Iterator[Mapping[str, Any]]:
        rows = self._require_connection().execute(
            "SELECT id, event_type, aggregate_id, payload_json, created_at FROM journal ORDER BY id"
        ).fetchall()
        for row in rows:
            yield {
                "id": int(row["id"]),
                "event_type": row["event_type"],
                "aggregate_id": row["aggregate_id"],
                "payload": json.loads(row["payload_json"]),
                "created_at": row["created_at"],
            }

    def register_command(self, command_uuid: str, payload: Mapping[str, Any]) -> Mapping[str, Any]:
        if not command_uuid:
            raise ValueError("command_uuid is required")
        payload_json = _canonical_json(payload)
        payload_hash = hashlib.sha256(payload_json.encode("ascii")).hexdigest()
        try:
            self._require_connection().execute(
                "INSERT INTO command_inbox(command_uuid, payload_hash, payload_json, status, received_at) "
                "VALUES (?, ?, ?, 'received', ?)",
                (command_uuid, payload_hash, payload_json, _utc_now()),
            )
        except sqlite3.IntegrityError:
            pass
        row = self._require_connection().execute(
            "SELECT command_uuid, payload_hash, payload_json, status, result_json, received_at "
            "FROM command_inbox WHERE command_uuid = ?",
            (command_uuid,),
        ).fetchone()
        if row is None:
            raise StoreError("command registration failed")
        if row["payload_hash"] != payload_hash or row["payload_json"] != payload_json:
            raise StoreError("command idempotency conflict")
        return _command_row(row)

    def transition_command(
        self, command_uuid: str, status: str, result: Mapping[str, Any] | None = None
    ) -> None:
        allowed_previous = {
            "accepted": {"received", "accepted"},
            "completed": {"received", "accepted", "completed"},
            "failed": {"received", "accepted", "failed"},
            "expired": {"received", "accepted", "expired"},
        }
        if status not in allowed_previous:
            raise ValueError("unsupported command status")
        row = self._require_connection().execute(
            "SELECT status, result_json FROM command_inbox WHERE command_uuid = ?",
            (command_uuid,),
        ).fetchone()
        if row is None:
            raise StoreError("unknown command_uuid")
        if row["status"] not in allowed_previous[status]:
            raise StoreError(f"invalid command transition {row['status']} -> {status}")
        result_json = _canonical_json(result) if result is not None else row["result_json"]
        if row["status"] in {"completed", "failed", "expired"}:
            if row["result_json"] != result_json:
                raise StoreError("conflicting terminal command evidence")
            return
        self._require_connection().execute(
            "UPDATE command_inbox SET status = ?, result_json = ? WHERE command_uuid = ?",
            (status, result_json, command_uuid),
        )

    def command_record(self, command_uuid: str) -> Mapping[str, Any] | None:
        row = self._require_connection().execute(
            "SELECT command_uuid, payload_hash, payload_json, status, result_json, received_at "
            "FROM command_inbox WHERE command_uuid = ?",
            (command_uuid,),
        ).fetchone()
        return None if row is None else _command_row(row)

    def command_attempt_count(self, command_uuid: str) -> int:
        return int(self.command_attempt_state(command_uuid)["dispatch_count"])

    def command_attempt_state(self, command_uuid: str) -> Mapping[str, Any]:
        rows = self._require_connection().execute(
            "SELECT event_type, payload_json FROM journal "
            "WHERE aggregate_id = ? AND event_type IN ('command.dispatch_attempt', 'command.query_attempt') "
            "ORDER BY id",
            (command_uuid,),
        ).fetchall()
        state: dict[str, Any] = {
            "dispatch_count": 0,
            "last_dispatch_uptime_ms": None,
            "query_count": 0,
            "last_query_uptime_ms": None,
        }
        for row in rows:
            payload = json.loads(row["payload_json"])
            prefix = "dispatch" if row["event_type"] == "command.dispatch_attempt" else "query"
            state[f"{prefix}_count"] += 1
            state[f"last_{prefix}_uptime_ms"] = payload.get("uptime_ms")
        return state

    def pending_commands(self, limit: int) -> Iterator[Mapping[str, Any]]:
        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000")
        rows = self._require_connection().execute(
            "SELECT command_uuid, payload_hash, payload_json, status, result_json, received_at "
            "FROM command_inbox WHERE status IN ('received', 'accepted') ORDER BY received_at, command_uuid LIMIT ?",
            (limit,),
        ).fetchall()
        for row in rows:
            yield _command_row(row)

    def enqueue_outbox(self, topic: str, payload: Mapping[str, Any], idempotency_key: str) -> int:
        if not topic or not idempotency_key:
            raise ValueError("topic and idempotency_key are required")
        try:
            cursor = self._require_connection().execute(
                "INSERT INTO outbox(topic, payload_json, idempotency_key, created_at) VALUES (?, ?, ?, ?)",
                (topic, _canonical_json(payload), idempotency_key, _utc_now()),
            )
        except sqlite3.IntegrityError:
            row = self._require_connection().execute(
                "SELECT id, topic, payload_json FROM outbox WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if row is None or row["topic"] != topic or row["payload_json"] != _canonical_json(payload):
                raise StoreError("outbox idempotency conflict") from None
            return int(row["id"])
        return int(cursor.lastrowid)

    def pending_outbox(self, limit: int) -> Iterator[Mapping[str, Any]]:
        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000")
        rows = self._require_connection().execute(
            "SELECT id, topic, payload_json, idempotency_key, attempts, created_at "
            "FROM outbox WHERE status = 'pending' ORDER BY id LIMIT ?",
            (limit,),
        ).fetchall()
        for row in rows:
            yield {
                "id": int(row["id"]),
                "topic": row["topic"],
                "payload": json.loads(row["payload_json"]),
                "idempotency_key": row["idempotency_key"],
                "attempts": int(row["attempts"]),
                "created_at": row["created_at"],
            }

    def mark_outbox_sent(self, item_id: int) -> None:
        cursor = self._require_connection().execute(
            "UPDATE outbox SET status = 'sent', attempts = attempts + 1, sent_at = ? "
            "WHERE id = ? AND status = 'pending'",
            (_utc_now(), item_id),
        )
        if cursor.rowcount != 1:
            raise StoreError("outbox item is absent or no longer pending")

    def _migrate(self) -> None:
        connection = self._require_connection()
        version_table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'edge_schema_versions'"
        ).fetchone()
        if version_table is not None:
            existing = connection.execute(
                "SELECT COALESCE(MAX(version), 0) FROM edge_schema_versions"
            ).fetchone()
            if int(existing[0]) > SCHEMA_VERSION:
                raise StoreError(f"unsupported Edge store schema version {existing[0]}")

        timestamp = _utc_now().replace("'", "''")
        script = (
            "BEGIN IMMEDIATE;\n"
            + _MIGRATION_1
            + f"\nINSERT OR IGNORE INTO edge_schema_versions(version, applied_at) "
            f"VALUES ({SCHEMA_VERSION}, '{timestamp}');\nCOMMIT;"
        )
        try:
            connection.executescript(script)
        except sqlite3.Error:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        if self.schema_version != SCHEMA_VERSION:
            raise StoreError(f"unsupported Edge store schema version {self.schema_version}")

    def _require_connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise StoreError("Edge store is not open")
        return self._connection


def _canonical_json(payload: Mapping[str, Any]) -> str:
    try:
        return json.dumps(payload, separators=(",", ":"), sort_keys=True, ensure_ascii=True, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError("payload must be JSON serializable") from error


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _command_row(row: sqlite3.Row) -> Mapping[str, Any]:
    return {
        "command_uuid": row["command_uuid"],
        "payload_hash": row["payload_hash"],
        "payload": json.loads(row["payload_json"]),
        "status": row["status"],
        "result": None if row["result_json"] is None else json.loads(row["result_json"]),
        "received_at": row["received_at"],
    }
