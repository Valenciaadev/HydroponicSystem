"""Small durable Edge journal/outbox store with explicit migrations."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from threading import RLock
from typing import Any

from ...domain.errors import StoreError
from ...security import (
    InsecurePermissionsError,
    prepare_private_database,
    protect_private_files,
)


SCHEMA_VERSION = 4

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

_MIGRATION_2 = """
CREATE TABLE IF NOT EXISTS telemetry_batches (
    boot_id TEXT NOT NULL,
    batch_seq INTEGER NOT NULL CHECK (batch_seq BETWEEN 0 AND 4294967295),
    edge_session TEXT NOT NULL,
    batch_size INTEGER NOT NULL CHECK (batch_size = 6),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'complete', 'partial')),
    first_observed_at TEXT NOT NULL,
    last_observed_at TEXT NOT NULL,
    closed_at TEXT,
    PRIMARY KEY (boot_id, batch_seq)
);
CREATE TABLE IF NOT EXISTS telemetry_samples (
    boot_id TEXT NOT NULL,
    batch_seq INTEGER NOT NULL,
    sample_index INTEGER NOT NULL CHECK (sample_index BETWEEN 0 AND 5),
    sensor_key TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    PRIMARY KEY (boot_id, batch_seq, sample_index),
    UNIQUE (boot_id, batch_seq, sensor_key),
    FOREIGN KEY (boot_id, batch_seq) REFERENCES telemetry_batches(boot_id, batch_seq)
);
CREATE INDEX IF NOT EXISTS idx_telemetry_batches_open
    ON telemetry_batches(status, first_observed_at, boot_id, batch_seq);
"""

_MIGRATION_3 = """
CREATE TABLE IF NOT EXISTS mqtt_inbox (
    message_id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    payload BLOB NOT NULL,
    schema_name TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'received'
        CHECK (status IN ('received', 'handed_off', 'pending_calibration', 'expired', 'rejected')),
    received_at TEXT NOT NULL,
    updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_mqtt_inbox_pending
    ON mqtt_inbox(status, received_at, message_id);
"""

_MIGRATION_4 = """
ALTER TABLE outbox ADD COLUMN next_attempt_at TEXT;
ALTER TABLE outbox ADD COLUMN last_error_code TEXT;
ALTER TABLE outbox ADD COLUMN receipt_status TEXT
    CHECK (receipt_status IN ('accepted', 'duplicate', 'rejected'));
ALTER TABLE outbox ADD COLUMN receipt_json TEXT;
ALTER TABLE outbox ADD COLUMN terminal_at TEXT;
CREATE INDEX IF NOT EXISTS idx_outbox_due
    ON outbox(status, next_attempt_at, id);
"""

_MIGRATIONS = {1: _MIGRATION_1, 2: _MIGRATION_2, 3: _MIGRATION_3, 4: _MIGRATION_4}


class SQLiteEventStore:
    def __init__(self, database_path: Path, *, private: bool = False):
        self._path = database_path
        self._private = private
        self._connection: sqlite3.Connection | None = None
        self._lock = RLock()
        self._transaction_depth = 0

    def open(self) -> None:
        with self._lock:
            if self._connection is not None:
                return
            try:
                if self._private:
                    prepare_private_database(self._path)
                else:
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
                if self._private:
                    protect_private_files(
                        (
                            self._path,
                            Path(f"{self._path}-wal"),
                            Path(f"{self._path}-shm"),
                        )
                    )
                if not self.integrity_check():
                    raise StoreError("SQLite integrity check failed")
            except StoreError:
                self.close()
                raise
            except (OSError, sqlite3.Error, InsecurePermissionsError) as error:
                self.close()
                message = (
                    "Edge store permissions are insecure"
                    if isinstance(error, InsecurePermissionsError)
                    else "cannot initialize Edge store"
                )
                raise StoreError(message) from error

    def close(self) -> None:
        with self._lock:
            if self._connection is not None:
                self._connection.close()
                self._connection = None
                self._transaction_depth = 0

    def integrity_check(self) -> bool:
        row = self._execute("PRAGMA quick_check").fetchone()
        return row is not None and row[0] == "ok"

    @property
    def schema_version(self) -> int:
        row = self._execute(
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
                self._execute("BEGIN IMMEDIATE")
                yield
                self._execute("COMMIT")
            except BaseException:
                if connection.in_transaction:
                    try:
                        connection.execute("ROLLBACK")
                    except sqlite3.Error as error:
                        raise StoreError("Edge store rollback failed") from error
                raise
            finally:
                self._transaction_depth = 0

    def append_journal(
        self, event_type: str, payload: Mapping[str, Any], *, aggregate_id: str | None = None
    ) -> int:
        if not event_type:
            raise ValueError("event_type is required")
        cursor = self._execute(
            "INSERT INTO journal(event_type, aggregate_id, payload_json, created_at) VALUES (?, ?, ?, ?)",
            (event_type, aggregate_id, _canonical_json(payload), _utc_now()),
        )
        return int(cursor.lastrowid)

    def journal_events(
        self,
        *,
        aggregate_id: str | None = None,
        event_type: str | None = None,
        limit: int | None = None,
    ) -> Iterator[Mapping[str, Any]]:
        if aggregate_id is not None and (
            not isinstance(aggregate_id, str) or not aggregate_id
        ):
            raise ValueError("aggregate_id must be a nonempty string when present")
        if event_type is not None and (
            not isinstance(event_type, str) or not event_type
        ):
            raise ValueError("event_type must be a nonempty string when present")
        if limit is not None and (type(limit) is not int or not 1 <= limit <= 1000):
            raise ValueError("limit must be between 1 and 1000")

        clauses: list[str] = []
        parameters: list[Any] = []
        if aggregate_id is not None:
            clauses.append("aggregate_id = ?")
            parameters.append(aggregate_id)
        if event_type is not None:
            clauses.append("event_type = ?")
            parameters.append(event_type)
        where = "" if not clauses else " WHERE " + " AND ".join(clauses)
        order = " ORDER BY id" if limit is None else " ORDER BY id DESC LIMIT ?"
        if limit is not None:
            parameters.append(limit)
        rows = self._execute(
            "SELECT id, event_type, aggregate_id, payload_json, created_at FROM journal"
            + where
            + order,
            tuple(parameters),
        ).fetchall()
        if limit is not None:
            rows = list(reversed(rows))
        for row in rows:
            yield {
                "id": int(row["id"]),
                "event_type": row["event_type"],
                "aggregate_id": row["aggregate_id"],
                "payload": json.loads(row["payload_json"]),
                "created_at": row["created_at"],
            }

    def operational_metrics(self) -> Mapping[str, Any]:
        """Return bounded, low-cardinality counters derived from durable state."""

        def grouped(table: str, column: str) -> dict[str, int]:
            rows = self._execute(
                f"SELECT {column}, COUNT(*) AS item_count FROM {table} "
                f"WHERE {column} IS NOT NULL GROUP BY {column}"
            ).fetchall()
            return {
                str(row[column]): int(row["item_count"])
                for row in rows
            }

        totals = self._execute(
            "SELECT "
            "(SELECT COUNT(*) FROM journal) AS journal_total, "
            "(SELECT COUNT(*) FROM command_inbox) AS commands_total, "
            "(SELECT COUNT(*) FROM mqtt_inbox) AS mqtt_messages_total, "
            "(SELECT COUNT(*) FROM telemetry_batches) AS telemetry_batches_total, "
            "(SELECT COUNT(*) FROM telemetry_samples) AS telemetry_samples_total, "
            "(SELECT COUNT(*) FROM outbox) AS outbox_total, "
            "(SELECT COUNT(*) FROM outbox WHERE status = 'pending' AND attempts > 0) "
            "AS outbox_retrying"
        ).fetchone()
        if totals is None:
            raise StoreError("cannot derive Edge operational metrics")
        return {
            "journal_total": int(totals["journal_total"]),
            "commands_total": int(totals["commands_total"]),
            "commands_by_status": grouped("command_inbox", "status"),
            "mqtt_messages_total": int(totals["mqtt_messages_total"]),
            "mqtt_messages_by_status": grouped("mqtt_inbox", "status"),
            "telemetry_batches_total": int(totals["telemetry_batches_total"]),
            "telemetry_batches_by_status": grouped("telemetry_batches", "status"),
            "telemetry_samples_total": int(totals["telemetry_samples_total"]),
            "outbox_total": int(totals["outbox_total"]),
            "outbox_by_status": grouped("outbox", "status"),
            "outbox_receipts_by_status": grouped("outbox", "receipt_status"),
            "outbox_retrying": int(totals["outbox_retrying"]),
        }

    def register_command(self, command_uuid: str, payload: Mapping[str, Any]) -> Mapping[str, Any]:
        if not command_uuid:
            raise ValueError("command_uuid is required")
        payload_json = _canonical_json(payload)
        payload_hash = hashlib.sha256(payload_json.encode("ascii")).hexdigest()
        try:
            self._execute(
                "INSERT INTO command_inbox(command_uuid, payload_hash, payload_json, status, received_at) "
                "VALUES (?, ?, ?, 'received', ?)",
                (command_uuid, payload_hash, payload_json, _utc_now()),
                allow_integrity_error=True,
            )
        except sqlite3.IntegrityError:
            pass
        row = self._execute(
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
        row = self._execute(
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
        self._execute(
            "UPDATE command_inbox SET status = ?, result_json = ? WHERE command_uuid = ?",
            (status, result_json, command_uuid),
        )

    def command_record(self, command_uuid: str) -> Mapping[str, Any] | None:
        row = self._execute(
            "SELECT command_uuid, payload_hash, payload_json, status, result_json, received_at "
            "FROM command_inbox WHERE command_uuid = ?",
            (command_uuid,),
        ).fetchone()
        return None if row is None else _command_row(row)

    def command_attempt_count(self, command_uuid: str) -> int:
        return int(self.command_attempt_state(command_uuid)["dispatch_count"])

    def command_attempt_state(self, command_uuid: str) -> Mapping[str, Any]:
        rows = self._execute(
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
        rows = self._execute(
            "SELECT command_uuid, payload_hash, payload_json, status, result_json, received_at "
            "FROM command_inbox WHERE status IN ('received', 'accepted') ORDER BY received_at, command_uuid LIMIT ?",
            (limit,),
        ).fetchall()
        for row in rows:
            yield _command_row(row)

    def register_mqtt_message(
        self,
        message_id: str,
        topic: str,
        payload: bytes,
        schema_name: str,
        expires_at: str,
    ) -> Mapping[str, Any]:
        if not all(isinstance(value, str) and value for value in (message_id, topic, schema_name, expires_at)):
            raise ValueError("MQTT inbox metadata is required")
        if not isinstance(payload, bytes) or not payload:
            raise ValueError("MQTT inbox payload must be nonempty bytes")
        payload_hash = hashlib.sha256(payload).hexdigest()
        inserted = True
        try:
            self._execute(
                "INSERT INTO mqtt_inbox(message_id, topic, payload_hash, payload, schema_name, "
                "expires_at, status, received_at) VALUES (?, ?, ?, ?, ?, ?, 'received', ?)",
                (message_id, topic, payload_hash, payload, schema_name, expires_at, _utc_now()),
                allow_integrity_error=True,
            )
        except sqlite3.IntegrityError:
            inserted = False
        row = self._execute(
            "SELECT message_id, topic, payload_hash, payload, schema_name, expires_at, status, "
            "received_at, updated_at FROM mqtt_inbox WHERE message_id = ?",
            (message_id,),
        ).fetchone()
        if row is None:
            raise StoreError("MQTT inbox registration failed")
        if (
            row["topic"] != topic
            or row["payload_hash"] != payload_hash
            or bytes(row["payload"]) != payload
            or row["schema_name"] != schema_name
            or row["expires_at"] != expires_at
        ):
            return {"message_id": message_id, "disposition": "conflict"}
        return {**_mqtt_row(row), "disposition": "inserted" if inserted else "duplicate"}

    def mqtt_message_record(self, message_id: str) -> Mapping[str, Any] | None:
        row = self._execute(
            "SELECT message_id, topic, payload_hash, payload, schema_name, expires_at, status, "
            "received_at, updated_at FROM mqtt_inbox WHERE message_id = ?",
            (message_id,),
        ).fetchone()
        return None if row is None else _mqtt_row(row)

    def pending_mqtt_messages(self, limit: int) -> Iterator[Mapping[str, Any]]:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        rows = self._execute(
            "SELECT message_id, topic, payload_hash, payload, schema_name, expires_at, status, "
            "received_at, updated_at FROM mqtt_inbox WHERE status = 'received' "
            "ORDER BY received_at, message_id LIMIT ?",
            (limit,),
        ).fetchall()
        for row in rows:
            yield _mqtt_row(row)

    def transition_mqtt_message(self, message_id: str, status: str) -> None:
        allowed = {
            "handed_off": {"received", "handed_off"},
            "pending_calibration": {"received", "pending_calibration"},
            "expired": {"received", "expired"},
            "rejected": {"received", "rejected"},
        }
        if status not in allowed:
            raise ValueError("unsupported MQTT inbox status")
        row = self._execute(
            "SELECT status FROM mqtt_inbox WHERE message_id = ?", (message_id,)
        ).fetchone()
        if row is None:
            raise StoreError("unknown MQTT message_id")
        if row["status"] not in allowed[status]:
            raise StoreError(f"invalid MQTT inbox transition {row['status']} -> {status}")
        if row["status"] == status:
            return
        self._execute(
            "UPDATE mqtt_inbox SET status = ?, updated_at = ? WHERE message_id = ?",
            (status, _utc_now(), message_id),
        )

    def register_telemetry_sample(
        self, payload: Mapping[str, Any], observed_at: str
    ) -> Mapping[str, Any]:
        boot_id = payload.get("boot_id")
        edge_session = payload.get("edge_session")
        batch_seq = payload.get("batch_seq")
        batch_size = payload.get("batch_size")
        sample_index = payload.get("index")
        sensor_key = payload.get("sensor_key")
        if not isinstance(boot_id, str) or not boot_id:
            raise ValueError("telemetry boot_id is required")
        if not isinstance(edge_session, str) or not edge_session:
            raise ValueError("telemetry edge_session is required")
        if type(batch_seq) is not int or not 0 <= batch_seq <= 0xFFFFFFFF:
            raise ValueError("telemetry batch_seq is invalid")
        if type(batch_size) is not int or batch_size != 6:
            raise ValueError("protocol v1 telemetry batch_size must be 6")
        if type(sample_index) is not int or not 0 <= sample_index < batch_size:
            raise ValueError("telemetry sample index is invalid")
        if not isinstance(sensor_key, str) or not sensor_key or not observed_at:
            raise ValueError("telemetry sensor_key and observed_at are required")

        payload_json = _canonical_json(payload)
        semantic_payload = dict(payload)
        semantic_payload.pop("edge_session", None)
        payload_hash = hashlib.sha256(_canonical_json(semantic_payload).encode("ascii")).hexdigest()
        self._execute(
            "INSERT INTO telemetry_batches(boot_id, batch_seq, edge_session, batch_size, "
            "first_observed_at, last_observed_at) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(boot_id, batch_seq) DO NOTHING",
            (boot_id, batch_seq, edge_session, batch_size, observed_at, observed_at),
        )
        batch = self._execute(
            "SELECT batch_size, status FROM telemetry_batches WHERE boot_id = ? AND batch_seq = ?",
            (boot_id, batch_seq),
        ).fetchone()
        if batch is None or int(batch["batch_size"]) != batch_size:
            return {"disposition": "conflict"}

        existing = self._execute(
            "SELECT payload_hash FROM telemetry_samples "
            "WHERE boot_id = ? AND batch_seq = ? AND sample_index = ?",
            (boot_id, batch_seq, sample_index),
        ).fetchone()
        if existing is not None:
            return {
                "disposition": "duplicate" if existing["payload_hash"] == payload_hash else "conflict"
            }
        if batch["status"] != "open":
            return {"disposition": "late", "status": batch["status"]}
        try:
            self._execute(
                "INSERT INTO telemetry_samples(boot_id, batch_seq, sample_index, sensor_key, "
                "payload_hash, payload_json, observed_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (boot_id, batch_seq, sample_index, sensor_key, payload_hash, payload_json, observed_at),
                allow_integrity_error=True,
            )
        except sqlite3.IntegrityError:
            return {"disposition": "conflict"}
        self._execute(
            "UPDATE telemetry_batches SET last_observed_at = ? "
            "WHERE boot_id = ? AND batch_seq = ?",
            (observed_at, boot_id, batch_seq),
        )
        count = self._execute(
            "SELECT COUNT(*) FROM telemetry_samples WHERE boot_id = ? AND batch_seq = ?",
            (boot_id, batch_seq),
        ).fetchone()
        return {"disposition": "inserted", "received_count": int(count[0])}

    def open_telemetry_batches(self, limit: int) -> Iterator[Mapping[str, Any]]:
        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000")
        rows = self._execute(
            "SELECT boot_id, batch_seq, edge_session, batch_size, first_observed_at, "
            "last_observed_at FROM telemetry_batches WHERE status = 'open' "
            "ORDER BY first_observed_at, boot_id, batch_seq LIMIT ?",
            (limit,),
        ).fetchall()
        for row in rows:
            yield {
                "boot_id": row["boot_id"],
                "batch_seq": int(row["batch_seq"]),
                "edge_session": row["edge_session"],
                "batch_size": int(row["batch_size"]),
                "first_observed_at": row["first_observed_at"],
                "last_observed_at": row["last_observed_at"],
            }

    def close_telemetry_batch(
        self, boot_id: str, batch_seq: int, status: str, closed_at: str
    ) -> Mapping[str, Any]:
        if status not in {"complete", "partial"}:
            raise ValueError("unsupported telemetry batch status")
        batch = self._execute(
            "SELECT edge_session, batch_size, status, first_observed_at, last_observed_at, closed_at "
            "FROM telemetry_batches WHERE boot_id = ? AND batch_seq = ?",
            (boot_id, batch_seq),
        ).fetchone()
        if batch is None:
            raise StoreError("unknown telemetry batch")
        samples = self._execute(
            "SELECT sample_index, sensor_key, payload_json FROM telemetry_samples "
            "WHERE boot_id = ? AND batch_seq = ? ORDER BY sample_index",
            (boot_id, batch_seq),
        ).fetchall()
        if status == "complete" and len(samples) != int(batch["batch_size"]):
            raise StoreError("incomplete telemetry batch cannot be closed as complete")
        if batch["status"] == "open":
            self._execute(
                "UPDATE telemetry_batches SET status = ?, closed_at = ? "
                "WHERE boot_id = ? AND batch_seq = ? AND status = 'open'",
                (status, closed_at, boot_id, batch_seq),
            )
            final_status = status
            final_closed_at = closed_at
        else:
            final_status = str(batch["status"])
            final_closed_at = batch["closed_at"]
            if final_status != status:
                raise StoreError("telemetry batch already has a different terminal status")
        indices = [int(row["sample_index"]) for row in samples]
        return {
            "boot_id": boot_id,
            "batch_seq": batch_seq,
            "edge_session": batch["edge_session"],
            "batch_size": int(batch["batch_size"]),
            "status": final_status,
            "received_count": len(samples),
            "received_indices": indices,
            "missing_indices": [index for index in range(int(batch["batch_size"])) if index not in indices],
            "sensor_statuses": [
                {
                    "index": int(row["sample_index"]),
                    "sensor_key": row["sensor_key"],
                    "status": json.loads(row["payload_json"])["status"],
                }
                for row in samples
            ],
            "first_observed_at": batch["first_observed_at"],
            "last_observed_at": batch["last_observed_at"],
            "closed_at": final_closed_at,
        }

    def telemetry_batch_record(
        self, boot_id: str, batch_seq: int
    ) -> Mapping[str, Any] | None:
        row = self._execute(
            "SELECT boot_id, batch_seq, edge_session, batch_size, status, first_observed_at, "
            "last_observed_at, closed_at FROM telemetry_batches "
            "WHERE boot_id = ? AND batch_seq = ?",
            (boot_id, batch_seq),
        ).fetchone()
        if row is None:
            return None
        samples = self._execute(
            "SELECT payload_json FROM telemetry_samples WHERE boot_id = ? AND batch_seq = ? "
            "ORDER BY sample_index",
            (boot_id, batch_seq),
        ).fetchall()
        return {
            "boot_id": row["boot_id"],
            "batch_seq": int(row["batch_seq"]),
            "edge_session": row["edge_session"],
            "batch_size": int(row["batch_size"]),
            "status": row["status"],
            "first_observed_at": row["first_observed_at"],
            "last_observed_at": row["last_observed_at"],
            "closed_at": row["closed_at"],
            "readings": [json.loads(sample["payload_json"]) for sample in samples],
        }

    def enqueue_outbox(self, topic: str, payload: Mapping[str, Any], idempotency_key: str) -> int:
        if not topic or not idempotency_key:
            raise ValueError("topic and idempotency_key are required")
        try:
            cursor = self._execute(
                "INSERT INTO outbox(topic, payload_json, idempotency_key, created_at) VALUES (?, ?, ?, ?)",
                (topic, _canonical_json(payload), idempotency_key, _utc_now()),
                allow_integrity_error=True,
            )
        except sqlite3.IntegrityError:
            row = self._execute(
                "SELECT id, topic, payload_json FROM outbox WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if row is None or row["topic"] != topic or row["payload_json"] != _canonical_json(payload):
                raise StoreError("outbox idempotency conflict") from None
            return int(row["id"])
        return int(cursor.lastrowid)

    def pending_outbox(
        self, limit: int, *, due_at: str | None = None
    ) -> Iterator[Mapping[str, Any]]:
        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000")
        if due_at is not None and (not isinstance(due_at, str) or not due_at):
            raise ValueError("due_at must be a nonempty timestamp when present")
        due_clause = "" if due_at is None else "AND (next_attempt_at IS NULL OR next_attempt_at <= ?) "
        parameters: tuple[Any, ...] = (limit,) if due_at is None else (due_at, limit)
        rows = self._execute(
            "SELECT id, topic, payload_json, idempotency_key, attempts, created_at, "
            "next_attempt_at, last_error_code, receipt_status, receipt_json, terminal_at "
            "FROM outbox WHERE status = 'pending' " + due_clause + "ORDER BY id LIMIT ?",
            parameters,
        ).fetchall()
        for row in rows:
            yield {
                "id": int(row["id"]),
                "topic": row["topic"],
                "payload": json.loads(row["payload_json"]),
                "idempotency_key": row["idempotency_key"],
                "attempts": int(row["attempts"]),
                "created_at": row["created_at"],
                "next_attempt_at": row["next_attempt_at"],
                "last_error_code": row["last_error_code"],
            }

    def outbox_record(self, item_id: int) -> Mapping[str, Any] | None:
        row = self._execute(
            "SELECT id, topic, payload_json, idempotency_key, status, attempts, created_at, "
            "next_attempt_at, last_error_code, receipt_status, receipt_json, terminal_at "
            "FROM outbox WHERE id = ?",
            (item_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "id": int(row["id"]),
            "topic": row["topic"],
            "payload": json.loads(row["payload_json"]),
            "idempotency_key": row["idempotency_key"],
            "status": row["status"],
            "attempts": int(row["attempts"]),
            "created_at": row["created_at"],
            "next_attempt_at": row["next_attempt_at"],
            "last_error_code": row["last_error_code"],
            "receipt_status": row["receipt_status"],
            "receipt": None if row["receipt_json"] is None else json.loads(row["receipt_json"]),
            "terminal_at": row["terminal_at"],
        }

    def mark_outbox_sent(self, item_id: int) -> None:
        cursor = self._execute(
            "UPDATE outbox SET status = 'sent', sent_at = ? "
            "WHERE id = ? AND status = 'pending'",
            (_utc_now(), item_id),
        )
        if cursor.rowcount != 1:
            raise StoreError("outbox item is absent or no longer pending")

    def record_outbox_attempts(self, item_ids: Sequence[int]) -> None:
        if not item_ids:
            return
        if any(type(item_id) is not int or item_id < 1 for item_id in item_ids):
            raise ValueError("outbox item ids must be positive integers")
        if len(set(item_ids)) != len(item_ids):
            raise ValueError("outbox item ids must be unique")
        placeholders = ",".join("?" for _ in item_ids)
        cursor = self._execute(
            f"UPDATE outbox SET attempts = attempts + 1 "
            f"WHERE status = 'pending' AND id IN ({placeholders})",
            tuple(item_ids),
        )
        if cursor.rowcount != len(item_ids):
            raise StoreError("one or more outbox items are absent or no longer pending")

    def defer_outbox(
        self, item_ids: Sequence[int], *, next_attempt_at: str, error_code: str
    ) -> None:
        if not item_ids:
            return
        if any(type(item_id) is not int or item_id < 1 for item_id in item_ids):
            raise ValueError("outbox item ids must be positive integers")
        if len(set(item_ids)) != len(item_ids):
            raise ValueError("outbox item ids must be unique")
        if not next_attempt_at or not error_code:
            raise ValueError("retry timestamp and error code are required")
        placeholders = ",".join("?" for _ in item_ids)
        cursor = self._execute(
            f"UPDATE outbox SET next_attempt_at = ?, last_error_code = ? "
            f"WHERE status = 'pending' AND id IN ({placeholders})",
            (next_attempt_at, error_code, *item_ids),
        )
        if cursor.rowcount != len(item_ids):
            raise StoreError("one or more outbox items are absent or no longer pending")

    def record_outbox_receipt(
        self, item_id: int, receipt: Mapping[str, Any]
    ) -> None:
        if type(item_id) is not int or item_id < 1:
            raise ValueError("outbox item id must be a positive integer")
        status = receipt.get("status")
        if status not in {"accepted", "duplicate", "rejected"}:
            raise ValueError("unsupported sync receipt status")
        received_at = receipt.get("received_at")
        if not isinstance(received_at, str) or not received_at:
            raise ValueError("sync receipt timestamp is required")
        receipt_json = _canonical_json(receipt)
        row = self._execute(
            "SELECT status, receipt_json FROM outbox WHERE id = ?", (item_id,)
        ).fetchone()
        if row is None:
            raise StoreError("unknown outbox item")
        if row["status"] == "sent":
            if row["receipt_json"] != receipt_json:
                raise StoreError("conflicting terminal sync receipt")
            return
        cursor = self._execute(
            "UPDATE outbox SET status = 'sent', receipt_status = ?, receipt_json = ?, "
            "terminal_at = ?, next_attempt_at = NULL, last_error_code = NULL "
            "WHERE id = ? AND status = 'pending'",
            (status, receipt_json, received_at, item_id),
        )
        if cursor.rowcount != 1:
            raise StoreError("outbox item is no longer pending")

    def metadata(self, key: str) -> str | None:
        if not isinstance(key, str) or not key:
            raise ValueError("metadata key is required")
        row = self._execute("SELECT value FROM metadata WHERE key = ?", (key,)).fetchone()
        return None if row is None else str(row["value"])

    def set_metadata(self, key: str, value: str) -> None:
        if not isinstance(key, str) or not key:
            raise ValueError("metadata key is required")
        if not isinstance(value, str) or not value:
            raise ValueError("metadata value is required")
        self._execute(
            "INSERT INTO metadata(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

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

        existing_version = 0
        if version_table is not None:
            existing_version = int(existing[0])
        for version in range(existing_version + 1, SCHEMA_VERSION + 1):
            timestamp = _utc_now().replace("'", "''")
            script = (
                "BEGIN IMMEDIATE;\n"
                + _MIGRATIONS[version]
                + f"\nINSERT INTO edge_schema_versions(version, applied_at) "
                f"VALUES ({version}, '{timestamp}');\nCOMMIT;"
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

    def _execute(
        self,
        statement: str,
        parameters: Sequence[Any] = (),
        *,
        allow_integrity_error: bool = False,
    ) -> sqlite3.Cursor:
        """Execute one operation without leaking sqlite-specific failures."""

        try:
            return self._require_connection().execute(statement, parameters)
        except sqlite3.IntegrityError as error:
            if allow_integrity_error:
                raise
            raise StoreError("Edge store operation failed") from error
        except sqlite3.Error as error:
            raise StoreError("Edge store operation failed") from error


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


def _mqtt_row(row: sqlite3.Row) -> Mapping[str, Any]:
    return {
        "message_id": row["message_id"],
        "topic": row["topic"],
        "payload_hash": row["payload_hash"],
        "payload": bytes(row["payload"]),
        "schema": row["schema_name"],
        "expires_at": row["expires_at"],
        "status": row["status"],
        "received_at": row["received_at"],
        "updated_at": row["updated_at"],
    }
