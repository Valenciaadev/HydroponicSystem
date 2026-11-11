"""Small durable Edge journal/outbox store with explicit migrations."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from threading import RLock
from typing import Any, TYPE_CHECKING

from ...domain.errors import ProtocolViolation, StoreError
from ...domain.automations import (
    REVISION_KEY, occurrence_id, parse_calendar_utc, validate_definition, validate_revision,
)
from ...domain.local_recovery import RecoveryCredential, RecoveryGuard, parse_utc
from ...domain.local_policies import (
    PAGE_SIZE, MAX_DEFINITION_BYTES, PolicyRevisionChanged, validate_page_request,
)
from ...domain.command_registration import LOCAL_ORIGINS, OUTBOX_TOPIC, contract_for, intent_hash, registration_key, validate_receipt
from ...domain import control_authority as authority
from ...domain import automation_policy_omission as policy_omission
from ...security import (
    InsecurePermissionsError,
    prepare_private_database,
    protect_private_files,
)

if TYPE_CHECKING:
    from ...domain.automation_planning import AutomationCursor


SCHEMA_VERSION = 16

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

_MIGRATION_5 = """
ALTER TABLE command_inbox ADD COLUMN origin TEXT NOT NULL DEFAULT 'external'
    CHECK (origin IN ('external', 'smart_rule'));
ALTER TABLE command_inbox ADD COLUMN actuator_key TEXT;

CREATE TABLE smart_rules_local (
    rule_uuid TEXT PRIMARY KEY,
    version INTEGER NOT NULL CHECK (version > 0),
    definition_hash TEXT NOT NULL,
    definition_json TEXT NOT NULL,
    is_enabled INTEGER NOT NULL CHECK (is_enabled IN (0, 1)),
    updated_at TEXT NOT NULL
);
CREATE INDEX idx_smart_rules_local_enabled
    ON smart_rules_local(is_enabled, rule_uuid);

CREATE TABLE smart_rule_runtime (
    rule_uuid TEXT PRIMARY KEY,
    rule_version INTEGER NOT NULL CHECK (rule_version > 0),
    is_active INTEGER NOT NULL DEFAULT 0 CHECK (is_active IN (0, 1)),
    last_evidence_key TEXT,
    last_activated_at TEXT,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (rule_uuid) REFERENCES smart_rules_local(rule_uuid) ON DELETE CASCADE
);

CREATE TABLE actuator_authority_holds (
    actuator_key TEXT PRIMARY KEY,
    command_uuid TEXT NOT NULL,
    hold_until TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE reported_states (
    actuator_key TEXT PRIMARY KEY,
    state INTEGER NOT NULL CHECK (state IN (0, 1)),
    basis TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    command_uuid TEXT
);

CREATE TABLE smart_rule_intents (
    actuator_key TEXT PRIMARY KEY,
    target_state INTEGER NOT NULL CHECK (target_state IN (0, 1)),
    command_uuid TEXT NOT NULL UNIQUE,
    rule_uuid TEXT NOT NULL,
    rule_version INTEGER NOT NULL CHECK (rule_version > 0),
    evidence_key TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    FOREIGN KEY (rule_uuid) REFERENCES smart_rules_local(rule_uuid) ON DELETE CASCADE
);
"""

_MIGRATION_6 = """
ALTER TABLE reported_states ADD COLUMN boot_id TEXT;
ALTER TABLE reported_states ADD COLUMN edge_session TEXT;
ALTER TABLE reported_states ADD COLUMN uptime_ms INTEGER
    CHECK (uptime_ms IS NULL OR uptime_ms BETWEEN 0 AND 4294967295);
ALTER TABLE reported_states ADD COLUMN frame_seq INTEGER
    CHECK (frame_seq IS NULL OR frame_seq BETWEEN 0 AND 4294967295);
"""

_MIGRATION_7 = """
CREATE TABLE local_recovery (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    principal_uuid TEXT NOT NULL CHECK (length(principal_uuid) = 36),
    generation TEXT NOT NULL CHECK (length(generation) = 36),
    profile TEXT NOT NULL CHECK (profile = 'scrypt-64m-v1'),
    salt BLOB NOT NULL CHECK (typeof(salt) = 'blob' AND length(salt) = 16),
    verifier BLOB NOT NULL CHECK (typeof(verifier) = 'blob' AND length(verifier) = 32),
    changed_at TEXT NOT NULL,
    failures_json TEXT NOT NULL DEFAULT '[]' CHECK (length(failures_json) <= 256),
    blocked_until TEXT
);
"""

_MIGRATION_8 = """
ALTER TABLE outbox ADD COLUMN command_uuid TEXT;
CREATE INDEX idx_outbox_command ON outbox(command_uuid, topic, status);
CREATE INDEX idx_outbox_topic_due ON outbox(topic, status, next_attempt_at, id);
"""

_MIGRATION_9 = """
CREATE TABLE command_inbox_v9 (
    command_uuid TEXT PRIMARY KEY,
    payload_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('received', 'accepted', 'completed', 'failed', 'expired')),
    result_json TEXT,
    received_at TEXT NOT NULL,
    expires_at TEXT,
    origin TEXT NOT NULL DEFAULT 'external' CHECK (origin IN ('external', 'smart_rule', 'local_recovery')),
    actuator_key TEXT
);
INSERT INTO command_inbox_v9 SELECT command_uuid, payload_hash, payload_json, status,
    result_json, received_at, expires_at, origin, actuator_key FROM command_inbox;
DROP TABLE command_inbox;
ALTER TABLE command_inbox_v9 RENAME TO command_inbox;
CREATE TABLE control_authority_changes (
    change_uuid TEXT PRIMARY KEY,
    site_key TEXT NOT NULL,
    device_key TEXT NOT NULL,
    actuator_key TEXT NOT NULL CHECK (actuator_key IN ('water_pump', 'led_lamp', 'fan')),
    previous_change_uuid TEXT REFERENCES control_authority_changes(change_uuid),
    command_uuid TEXT UNIQUE REFERENCES command_inbox(command_uuid),
    payload_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    outbox_id INTEGER NOT NULL UNIQUE REFERENCES outbox(id)
);
CREATE TABLE control_authority_heads (
    site_key TEXT NOT NULL,
    device_key TEXT NOT NULL,
    actuator_key TEXT NOT NULL,
    change_uuid TEXT NOT NULL REFERENCES control_authority_changes(change_uuid),
    PRIMARY KEY (site_key, device_key, actuator_key)
);
"""

_MIGRATION_10 = """
CREATE TABLE automation_definitions_local (
    rule_uuid TEXT PRIMARY KEY,
    version INTEGER NOT NULL CHECK (version BETWEEN 1 AND 4294967295),
    payload_hash TEXT NOT NULL CHECK (length(payload_hash) = 64),
    payload_json TEXT NOT NULL,
    is_active INTEGER NOT NULL CHECK (is_active IN (0, 1)),
    installed_at TEXT NOT NULL
);
"""

_MIGRATION_11 = """
CREATE TABLE automation_occurrences_local (
    execution_uuid TEXT PRIMARY KEY,
    rule_uuid TEXT NOT NULL REFERENCES automation_definitions_local(rule_uuid),
    rule_version INTEGER NOT NULL CHECK (rule_version BETWEEN 1 AND 4294967295),
    scheduled_for TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    status_key TEXT NOT NULL CHECK (status_key IN ('recorded', 'skipped')),
    snapshot_revision TEXT NOT NULL CHECK (length(snapshot_revision) = 64),
    definition_hash TEXT NOT NULL CHECK (length(definition_hash) = 64),
    definition_json TEXT NOT NULL,
    UNIQUE (rule_uuid, scheduled_for)
);
"""

_MIGRATION_12 = """
CREATE TABLE automation_cursors_local (
    rule_uuid TEXT PRIMARY KEY REFERENCES automation_definitions_local(rule_uuid),
    rule_version INTEGER NOT NULL CHECK (rule_version BETWEEN 1 AND 4294967295),
    definition_hash TEXT NOT NULL CHECK (length(definition_hash) = 64),
    initialized_at TEXT NOT NULL,
    next_due_at TEXT,
    last_advanced_at TEXT NOT NULL
);
CREATE INDEX automation_cursors_due ON automation_cursors_local(next_due_at)
    WHERE next_due_at IS NOT NULL;
"""

_MIGRATION_13 = """
CREATE TABLE command_inbox_v13 (
    command_uuid TEXT PRIMARY KEY,
    payload_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('received', 'accepted', 'completed', 'failed', 'expired')),
    result_json TEXT,
    received_at TEXT NOT NULL,
    expires_at TEXT,
    origin TEXT NOT NULL DEFAULT 'external' CHECK (origin IN ('external', 'smart_rule', 'local_recovery', 'automation')),
    actuator_key TEXT
);
INSERT INTO command_inbox_v13 SELECT command_uuid, payload_hash, payload_json, status,
    result_json, received_at, expires_at, origin, actuator_key FROM command_inbox;
DROP TABLE command_inbox;
ALTER TABLE command_inbox_v13 RENAME TO command_inbox;
"""

_MIGRATION_14 = """
CREATE INDEX idx_journal_type_id ON journal(event_type, id);
"""

_MIGRATION_15 = """
CREATE INDEX idx_telemetry_sensor_latest
    ON telemetry_samples(sensor_key, observed_at DESC, boot_id DESC, batch_seq DESC, sample_index DESC);
"""

_RULE_EVIDENCE_SQL = (
    "COALESCE(json_extract(payload_json, '$.local_registration.actor.evidence_key'), "
    "json_extract(payload_json, '$.actor.evidence_key'))"
)
_MIGRATION_16 = (
    "CREATE INDEX idx_command_rule_evidence ON command_inbox(" + _RULE_EVIDENCE_SQL
    + ") WHERE origin = 'smart_rule';"
)

_MIGRATIONS = {
    1: _MIGRATION_1,
    2: _MIGRATION_2,
    3: _MIGRATION_3,
    4: _MIGRATION_4,
    5: _MIGRATION_5,
    6: _MIGRATION_6,
    7: _MIGRATION_7,
    8: _MIGRATION_8,
    9: _MIGRATION_9,
    10: _MIGRATION_10,
    11: _MIGRATION_11,
    12: _MIGRATION_12,
    13: _MIGRATION_13,
    14: _MIGRATION_14,
    15: _MIGRATION_15,
    16: _MIGRATION_16,
}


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

    def register_command(
        self,
        command_uuid: str,
        payload: Mapping[str, Any],
        *,
        origin: str = "external",
        actuator_key: str | None = None,
    ) -> Mapping[str, Any]:
        if not command_uuid:
            raise ValueError("command_uuid is required")
        if origin not in {"external", *LOCAL_ORIGINS}:
            raise ValueError("unsupported command origin")
        if origin in LOCAL_ORIGINS and payload.get("local_registration") is not None and not self._transaction_depth:
            raise StoreError("local command admission requires owner transaction")
        registration = payload.get("local_registration")
        actor = registration.get("actor") if isinstance(registration, Mapping) else None
        if (isinstance(actor, Mapping) and actor.get("kind") == "automation"
                and origin != "automation"):
            raise StoreError("calendar fact cannot use another command origin")
        if origin == "automation":
            self._validate_calendar_fact(command_uuid, payload, actuator_key)
        if origin == "local_recovery":
            registration = payload.get("local_registration")
            if not self._transaction_depth or not isinstance(registration, Mapping):
                raise StoreError("local recovery storage requires original provenance")
            digest = intent_hash(registration)
            if (registration["actor"]["kind"] != origin
                    or registration.get("command_uuid") != command_uuid
                    or registration.get("actuator_key") != actuator_key
                    or payload.get("local_intent_hash") != digest):
                raise StoreError("local recovery storage requires original provenance")
        if actuator_key is not None and (
            not isinstance(actuator_key, str) or not actuator_key
        ):
            raise ValueError("actuator_key must be a nonempty string when present")
        payload_json = _canonical_json(payload)
        payload_hash = hashlib.sha256(payload_json.encode("ascii")).hexdigest()
        try:
            self._execute(
                "INSERT INTO command_inbox(command_uuid, payload_hash, payload_json, status, "
                "received_at, origin, actuator_key) VALUES (?, ?, ?, 'received', ?, ?, ?)",
                (command_uuid, payload_hash, payload_json, _utc_now(), origin, actuator_key),
                allow_integrity_error=True,
            )
        except sqlite3.IntegrityError:
            pass
        row = self._execute(
            "SELECT command_uuid, payload_hash, payload_json, status, result_json, received_at, "
            "origin, actuator_key "
            "FROM command_inbox WHERE command_uuid = ?",
            (command_uuid,),
        ).fetchone()
        if row is None:
            raise StoreError("command registration failed")
        if (
            row["payload_hash"] != payload_hash
            or row["payload_json"] != payload_json
            or row["origin"] != origin
            or row["actuator_key"] != actuator_key
        ):
            raise StoreError("command idempotency conflict")
        if origin in LOCAL_ORIGINS and payload.get("local_registration") is not None:
            self.enqueue_outbox(OUTBOX_TOPIC, {"command_uuid": command_uuid},
                                registration_key(command_uuid))
        return _command_row(row)

    def _validate_calendar_fact(self, command_uuid: str, payload: Mapping[str, Any], actuator_key: str | None) -> None:
        registration = payload.get("local_registration")
        if not self._transaction_depth or not isinstance(registration, Mapping):
            raise StoreError("calendar storage requires owner transaction and original provenance")
        from ...domain import automation_registration as calendar
        contract_for(registration).validate_registration(registration)
        actor = registration["actor"]
        occurrence = self.automation_occurrence(actor["execution_uuid"])
        change = self.authority_change(registration["authority_change_uuid"])
        if occurrence is None or change is None:
            raise StoreError("calendar original occurrence or authority absent")
        definition = occurrence["definition"]
        action = definition["action"]
        request = payload.get("request")
        if not isinstance(request, Mapping):
            raise StoreError("calendar original request absent")
        timed = registration["schema"] == calendar.TIMED_SCHEMA
        expected_action = ({"action_key": "run_for", "actuator_key": actuator_key,
                            "duration_seconds": registration["duration_ms"] // 1000} if timed else
                           {"action_key": "set_state", "actuator_key": actuator_key,
                            "target_state": registration["target_state"]})
        request_matches = (request.get("operation") == "run_for" and request.get("state") is None
                           and type(request.get("duration_ms")) is int
                           and request["duration_ms"] == registration["duration_ms"]) if timed else (
                           request.get("operation") == "set_state" and type(request.get("state")) is int
                           and request["state"] == registration["target_state"])
        if (registration["command_uuid"] != command_uuid or registration["actuator_key"] != actuator_key
                or payload.get("local_intent_hash") != intent_hash(registration)
                or occurrence["status_key"] != "recorded" or occurrence["rule_uuid"] != actor["rule_uuid"]
                or occurrence["rule_version"] != actor["rule_version"]
                or occurrence["scheduled_for"] != actor["scheduled_for"]
                or parse_calendar_utc(registration["admitted_at"]) < parse_calendar_utc(occurrence["recorded_at"])
                or hashlib.sha256(_canonical_json(definition).encode("ascii")).hexdigest() != actor["definition_hash"]
                or action != expected_action
                or change["site_key"] != payload.get("local_site_key")
                or change["device_key"] != registration["device_key"] or change["actuator_key"] != actuator_key
                or change["mode"] != "automatic"
                or parse_utc(change["occurred_at"]) > parse_calendar_utc(registration["admitted_at"])
                or request.get("command_uuid") != command_uuid or request.get("actuator_key") != actuator_key
                or not request_matches):
            raise StoreError("calendar original snapshot or authority mismatch")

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
            "SELECT command_uuid, payload_hash, payload_json, status, result_json, received_at, "
            "origin, actuator_key "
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
            "SELECT command_uuid, payload_hash, payload_json, status, result_json, received_at, "
            "origin, actuator_key "
            # Only owner-admitted local records participate in QUERY recovery.
            # Historical provenance alone is never physical admission.
            "FROM command_inbox WHERE status IN ('received', 'accepted') "
            "AND (origin IN ('external', 'smart_rule') OR (origin = 'automation' "
            "AND json_type(payload_json, '$.automation_admission') = 'object') OR (origin = 'local_recovery' "
            "AND json_type(payload_json, '$.local_authority') = 'text')) "
            "ORDER BY received_at, command_uuid LIMIT ?",
            (limit,),
        ).fetchall()
        for row in rows:
            yield _command_row(row)

    def pending_actuator_commands(self, actuator_key: str) -> Iterator[Mapping[str, Any]]:
        # Include a pending ALL_OFF as well. Metadata-only historical local
        # registrations are not physical admissions and cannot block or replay.
        rows = self._execute(
            "SELECT command_uuid, payload_hash, payload_json, status, result_json, received_at, "
            "origin, actuator_key FROM command_inbox WHERE status IN ('received', 'accepted') "
            "AND (actuator_key = ? OR actuator_key IS NULL) "
            "AND (origin IN ('external', 'smart_rule') OR (origin = 'automation' "
            "AND json_type(payload_json, '$.automation_admission') = 'object') OR (origin = 'local_recovery' "
            "AND json_type(payload_json, '$.local_authority') = 'text')) "
            "ORDER BY received_at, command_uuid", (actuator_key,))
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

    def unpublished_mqtt_rejections(self, limit: int) -> Iterator[Mapping[str, Any]]:
        """Select v2 terminal decisions without any outbox identity BEFORE LIMIT."""
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        rows = self._execute(
            "SELECT m.* FROM mqtt_inbox m WHERE m.schema_name = 'hydrobox.command-request.v2' "
            "AND m.status IN ('rejected', 'expired') AND NOT EXISTS (SELECT 1 FROM outbox o "
            "WHERE o.idempotency_key = 'command:' || m.message_id || ':rejected') "
            "ORDER BY m.received_at, m.message_id LIMIT ?", (limit,),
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

    def telemetry_retention_page(
        self, *, limit: int, after: tuple[str, int] | None = None, payload_only: bool = False
    ) -> Sequence[Mapping[str, Any]]:
        """Read a bounded primary-key page, including retained/open batches.

        This is an inventory cursor, not an authorization to delete records.
        Keyset pagination must advance across ineligible rows too, or an old
        pending batch would permanently hide later confirmed ones.
        """
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("retention page limit must be between 1 and 100")
        if type(payload_only) is not bool:
            raise ValueError("payload_only must be boolean")
        if after is not None and (
            not isinstance(after, tuple) or len(after) != 2
            or not isinstance(after[0], str) or not after[0]
            or type(after[1]) is not int or not 0 <= after[1] <= 0xFFFFFFFF
        ):
            raise ValueError("invalid telemetry retention cursor")
        where = "" if after is None else "WHERE (boot_id, batch_seq) > (?, ?) "
        parameters = (limit,) if after is None else (*after, limit)
        # Stream live sample identities through their existing PK. Do not scan
        # every retained closed marker again on each automatic cleanup pass.
        table = 'telemetry_samples' if payload_only else 'telemetry_batches'
        group = 'GROUP BY boot_id, batch_seq ' if payload_only else ''
        identities = self._execute(
            "SELECT boot_id, batch_seq FROM " + table + ' ' + where + group
            + "ORDER BY boot_id, batch_seq LIMIT ?", parameters,
        ).fetchall()
        records = []
        for identity in identities:
            record = dict(self.telemetry_batch_record(identity['boot_id'], int(identity['batch_seq'])))
            record['sample_facts'] = [dict(row) for row in self._execute(
                'SELECT sample_index, payload_hash, observed_at FROM telemetry_samples '
                'WHERE boot_id=? AND batch_seq=? ORDER BY sample_index',
                (identity['boot_id'], int(identity['batch_seq'])),
            ).fetchall()]
            records.append(record)
        return records

    def outbox_record_by_key(self, idempotency_key: str) -> Mapping[str, Any] | None:
        """Point lookup through the existing unique idempotency index."""
        if not isinstance(idempotency_key, str) or not idempotency_key:
            raise ValueError("outbox idempotency key is required")
        row = self._execute("SELECT id FROM outbox WHERE idempotency_key = ?", (idempotency_key,)).fetchone()
        return None if row is None else self.outbox_record(int(row["id"]))

    def telemetry_evidence_pins(self, evidence_keys: Sequence[str]) -> Sequence[str]:
        """Conservatively retain every surviving rule command's original evidence.

        Command history is not purged here, even when terminal. Runtime/intent
        references are protected independently of whether that command survives.
        """
        if (not 1 <= len(evidence_keys) <= 600
                or any(not isinstance(key, str) or not key.startswith('telemetry:') for key in evidence_keys)):
            raise ValueError("telemetry evidence keys must be a bounded nonempty sequence")
        keys = tuple(dict.fromkeys(evidence_keys))
        placeholders = ','.join('?' for _ in keys)
        pinned = {row[0] for row in self._execute(
            "SELECT last_evidence_key FROM smart_rule_runtime WHERE last_evidence_key IN (" + placeholders + ") "
            "UNION SELECT evidence_key FROM smart_rule_intents WHERE evidence_key IN (" + placeholders + ")",
            (*keys, *keys),
        )}
        for key in keys:
            if self._execute(
                "SELECT 1 FROM command_inbox WHERE origin = 'smart_rule' AND "
                + _RULE_EVIDENCE_SQL + " = ? LIMIT 1", (key,),
            ).fetchone() is not None:
                pinned.add(key)
        return tuple(key for key in keys if key in pinned)

    def retire_telemetry_batch_payload(
        self, boot_id: str, batch_seq: int, *, expected_outbox_ids: Sequence[int]
    ) -> Mapping[str, Any]:
        """Apply the owner's freshly validated retention decision atomically.

        This internal storage primitive does not replace the retention policy.
        A closed batch marker survives to reject late duplicate telemetry.
        """
        if not self._transaction_depth:
            raise StoreError("telemetry retirement requires owner transaction")
        if (not 1 <= len(expected_outbox_ids) <= 7
                or any(type(item) is not int or item < 1 for item in expected_outbox_ids)
                or len(set(expected_outbox_ids)) != len(expected_outbox_ids)):
            raise ValueError("invalid telemetry retirement outbox identities")
        record = self.telemetry_batch_record(boot_id, batch_seq)
        if record is None or record['status'] not in {'complete', 'partial'} or not record['readings']:
            raise StoreError("telemetry retirement requires original closed payload")
        keys = [f'telemetry-batch:{boot_id}:{batch_seq}'] + [
            f"telemetry:{boot_id}:{batch_seq}:{reading['index']}" for reading in record['readings']]
        actual_ids = []
        for index, key in enumerate(keys):
            item = self.outbox_record_by_key(key)
            if (item is None or item['topic'] != ('telemetry_batch' if index == 0 else 'telemetry')
                    or item['status'] != 'sent' or item['receipt_status'] not in {'accepted', 'duplicate'}
                    or item['receipt'] is None):
                raise StoreError("telemetry retirement cannot remove unconfirmed data")
            actual_ids.append(item['id'])
        if set(actual_ids) != set(expected_outbox_ids):
            raise StoreError("telemetry retirement identities changed")
        placeholders = ','.join('?' for _ in actual_ids)
        if self._execute('SELECT 1 FROM control_authority_changes WHERE outbox_id IN ('
                         + placeholders + ') LIMIT 1', tuple(actual_ids)).fetchone() is not None:
            return {'reason': 'protected_authority_reference', 'samples': 0, 'outbox': 0, 'journal': 0}
        removed_outbox = self._execute(
            'DELETE FROM outbox WHERE id IN (' + placeholders
            + ") AND status='sent' AND receipt_status IN ('accepted','duplicate') AND receipt_json IS NOT NULL",
            tuple(actual_ids),
        ).rowcount
        if removed_outbox != len(actual_ids):
            raise StoreError("telemetry retirement confirmation changed")
        removed_journal = self._execute(
            "DELETE FROM journal WHERE aggregate_id=? AND event_type IN "
            "('telemetry.sample','telemetry.batch_complete','telemetry.batch_partial')",
            (f'{boot_id}:{batch_seq}',),
        ).rowcount
        removed_samples = self._execute('DELETE FROM telemetry_samples WHERE boot_id=? AND batch_seq=?',
                                        (boot_id, batch_seq)).rowcount
        if removed_samples != len(record['readings']):
            raise StoreError("telemetry retirement sample set changed")
        return {'reason': 'retired_payload', 'samples': removed_samples,
                'outbox': removed_outbox, 'journal': removed_journal}

    def replace_automations(
        self,
        definitions: Sequence[Mapping[str, Any]],
        *,
        updated_at: str,
        revision: str,
        expected_revision: str | None,
    ) -> bool:
        """Install calendar definitions, revision and journal in one transaction.

        Removed entries retain their latest version inactive, preventing an old
        download from resurrecting it. No occurrence or physical intent is made.
        """
        validate_revision(revision)
        if expected_revision is not None:
            validate_revision(expected_revision)
        parse_utc(updated_at)
        if len(definitions) > 10_000:
            raise ProtocolViolation("Automation snapshot exceeds the accepted limit")
        prepared = {}
        for definition in definitions:
            payload = validate_definition(definition)
            identifier = payload["rule_uuid"]
            if identifier in prepared:
                raise ProtocolViolation("Automation snapshot contains duplicate UUIDs")
            payload_json = _canonical_json(payload)
            prepared[identifier] = (
                payload["version"], payload_json,
                hashlib.sha256(payload_json.encode("ascii")).hexdigest(),
            )

        with self.transaction():
            if self.metadata(REVISION_KEY) != expected_revision:
                raise StoreError("Automation snapshot changed before installation")
            rows = self._execute("SELECT * FROM automation_definitions_local").fetchall()
            current = {}
            for row in rows:
                _automation_row(row)
                current[row["rule_uuid"]] = row
            if revision == expected_revision:
                active = {key: row["payload_json"] for key, row in current.items() if row["is_active"]}
                if active != {key: value[1] for key, value in prepared.items()}:
                    raise StoreError("Automation snapshot revision reused with different contents")
                return False
            for identifier, (version, payload_json, _) in prepared.items():
                previous = current.get(identifier)
                if previous is not None:
                    if version < previous["version"]:
                        raise StoreError("Automation definition version regressed")
                    if version == previous["version"] and (
                        payload_json != previous["payload_json"] or not previous["is_active"]
                    ):
                        raise StoreError("Automation definition version conflict")

            self._execute("UPDATE automation_definitions_local SET is_active = 0")
            for identifier, (version, payload_json, digest) in prepared.items():
                previous = current.get(identifier)
                received_at = (previous["installed_at"] if previous is not None
                               and previous["version"] == version else updated_at)
                self._execute(
                    "INSERT INTO automation_definitions_local "
                    "(rule_uuid, version, payload_hash, payload_json, is_active, installed_at) "
                    "VALUES (?, ?, ?, ?, 1, ?) ON CONFLICT(rule_uuid) DO UPDATE SET "
                    "version = excluded.version, payload_hash = excluded.payload_hash, "
                    "payload_json = excluded.payload_json, is_active = 1, installed_at = excluded.installed_at",
                    (identifier, version, digest, payload_json, received_at),
                )
            self.set_metadata(REVISION_KEY, revision)
            self.append_journal("automations.snapshot_applied", {
                "revision": revision, "rule_count": len(prepared), "installed_at": updated_at,
            })
        return True

    def local_policy_page(self, collection: str, *, after=None, revision=None) -> Mapping[str, Any]:
        """Bounded read in the owner's transaction; never expose runtime/journal.

        Cursor is keyset-based within the feed's existing revision. No new SQL
        schema, persistent cursor, journal event or policy execution is created.
        """
        from ...domain.smart_rules import SmartRuleDefinition

        validate_page_request(collection, after, revision)
        calendars = collection == 'automations'
        # Identifiers below are internal constants, never supplied by IPC.
        table = 'automation_definitions_local' if calendars else 'smart_rules_local'
        payload = 'payload_json' if calendars else 'definition_json'
        digest = 'payload_hash' if calendars else 'definition_hash'
        stamp = 'installed_at' if calendars else 'updated_at'
        rev_key = REVISION_KEY if calendars else 'sync.smart_rules.revision.v1'
        clause = 'is_active = 1 AND ' if calendars else ''
        with self.transaction():
            installed_revision = self.metadata(rev_key)
            if installed_revision is not None:
                try:
                    validate_revision(installed_revision)
                except ProtocolViolation:
                    raise StoreError('corrupt local policy revision') from None
            if revision is not None and revision != installed_revision:
                raise PolicyRevisionChanged()
            rows = self._execute(
                f'SELECT rule_uuid, version, {digest} AS digest, {stamp} AS received_at, '
                f'{"is_active" if calendars else "is_enabled"} AS enabled, '
                f'substr({payload}, 1, ?) AS payload, length({payload}) AS size '
                f'FROM {table} WHERE {clause}rule_uuid > ? ORDER BY rule_uuid LIMIT ?',
                (MAX_DEFINITION_BYTES+1, after or '', PAGE_SIZE+1),
            ).fetchall()
            if installed_revision is None and rows:
                raise StoreError('local policies have no installed revision')
            items = []
            for row in rows[:PAGE_SIZE]:
                try:
                    if row['size'] > MAX_DEFINITION_BYTES:
                        raise ValueError
                    definition = json.loads(row['payload'])
                    checked = (validate_definition(definition) if calendars
                               else SmartRuleDefinition.from_mapping(definition).to_payload())
                    if (checked != definition or _canonical_json(checked) != row['payload']
                            or checked['rule_uuid'] != row['rule_uuid'] or checked['version'] != row['version']
                            or int(checked['is_enabled']) != row['enabled']
                            or hashlib.sha256(row['payload'].encode('ascii')).hexdigest() != row['digest']):
                        raise ValueError
                    parse_utc(row['received_at'])
                except (ValueError, TypeError, KeyError, ProtocolViolation):
                    raise StoreError('corrupt local policy definition') from None
                items.append({'definition': checked, 'received_at': row['received_at']})
            return {'collection': collection, 'revision': installed_revision, 'items': items,
                    'next_after': items[-1]['definition']['rule_uuid'] if len(rows) > PAGE_SIZE else None}

    def automations(self) -> Iterator[Mapping[str, Any]]:
        """Read active validated definitions from the last complete snapshot."""
        rows = self._execute(
            "SELECT * FROM automation_definitions_local WHERE is_active = 1 ORDER BY rule_uuid"
        ).fetchall()
        # Validate the whole result before exposing even its first definition.
        yield from [_automation_row(row) for row in rows]

    def automation_plan_state(self, rule_uuid: str) -> Mapping[str, Any] | None:
        """Read current definition/receipt/cursor inside the owner's transaction."""
        if not self._transaction_depth:
            raise StoreError("Automation planning requires owner transaction")
        row = self._execute(
            "SELECT * FROM automation_definitions_local WHERE rule_uuid = ?", (rule_uuid,),
        ).fetchone()
        if row is None or not row["is_active"]:
            return None
        definition = _automation_row(row)
        try:
            validate_revision(self.metadata(REVISION_KEY))
        except ProtocolViolation as error:
            raise StoreError("Automation snapshot revision is missing or invalid") from error
        return {"definition": definition, "received_at": parse_utc(row["installed_at"]),
                "cursor": self.automation_cursor(rule_uuid)}

    def automation_cursor(self, rule_uuid: str) -> AutomationCursor | None:
        row = self._execute(
            "SELECT * FROM automation_cursors_local WHERE rule_uuid = ?", (rule_uuid,),
        ).fetchone()
        return None if row is None else _automation_cursor_row(row)

    def save_automation_cursor(
        self, cursor: AutomationCursor, *, expected: AutomationCursor | None,
    ) -> bool:
        """CAS a validated transition; a due advance requires its durable reservation."""
        if not self._transaction_depth:
            raise StoreError("Automation cursor update requires owner transaction")
        # Kept local so minimal protocol peers need no calendar/TZ imports.
        from ...domain.automation_planning import AutomationCursor, initialize_cursor, plan_step
        if (not isinstance(cursor, AutomationCursor) or type(cursor.rule_version) is not int
                or (expected is not None and (not isinstance(expected, AutomationCursor)
                                             or type(expected.rule_version) is not int))):
            raise ValueError("invalid Automation cursor")
        state = self.automation_plan_state(cursor.rule_uuid)
        if state is None:
            raise StoreError("Automation definition is absent or inactive")
        actual = state["cursor"]
        if actual != expected:
            raise StoreError("Automation cursor changed before saving")
        definition = state["definition"]
        if actual is not None and actual.rule_version > definition["version"]:
            raise StoreError("Automation cursor version is ahead of its definition")
        new_version = actual is None or actual.rule_version != definition["version"]
        initial = initialize_cursor(definition, received_at=state["received_at"])
        base = initial if new_version else actual
        try:
            if cursor.initialized_at != initial.initialized_at:
                raise ProtocolViolation("calendar receipt cannot be reset")
            checked = plan_step(definition, base, now=cursor.last_advanced_at)
            if cursor != base:
                if checked.cursor != cursor or checked.execution_uuid is None:
                    raise ProtocolViolation("calendar cursor transition is not the next plan step")
                if self.automation_occurrence(checked.execution_uuid) is None:
                    raise StoreError("Automation cursor advance requires a durable occurrence")
        except (ValueError, ProtocolViolation) as error:
            raise StoreError("invalid Automation cursor transition") from error
        if cursor == actual:
            return False
        fields = (cursor.rule_version, cursor.definition_hash, _calendar_stamp(cursor.initialized_at),
                  None if cursor.next_due_at is None else _calendar_stamp(cursor.next_due_at),
                  _calendar_stamp(cursor.last_advanced_at))
        if actual is None:
            self._execute(
                "INSERT INTO automation_cursors_local "
                "(rule_version, definition_hash, initialized_at, next_due_at, last_advanced_at, rule_uuid) "
                "VALUES (?, ?, ?, ?, ?, ?)", (*fields, cursor.rule_uuid),
            )
        else:
            result = self._execute(
                "UPDATE automation_cursors_local SET rule_version = ?, definition_hash = ?, "
                "initialized_at = ?, next_due_at = ?, last_advanced_at = ? WHERE rule_uuid = ? "
                "AND rule_version = ? AND definition_hash = ? AND initialized_at = ? "
                "AND next_due_at IS ? AND last_advanced_at = ?",
                (*fields, cursor.rule_uuid, actual.rule_version, actual.definition_hash,
                 _calendar_stamp(actual.initialized_at),
                 None if actual.next_due_at is None else _calendar_stamp(actual.next_due_at),
                 _calendar_stamp(actual.last_advanced_at)),
            )
            if result.rowcount != 1:
                raise StoreError("Automation cursor changed before saving")
        self.append_journal("automations.cursor_initialized" if new_version else "automations.cursor_advanced", {
            "rule_uuid": cursor.rule_uuid, "rule_version": cursor.rule_version,
            "definition_hash": cursor.definition_hash, "initialized_at": fields[2],
            "next_due_at": fields[3], "last_advanced_at": fields[4],
        }, aggregate_id=cursor.rule_uuid)
        return True

    def record_automation_occurrence(
        self, rule_uuid: str, rule_version: int, *, scheduled_for: str, recorded_at: str,
    ) -> Mapping[str, Any] | None:
        """Reserve a due candidate once within the owner's transaction.

        The future planner supplies the instant; this does not calculate cursors,
        authorize physical admission, dispatch, or retry a recorded occurrence.
        """
        if not self._transaction_depth:
            raise StoreError("Automation occurrence requires owner transaction")
        if type(rule_version) is not int or not 1 <= rule_version <= 4294967295:
            raise ValueError("invalid Automation occurrence version")
        identifier = occurrence_id(rule_uuid, scheduled_for)
        due = parse_calendar_utc(scheduled_for)
        recorded = parse_calendar_utc(recorded_at)
        if due > recorded:
            raise StoreError("cannot record a future Automation occurrence")
        # A duplicate is not a fresh admission, even after editing or removing it.
        if self.automation_occurrence(identifier) is not None:
            return None
        row = self._execute(
            "SELECT * FROM automation_definitions_local WHERE rule_uuid = ?", (rule_uuid,),
        ).fetchone()
        if row is None or not row["is_active"] or row["version"] != rule_version:
            raise StoreError("Automation definition is absent, inactive or changed")
        definition = _automation_row(row)
        revision = self.metadata(REVISION_KEY)
        try:
            validate_revision(revision)
        except ProtocolViolation as error:
            raise StoreError("Automation snapshot revision is missing or invalid") from error
        status = "skipped" if recorded - due > timedelta(
            seconds=definition["schedule"]["misfire_grace_seconds"]
        ) else "recorded"
        self._execute(
            "INSERT INTO automation_occurrences_local "
            "(execution_uuid, rule_uuid, rule_version, scheduled_for, recorded_at, status_key, "
            "snapshot_revision, definition_hash, definition_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (identifier, rule_uuid, rule_version, scheduled_for, recorded_at, status,
             revision, row["payload_hash"], row["payload_json"]),
        )
        self.append_journal("automations.occurrence_recorded", {
            "execution_uuid": identifier, "rule_uuid": rule_uuid, "rule_version": rule_version,
            "scheduled_for": scheduled_for, "recorded_at": recorded_at, "status_key": status,
            "snapshot_revision": revision,
        }, aggregate_id=identifier)
        return self.automation_occurrence(identifier)

    def automation_occurrence(self, execution_uuid: str) -> Mapping[str, Any] | None:
        row = self._execute(
            "SELECT * FROM automation_occurrences_local WHERE execution_uuid = ?", (execution_uuid,),
        ).fetchone()
        return None if row is None else _automation_occurrence_row(row)

    def _automation_policy_skip_body(self, execution_uuid: str, *, site_key: str, device_key: str,
                                      decided_at: str, proof: Mapping[str, Any], initial: bool):
        from ...domain.automation_registration import command_id
        from ...domain.sync_v1 import _require_key, _require_uuid
        try:
            _require_key(site_key, 'site_key')
            _require_key(device_key, 'device_key')
            occurrence = self.automation_occurrence(execution_uuid)
            decided = parse_calendar_utc(decided_at)
            if (occurrence is None or occurrence['status_key'] not in ('recorded', 'skipped')
                    or decided < parse_calendar_utc(occurrence['recorded_at'])
                    or self.command_record(command_id(execution_uuid)) is not None
                    or self._execute("SELECT 1 FROM journal WHERE aggregate_id=? AND event_type IN "
                        "('automations.occurrence_omitted','automations.timed_occurrence_omitted',"
                        "'automations.duration_conflict_member') LIMIT 1", (execution_uuid,)).fetchone() is not None):
                raise StoreError('policy skip requires an unadmitted original occurrence')
            definition = occurrence['definition']
            actuator = definition['action']['actuator_key']
            scope = (site_key, device_key, actuator)
            due = parse_calendar_utc(occurrence['scheduled_for'])
            if not isinstance(proof, Mapping):
                raise ValueError('policy proof must be an object')
            kind = proof['kind']
            if occurrence['status_key'] == 'skipped' and kind != 'misfire':
                raise StoreError('expired original occurrence cannot become a different policy skip')
            fields = {'misfire': {'kind', 'grace_seconds'},
                'local_priority': {'kind', 'change_uuid'},
                'external_hold': {'kind', 'hold'},
                'authority_changed': {'kind', 'requested_change_uuid', 'observed_change_uuid'}}
            if kind not in fields or set(proof) != fields[kind]:
                raise ValueError('policy proof has an unknown shape')
            def change(identifier):
                value = self.authority_change(identifier)
                if (value is None or (value['site_key'], value['device_key'], value['actuator_key']) != scope
                        or parse_utc(value['occurred_at']) > decided):
                    raise StoreError('policy skip authority scope or chronology mismatch')
                return value
            if kind == 'misfire':
                grace = definition['schedule']['misfire_grace_seconds']
                if type(proof['grace_seconds']) is not int or proof['grace_seconds'] != grace or decided - due <= timedelta(seconds=grace):
                    raise StoreError('policy skip is not an original misfire')
            elif kind == 'external_hold':
                hold = proof['hold']
                if (not isinstance(hold, Mapping) or set(hold) != {'actuator_key', 'command_uuid', 'hold_until', 'updated_at'}
                        or hold['actuator_key'] not in (actuator, '*')
                        or not parse_utc(hold['updated_at']) <= decided < parse_utc(hold['hold_until'])):
                    raise StoreError('policy skip lacks its original active hold')
                _require_uuid(hold['command_uuid'], 'hold command_uuid')
                if initial:
                    now = decided.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
                    current = self.active_external_hold('*', now=now) or self.active_external_hold(actuator, now=now)
                    command = self.command_record(hold['command_uuid'])
                    if current != hold or (command is not None and command['origin'] == 'automation'):
                        raise StoreError('calendar hold is not a manual policy proof')
            else:
                identifier = proof['change_uuid'] if kind == 'local_priority' else proof['observed_change_uuid']
                observed = change(identifier)
                if initial and self.authority_head(*scope) != observed:
                    raise StoreError('policy authority changed before resolution')
                if kind == 'local_priority':
                    if observed['mode'] != 'local':
                        raise StoreError('policy authority is not local priority')
                else:
                    requested = change(proof['requested_change_uuid'])
                    if requested['mode'] != 'automatic' or requested['change_uuid'] == observed['change_uuid']:
                        raise StoreError('policy authority did not change from the requested generation')
                    visited = set()
                    cursor = observed
                    for _ in range(1000):
                        previous = cursor['previous_change_uuid']
                        if previous == requested['change_uuid']:
                            break
                        if previous is None or previous in visited:
                            raise StoreError('policy requested authority is not an original ancestor')
                        visited.add(previous)
                        cursor = change(previous)
                    else:
                        raise StoreError('policy authority ancestry exceeds the verification bound')
            return {'execution_uuid': execution_uuid, 'site_key': site_key, 'device_key': device_key,
                'rule_uuid': occurrence['rule_uuid'], 'rule_version': occurrence['rule_version'],
                'definition_hash': hashlib.sha256(_canonical_json(definition).encode('ascii')).hexdigest(),
                'snapshot_revision': occurrence['snapshot_revision'], 'scheduled_for': occurrence['scheduled_for'],
                'action': definition['action'], 'reason': kind, 'decided_at': decided_at,
                'proof': json.loads(_canonical_json(proof))}
        except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
            raise StoreError('invalid original policy skip evidence') from error

    def automation_policy_skip(self, execution_uuid: str) -> Mapping[str, Any] | None:
        events = list(self.journal_events(aggregate_id=execution_uuid, event_type='automations.policy_skipped', limit=2))
        if not events:
            return None
        if len(events) != 1:
            raise StoreError('calendar policy skip has conflicting decisions')
        try:
            body = events[0]['payload']
            expected = self._automation_policy_skip_body(execution_uuid, site_key=body['site_key'],
                device_key=body['device_key'], decided_at=body['decided_at'], proof=body['proof'], initial=False)
            if _canonical_json(body) != _canonical_json(expected):
                raise StoreError('calendar policy skip differs from its original snapshot')
        except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
            raise StoreError('calendar policy skip evidence is corrupt') from error
        return expected

    def unpublished_automation_policy_skips(self, limit: int) -> Iterator[str]:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError('policy omission recovery limit must be between 1 and 1000')
        rows = self._execute(
            "SELECT j.aggregate_id FROM journal j WHERE j.event_type='automations.policy_skipped' "
            "AND NOT EXISTS (SELECT 1 FROM outbox o WHERE o.idempotency_key='automation-omission:' || j.aggregate_id) "
            "ORDER BY j.id LIMIT ?", (limit,),
        ).fetchall()
        for row in rows:
            yield row['aggregate_id']

    def record_automation_policy_skip(self, execution_uuid: str, *, site_key: str, device_key: str,
                                      decided_at: str, proof: Mapping[str, Any]) -> Mapping[str, Any]:
        if not self._transaction_depth:
            raise StoreError('policy skip requires owner transaction')
        existing = self.automation_policy_skip(execution_uuid)
        expected = self._automation_policy_skip_body(execution_uuid, site_key=site_key, device_key=device_key,
            decided_at=existing['decided_at'] if existing else decided_at, proof=proof, initial=existing is None)
        if existing is not None:
            if expected != existing:
                raise StoreError('calendar policy skip cannot be reinterpreted')
            return existing
        self.append_journal('automations.policy_skipped', expected, aggregate_id=execution_uuid)
        return expected

    def _automation_omission_body(self, execution_uuid: str, winner_execution_uuid: str,
                                  reason: str, decided_at: str, *, timed: bool = False) -> Mapping[str, Any]:
        from ...domain.automation_planning import (CalendarStateCandidate, arbitrate_calendar_states,
                                                    CalendarActionCandidate, arbitrate_calendar_actions)
        from ...domain.automation_registration import command_id
        occurrence = self.automation_occurrence(execution_uuid)
        winner = self.automation_occurrence(winner_execution_uuid)
        if occurrence is None or winner is None or occurrence["status_key"] != "recorded" or winner["status_key"] != "recorded":
            raise StoreError("calendar omission lacks original reservations")
        if self.automation_policy_skip(execution_uuid) is not None:
            raise StoreError('policy-skipped occurrence cannot become a winning omission')
        candidate_type = CalendarActionCandidate if timed else CalendarStateCandidate
        candidate = candidate_type.from_definition(occurrence["definition"], occurrence["scheduled_for"])
        selected = candidate_type.from_definition(winner["definition"], winner["scheduled_for"])
        if timed and (candidate.action_key != 'run_for'
                or self.command_record(command_id(execution_uuid)) is not None
                or self.automation_omission(execution_uuid) is not None):
            raise StoreError('timed omission requires an unadmitted timed original')
        decisions = (arbitrate_calendar_actions if timed else arbitrate_calendar_states)((candidate, selected))
        decision = next((item for item in decisions if item.candidate == candidate), None)
        if (decision is None or decision.selected or decision.winner_execution_uuid != winner_execution_uuid
                or decision.reason != reason or candidate.actuator_key != selected.actuator_key
                or candidate.scheduled_for != selected.scheduled_for
                or parse_calendar_utc(decided_at) < max(parse_calendar_utc(occurrence["recorded_at"]),
                                                      parse_calendar_utc(winner["recorded_at"]))):
            raise StoreError("calendar omission differs from original arbitration")
        command = self.command_record(command_id(winner_execution_uuid))
        if command is None or command["origin"] != "automation":
            raise StoreError("calendar omission lacks winner admission")
        payload = command["payload"]
        original = payload.get("local_registration")
        if (not isinstance(payload.get("automation_admission"), Mapping) or not isinstance(original, Mapping)
                or original["actor"]["execution_uuid"] != winner_execution_uuid
                or original["actor"]["definition_hash"] != selected.definition_hash
                or payload.get("local_intent_hash") != intent_hash(original)
                or hashlib.sha256(_canonical_json(payload).encode("ascii")).hexdigest() != command["payload_hash"]
                or self.command_attempt_count(command["command_uuid"]) != 1):
            raise StoreError("calendar omission winner evidence mismatch")
        if timed:
            expected_action = {'command_key': selected.action_key,
                **({'duration_ms': selected.duration_seconds * 1000} if selected.action_key == 'run_for'
                   else {'target_state': selected.target_state})}
            if (any(original.get(key) != value for key, value in expected_action.items())
                    or original['actor']['rule_version'] != selected.rule_version
                    or occurrence['snapshot_revision'] != winner['snapshot_revision']
                    or payload['automation_admission'].get('snapshot_revision') != winner['snapshot_revision']):
                raise StoreError('timed omission winner action or original revision mismatch')
        return {"execution_uuid": execution_uuid, "rule_uuid": candidate.rule_uuid,
                "rule_version": candidate.rule_version, "scheduled_for": candidate.scheduled_for,
                "actuator_key": candidate.actuator_key,
                **({'duration_seconds': candidate.duration_seconds} if timed else {'target_state': candidate.target_state}),
                "definition_hash": candidate.definition_hash, "snapshot_revision": occurrence["snapshot_revision"],
                "winner_execution_uuid": winner_execution_uuid, "winner_command_uuid": command["command_uuid"],
                "reason": reason, "decided_at": decided_at}

    def automation_omission(self, execution_uuid: str) -> Mapping[str, Any] | None:
        events = list(self.journal_events(aggregate_id=execution_uuid,
                      event_type="automations.occurrence_omitted", limit=2))
        if not events:
            return None
        if len(events) != 1:
            raise StoreError("calendar omission has conflicting resolutions")
        try:
            body = events[0]["payload"]
            expected = self._automation_omission_body(execution_uuid, body["winner_execution_uuid"],
                                                      body["reason"], body["decided_at"])
            if _canonical_json(expected) != _canonical_json(body):
                raise StoreError("calendar omission original snapshot mismatch")
        except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
            raise StoreError("calendar omission evidence is corrupt") from error
        return expected

    def unpublished_automation_omissions(self, limit: int) -> Iterator[str]:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("omission recovery limit must be between 1 and 1000")
        rows = self._execute(
            "SELECT j.aggregate_id FROM journal j WHERE j.event_type='automations.occurrence_omitted' "
            "AND NOT EXISTS (SELECT 1 FROM outbox o WHERE o.idempotency_key='automation-omission:' || j.aggregate_id) "
            "ORDER BY j.id LIMIT ?", (limit,),
        ).fetchall()
        for row in rows:
            yield row["aggregate_id"]

    def record_automation_omission(self, execution_uuid: str, *, winner_execution_uuid: str,
                                    reason: str, decided_at: str) -> Mapping[str, Any]:
        if not self._transaction_depth:
            raise StoreError("calendar omission requires owner transaction")
        body = self._automation_omission_body(execution_uuid, winner_execution_uuid, reason, decided_at)
        existing = self.automation_omission(execution_uuid)
        if existing is not None:
            if {**body, "decided_at": existing["decided_at"]} != existing:
                raise StoreError("calendar omission cannot be rewritten")
            return existing
        self.append_journal("automations.occurrence_omitted", body, aggregate_id=execution_uuid)
        return body

    def timed_automation_omission(self, execution_uuid: str) -> Mapping[str, Any] | None:
        events = list(self.journal_events(aggregate_id=execution_uuid,
                      event_type='automations.timed_occurrence_omitted', limit=2))
        if not events:
            return None
        if len(events) != 1:
            raise StoreError('timed omission has conflicting resolutions')
        try:
            body = events[0]['payload']
            expected = self._automation_omission_body(execution_uuid, body['winner_execution_uuid'],
                body['reason'], body['decided_at'], timed=True)
            if _canonical_json(expected) != _canonical_json(body):
                raise StoreError('timed omission original snapshot mismatch')
        except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
            raise StoreError('timed omission evidence is corrupt') from error
        return expected

    def record_timed_automation_omission(self, execution_uuid: str, *, winner_execution_uuid: str,
                                        reason: str, decided_at: str) -> Mapping[str, Any]:
        if not self._transaction_depth:
            raise StoreError('timed omission requires owner transaction')
        body = self._automation_omission_body(execution_uuid, winner_execution_uuid, reason, decided_at, timed=True)
        existing = self.timed_automation_omission(execution_uuid)
        if existing is not None:
            if {**body, 'decided_at': existing['decided_at']} != existing:
                raise StoreError('timed omission cannot be rewritten')
            return existing
        self.append_journal('automations.timed_occurrence_omitted', body, aggregate_id=execution_uuid)
        return body

    def unpublished_timed_automation_omissions(self, limit: int) -> Iterator[str]:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError('omission recovery limit must be between 1 and 1000')
        rows = self._execute(
            "SELECT j.aggregate_id FROM journal j WHERE j.event_type='automations.timed_occurrence_omitted' "
            "AND NOT EXISTS (SELECT 1 FROM outbox o WHERE o.idempotency_key='automation-omission:' || j.aggregate_id) "
            "ORDER BY j.id LIMIT ?", (limit,),
        ).fetchall()
        for row in rows:
            yield row['aggregate_id']

    def _automation_duration_conflict_body(self, execution_uuids, *, site_key, device_key,
                                           actuator_key, scheduled_for, decided_at):
        from ...domain.automation_planning import (
            CalendarActionCandidate, arbitrate_calendar_actions, calendar_action_group_key,
        )
        from ...domain.automation_registration import command_id
        try:
            key = calendar_action_group_key(site_key, device_key, actuator_key, scheduled_for)
            if (type(execution_uuids) not in (list, tuple) or len(execution_uuids) < 2
                    or any(type(value) is not str for value in execution_uuids)
                    or len(set(execution_uuids)) != len(execution_uuids)
                    or parse_calendar_utc(decided_at) < parse_calendar_utc(scheduled_for)):
                raise ValueError('invalid conflict members or date')
            if list(self.journal_events(aggregate_id=key, event_type='automations.state_admitted', limit=1)):
                raise StoreError('calendar group already admitted')
            candidates, members = [], []
            for identifier in sorted(execution_uuids):
                occurrence = self.automation_occurrence(identifier)
                if (occurrence is None or occurrence['status_key'] != 'recorded'
                        or occurrence['scheduled_for'] != scheduled_for
                        or self.command_record(command_id(identifier)) is not None
                        or self.automation_omission(identifier) is not None
                        or self.timed_automation_omission(identifier) is not None
                        or self.automation_policy_skip(identifier) is not None):
                    raise StoreError('calendar conflict lacks unadmitted original reservations')
                candidate = CalendarActionCandidate.from_definition(occurrence['definition'], scheduled_for)
                if (candidate.actuator_key != actuator_key
                        or (candidate.action_key != 'run_for' and candidate.target_state != 1)):
                    raise StoreError('calendar conflict member differs from group')
                candidates.append(candidate)
                members.append({field: occurrence[field] for field in (
                    'execution_uuid', 'rule_uuid', 'rule_version', 'snapshot_revision')})
                members[-1]['definition_hash'] = candidate.definition_hash
                if candidate.action_key == 'run_for':
                    members[-1]['duration_seconds'] = candidate.duration_seconds
                else:
                    members[-1]['target_state'] = candidate.target_state
            decisions = arbitrate_calendar_actions(candidates)
            reason = decisions[0].reason
            if reason not in ('duration_conflict', 'activation_conflict') or not all(
                    item.reason == reason and item.winner_execution_uuid is None for item in decisions):
                raise StoreError('calendar group is not a duration conflict')
            return {'site_key': site_key, 'device_key': device_key, 'actuator_key': actuator_key,
                    'scheduled_for': scheduled_for, 'decided_at': decided_at,
                    'reason': reason, 'occurrences': members}
        except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
            raise StoreError('invalid original calendar duration conflict') from error

    def automation_duration_conflict(self, *, site_key: str, device_key: str,
                                    actuator_key: str, scheduled_for: str) -> Mapping[str, Any] | None:
        from ...domain.automation_planning import calendar_action_group_key
        key = calendar_action_group_key(site_key, device_key, actuator_key, scheduled_for)
        events = list(self.journal_events(aggregate_id=key, event_type='automations.duration_conflicted', limit=2))
        if not events:
            return None
        if len(events) != 1:
            raise StoreError('calendar duration conflict has duplicate resolutions')
        try:
            body = events[0]['payload']
            expected = self._automation_duration_conflict_body(
                [item['execution_uuid'] for item in body['occurrences']], site_key=site_key,
                device_key=device_key, actuator_key=actuator_key, scheduled_for=scheduled_for,
                decided_at=body['decided_at'])
            if _canonical_json(body) != _canonical_json(expected):
                raise StoreError('calendar duration conflict differs from original reservations')
            digest = hashlib.sha256(_canonical_json(expected).encode('ascii')).hexdigest()
            for item in expected['occurrences']:
                links = list(self.journal_events(aggregate_id=item['execution_uuid'],
                    event_type='automations.duration_conflict_member', limit=2))
                link = {'execution_uuid': item['execution_uuid'], 'group_key': key, 'group_hash': digest}
                if len(links) != 1 or links[0]['payload'] != link:
                    raise StoreError('calendar duration conflict membership differs from original resolution')
            return expected
        except (KeyError, TypeError, ValueError, ProtocolViolation) as error:
            raise StoreError('calendar duration conflict evidence is corrupt') from error

    def record_automation_duration_conflict(self, execution_uuids: Sequence[str], *,
                                          site_key: str, device_key: str, actuator_key: str,
                                          scheduled_for: str, decided_at: str) -> Mapping[str, Any]:
        from ...domain.automation_planning import calendar_action_group_key
        if not self._transaction_depth:
            raise StoreError('calendar duration conflict requires owner transaction')
        body = self._automation_duration_conflict_body(execution_uuids, site_key=site_key,
            device_key=device_key, actuator_key=actuator_key, scheduled_for=scheduled_for, decided_at=decided_at)
        existing = self.automation_duration_conflict(site_key=site_key, device_key=device_key,
            actuator_key=actuator_key, scheduled_for=scheduled_for)
        if existing is not None:
            if {**body, 'decided_at': existing['decided_at']} != existing:
                raise StoreError('calendar duration conflict cannot be rewritten')
            return existing
        key = calendar_action_group_key(site_key, device_key, actuator_key, scheduled_for)
        for item in body['occurrences']:
            if list(self.journal_events(aggregate_id=item['execution_uuid'],
                    event_type='automations.duration_conflict_member', limit=1)):
                raise StoreError('calendar occurrence already belongs to a conflict resolution')
        self.append_journal('automations.duration_conflicted', body,
            aggregate_id=key)
        digest = hashlib.sha256(_canonical_json(body).encode('ascii')).hexdigest()
        for item in body['occurrences']:
            self.append_journal('automations.duration_conflict_member', {
                'execution_uuid': item['execution_uuid'], 'group_key': key, 'group_hash': digest,
            }, aggregate_id=item['execution_uuid'])
        return body

    def unpublished_automation_duration_conflicts(self, limit: int) -> Iterator[str]:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError('calendar conflict recovery limit must be between 1 and 1000')
        rows = self._execute(
            "SELECT j.aggregate_id FROM journal j WHERE j.event_type='automations.duration_conflict_member' "
            "AND NOT EXISTS (SELECT 1 FROM outbox o WHERE o.idempotency_key='automation-omission:' || j.aggregate_id) "
            "ORDER BY j.id LIMIT ?", (limit,),
        ).fetchall()
        for row in rows:
            yield row['aggregate_id']

    def replace_smart_rules(
        self,
        definitions: Sequence[Mapping[str, Any]],
        *,
        updated_at: str,
        revision: str | None = None,
    ) -> None:
        """Atomically replace the read-only Core snapshot used by Edge."""
        if not isinstance(updated_at, str) or not updated_at:
            raise ValueError("Smart Rule snapshot timestamp is required")
        if revision is not None and (
            not isinstance(revision, str)
            or len(revision) != 64
            or any(character not in "0123456789abcdef" for character in revision)
        ):
            raise ValueError("Smart Rule snapshot revision must be lowercase SHA-256")
        prepared: list[tuple[str, int, str, str, int, str]] = []
        seen: set[str] = set()
        for definition in definitions:
            rule_uuid = definition.get("rule_uuid")
            version = definition.get("version")
            enabled = definition.get("is_enabled", True)
            if not isinstance(rule_uuid, str) or not rule_uuid or rule_uuid in seen:
                raise ValueError("Smart Rule snapshot contains an invalid or duplicate UUID")
            if type(version) is not int or version < 1 or type(enabled) is not bool:
                raise ValueError("Smart Rule snapshot contains invalid metadata")
            payload_json = _canonical_json(definition)
            prepared.append(
                (
                    rule_uuid,
                    version,
                    hashlib.sha256(payload_json.encode("ascii")).hexdigest(),
                    payload_json,
                    int(enabled),
                    updated_at,
                )
            )
            seen.add(rule_uuid)
        with self.transaction():
            for item in prepared:
                self._execute(
                    "INSERT INTO smart_rules_local(rule_uuid, version, definition_hash, "
                    "definition_json, is_enabled, updated_at) VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(rule_uuid) DO UPDATE SET version = excluded.version, "
                    "definition_hash = excluded.definition_hash, definition_json = excluded.definition_json, "
                    "is_enabled = excluded.is_enabled, updated_at = excluded.updated_at",
                    item,
                )
            if seen:
                placeholders = ",".join("?" for _ in seen)
                self._execute(
                    f"DELETE FROM smart_rules_local WHERE rule_uuid NOT IN ({placeholders})",
                    tuple(sorted(seen)),
                )
            else:
                self._execute("DELETE FROM smart_rules_local")
            self._execute(
                "DELETE FROM smart_rule_runtime WHERE rule_version <> "
                "(SELECT version FROM smart_rules_local WHERE "
                "smart_rules_local.rule_uuid = smart_rule_runtime.rule_uuid)"
            )
            self._execute(
                "DELETE FROM smart_rule_intents WHERE rule_version <> "
                "(SELECT version FROM smart_rules_local WHERE "
                "smart_rules_local.rule_uuid = smart_rule_intents.rule_uuid)"
            )
            if revision is not None:
                self.set_metadata("sync.smart_rules.revision.v1", revision)

    def smart_rules(self, *, enabled_only: bool = True) -> Iterator[Mapping[str, Any]]:
        clause = " WHERE is_enabled = 1" if enabled_only else ""
        rows = self._execute(
            "SELECT definition_json FROM smart_rules_local"
            + clause
            + " ORDER BY rule_uuid"
        ).fetchall()
        for row in rows:
            yield json.loads(row["definition_json"])

    def smart_rule_runtime(
        self, rule_uuid: str, rule_version: int, *, updated_at: str
    ) -> Mapping[str, Any]:
        self._execute(
            "INSERT INTO smart_rule_runtime(rule_uuid, rule_version, is_active, updated_at) "
            "VALUES (?, ?, 0, ?) ON CONFLICT(rule_uuid) DO NOTHING",
            (rule_uuid, rule_version, updated_at),
        )
        row = self._execute(
            "SELECT rule_version, is_active, last_evidence_key, last_activated_at, updated_at "
            "FROM smart_rule_runtime WHERE rule_uuid = ?",
            (rule_uuid,),
        ).fetchone()
        if row is None or int(row["rule_version"]) != rule_version:
            raise StoreError("Smart Rule runtime version is inconsistent")
        return {
            "rule_uuid": rule_uuid,
            "rule_version": int(row["rule_version"]),
            "is_active": bool(row["is_active"]),
            "last_evidence_key": row["last_evidence_key"],
            "last_activated_at": row["last_activated_at"],
            "updated_at": row["updated_at"],
        }

    def save_smart_rule_runtime(
        self,
        rule_uuid: str,
        rule_version: int,
        *,
        is_active: bool,
        evidence_key: str,
        last_activated_at: str | None,
        updated_at: str,
    ) -> None:
        cursor = self._execute(
            "UPDATE smart_rule_runtime SET is_active = ?, last_evidence_key = ?, "
            "last_activated_at = ?, updated_at = ? WHERE rule_uuid = ? AND rule_version = ?",
            (
                int(is_active),
                evidence_key,
                last_activated_at,
                updated_at,
                rule_uuid,
                rule_version,
            ),
        )
        if cursor.rowcount != 1:
            raise StoreError("unknown or stale Smart Rule runtime")

    def latest_telemetry(self, sensor_key: str) -> Mapping[str, Any] | None:
        row = self._execute(
            "SELECT boot_id, batch_seq, sample_index, payload_json, observed_at "
            "FROM telemetry_samples WHERE sensor_key = ? "
            "ORDER BY observed_at DESC, boot_id DESC, batch_seq DESC, sample_index DESC LIMIT 1",
            (sensor_key,),
        ).fetchone()
        if row is None:
            return None
        return {
            "evidence_key": (
                f"telemetry:{row['boot_id']}:{int(row['batch_seq'])}:"
                f"{int(row['sample_index'])}"
            ),
            "payload": json.loads(row["payload_json"]),
            "observed_at": row["observed_at"],
        }

    def record_external_hold(
        self, actuator_key: str, command_uuid: str, *, hold_until: str, updated_at: str, replace: bool = False
    ) -> None:
        if not all(
            isinstance(value, str) and value
            for value in (actuator_key, command_uuid, hold_until, updated_at)
        ):
            raise ValueError("external authority hold fields are required")
        if type(replace) is not bool:
            raise ValueError("hold replacement must be a boolean")
        if replace and (not self._transaction_depth or actuator_key not in authority.REVERSIBLE_ACTUATORS):
            raise StoreError("causal local hold replacement requires owner transaction and reversible actuator")
        self._execute(
            "INSERT INTO actuator_authority_holds(actuator_key, command_uuid, hold_until, updated_at) "
            "VALUES (?, ?, ?, ?) ON CONFLICT(actuator_key) DO UPDATE SET "
            "command_uuid = excluded.command_uuid, hold_until = excluded.hold_until, "
            "updated_at = excluded.updated_at "
            "WHERE ? OR excluded.hold_until > actuator_authority_holds.hold_until",
            (actuator_key, command_uuid, hold_until, updated_at, int(replace)),
        )

    def release_external_hold(self, actuator_key: str, command_uuid: str) -> None:
        if not self._transaction_depth:
            raise StoreError("authority hold release requires owner transaction")
        self._execute("DELETE FROM actuator_authority_holds WHERE actuator_key = ? AND command_uuid = ?",
                      (actuator_key, command_uuid))

    def active_external_hold(
        self, actuator_key: str, *, now: str
    ) -> Mapping[str, Any] | None:
        row = self._execute(
            "SELECT actuator_key, command_uuid, hold_until, updated_at "
            "FROM actuator_authority_holds WHERE actuator_key IN (?, '*') "
            "AND hold_until > ? ORDER BY hold_until DESC LIMIT 1",
            (actuator_key, now),
        ).fetchone()
        return None if row is None else dict(row)

    def record_reported_state(
        self, payload: Mapping[str, Any], *, observed_at: str, frame_seq: int | None = None
    ) -> str:
        actuator_key = payload.get("actuator_key")
        state = payload.get("state")
        basis = payload.get("basis")
        if (
            not isinstance(actuator_key, str)
            or not actuator_key
            or type(state) is not int
            or state not in (0, 1)
            or not isinstance(basis, str)
            or not basis
        ):
            raise ValueError("invalid reported state")
        boot, session, uptime = (payload.get(key) for key in ("boot_id", "edge_session", "uptime_ms"))
        if any(value is not None and (not isinstance(value, str) or not value)
               for value in (boot, session)) or any(
            value is not None and (type(value) is not int or not 0 <= value <= 0xFFFFFFFF)
            for value in (uptime, frame_seq)
        ):
            raise ValueError("invalid reported state identity")
        previous = self.reported_state(actuator_key)
        if (previous is not None and boot is not None and session is not None
                and previous["boot_id"] == boot and previous["edge_session"] == session
                and all(value is not None for value in
                        (uptime, frame_seq, previous["uptime_ms"], previous["frame_seq"]))):
            if frame_seq == previous["frame_seq"]:
                same = (uptime == previous["uptime_ms"] and state == previous["state"]
                        and basis == previous["basis"]
                        and payload.get("command_uuid") == previous["command_uuid"])
                return "duplicate" if same else "conflict"
            if (((frame_seq - previous["frame_seq"]) & 0xFFFFFFFF) >= 0x80000000
                    or ((uptime - previous["uptime_ms"]) & 0xFFFFFFFF) >= 0x80000000):
                return "out_of_order"
        self._execute(
            "INSERT INTO reported_states(actuator_key, state, basis, observed_at, command_uuid, "
            "boot_id, edge_session, uptime_ms, frame_seq) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(actuator_key) DO UPDATE SET "
            "state = excluded.state, basis = excluded.basis, observed_at = excluded.observed_at, "
            "command_uuid = excluded.command_uuid, boot_id = excluded.boot_id, "
            "edge_session = excluded.edge_session, uptime_ms = excluded.uptime_ms, "
            "frame_seq = excluded.frame_seq",
            (actuator_key, state, basis, observed_at, payload.get("command_uuid"),
             boot, session, uptime, frame_seq),
        )
        return "inserted"

    def reported_state(self, actuator_key: str) -> Mapping[str, Any] | None:
        row = self._execute(
            "SELECT actuator_key, state, basis, observed_at, command_uuid, "
            "boot_id, edge_session, uptime_ms, frame_seq "
            "FROM reported_states WHERE actuator_key = ?",
            (actuator_key,),
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["state"] = int(result["state"])
        return result

    def record_smart_rule_intent(
        self,
        actuator_key: str,
        target_state: int,
        command_uuid: str,
        rule_uuid: str,
        rule_version: int,
        evidence_key: str,
        *,
        requested_at: str,
    ) -> None:
        self._execute(
            "INSERT INTO smart_rule_intents(actuator_key, target_state, command_uuid, rule_uuid, "
            "rule_version, evidence_key, requested_at) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(actuator_key) DO UPDATE SET target_state = excluded.target_state, "
            "command_uuid = excluded.command_uuid, rule_uuid = excluded.rule_uuid, "
            "rule_version = excluded.rule_version, evidence_key = excluded.evidence_key, "
            "requested_at = excluded.requested_at",
            (
                actuator_key,
                target_state,
                command_uuid,
                rule_uuid,
                rule_version,
                evidence_key,
                requested_at,
            ),
        )

    def smart_rule_intent(self, actuator_key: str) -> Mapping[str, Any] | None:
        row = self._execute(
            "SELECT actuator_key, target_state, command_uuid, rule_uuid, rule_version, "
            "evidence_key, requested_at FROM smart_rule_intents WHERE actuator_key = ?",
            (actuator_key,),
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["target_state"] = int(result["target_state"])
        result["rule_version"] = int(result["rule_version"])
        return result

    def authority_change(self, change_uuid: str) -> Mapping[str, Any] | None:
        row = self._execute("SELECT payload_json, payload_hash FROM control_authority_changes WHERE change_uuid = ?",
                            (change_uuid,)).fetchone()
        if row is None:
            return None
        change = json.loads(row["payload_json"])
        if authority.change_hash(change) != row["payload_hash"] or change["change_uuid"] != change_uuid:
            raise StoreError("control authority history is inconsistent")
        return change

    def authority_head(self, site_key: str, device_key: str, actuator_key: str) -> Mapping[str, Any] | None:
        row = self._execute("SELECT change_uuid FROM control_authority_heads WHERE site_key = ? AND device_key = ? AND actuator_key = ?",
                            (site_key, device_key, actuator_key)).fetchone()
        if row is None:
            return None
        change = self.authority_change(row["change_uuid"])
        if change is None or (change["site_key"], change["device_key"], change["actuator_key"]) != (site_key, device_key, actuator_key):
            raise StoreError("control authority head is inconsistent")
        return change

    def record_authority_change(self, change: Mapping[str, Any]) -> int:
        """Prepared metadata only. Future admission must include this BEFORE physical I/O."""
        if not self._transaction_depth:
            raise StoreError("control authority requires owner transaction")
        digest = authority.change_hash(change)
        existing = self.authority_change(change["change_uuid"])
        if existing is not None:
            if _canonical_json(existing) != _canonical_json(change):
                raise StoreError("control authority idempotency conflict")
            item = self.authority_publication(change["change_uuid"])
            if item is None or item["payload"] != change or item["topic"] != authority.OUTBOX_TOPIC:
                raise StoreError("control authority publication is inconsistent")
            return item["id"]
        current = self.authority_head(change["site_key"], change["device_key"], change["actuator_key"])
        authority.validate_transition(change, current=current)
        if change["reason"] == "local_command":
            if self.local_command_authority(change["command_uuid"]) is not None:
                raise StoreError("original command already changed authority")
            command = self.command_record(change["command_uuid"])
            if command is None or command["origin"] != "local_recovery":
                raise StoreError("control authority requires original recovery intent")
            original = command["payload"]
            registration = original["local_registration"]
            if (original.get("local_site_key") != change["site_key"]
                    or registration["device_key"] != change["device_key"]
                    or command["actuator_key"] != change["actuator_key"]
                    or registration["actor"]["kind"] != "local_recovery"
                    or original.get("local_intent_hash") != intent_hash(registration)):
                raise StoreError("control authority provenance conflict")
        item_id = self.enqueue_outbox(authority.OUTBOX_TOPIC, change, authority.publication_key(change["change_uuid"]))
        self._execute("INSERT INTO control_authority_changes(change_uuid, site_key, device_key, actuator_key, "
                      "previous_change_uuid, command_uuid, payload_hash, payload_json, outbox_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (change["change_uuid"], change["site_key"], change["device_key"], change["actuator_key"],
                       change["previous_change_uuid"], change["command_uuid"], digest, _canonical_json(change), item_id))
        self._execute("INSERT INTO control_authority_heads(site_key, device_key, actuator_key, change_uuid) VALUES (?, ?, ?, ?) "
                      "ON CONFLICT(site_key, device_key, actuator_key) DO UPDATE SET change_uuid = excluded.change_uuid",
                      (change["site_key"], change["device_key"], change["actuator_key"], change["change_uuid"]))
        return item_id

    def authority_publication(self, change_uuid: str) -> Mapping[str, Any] | None:
        row = self._execute("SELECT outbox_id FROM control_authority_changes WHERE change_uuid = ?", (change_uuid,)).fetchone()
        return None if row is None else self.outbox_record(int(row["outbox_id"]))

    def local_command_authority(self, command_uuid: str) -> Mapping[str, Any] | None:
        row = self._execute("SELECT outbox_id FROM control_authority_changes WHERE command_uuid = ?", (command_uuid,)).fetchone()
        return None if row is None else self.outbox_record(int(row["outbox_id"]))

    def pending_authority_publications(self, *, due_at: str) -> Iterator[Mapping[str, Any]]:
        # Dependencies filtered BEFORE LIMIT: one blocked actuator cannot starve others.
        rows = self._execute(
            "SELECT o.id FROM control_authority_changes c JOIN outbox o ON o.id = c.outbox_id "
            "WHERE o.status = 'pending' AND (o.next_attempt_at IS NULL OR o.next_attempt_at <= ?) "
            "AND (c.previous_change_uuid IS NULL OR EXISTS (SELECT 1 FROM control_authority_changes p "
            "JOIN outbox r ON r.id = p.outbox_id WHERE p.change_uuid = c.previous_change_uuid "
            "AND r.status = 'sent' AND r.receipt_status IN ('accepted', 'duplicate') AND r.receipt_json IS NOT NULL)) "
            "AND (c.command_uuid IS NULL OR EXISTS (SELECT 1 FROM outbox r WHERE r.idempotency_key = ? || c.command_uuid "
            "AND r.topic = ? AND r.status = 'sent' AND r.receipt_status IN ('accepted', 'duplicate') AND r.receipt_json IS NOT NULL)) "
            "ORDER BY o.id LIMIT 1", (due_at, registration_key(""), OUTBOX_TOPIC)).fetchall()
        for row in rows:
            yield self.outbox_record(int(row["id"]))

    def record_authority_receipt(self, item_id: int, receipt: Mapping[str, Any]) -> None:
        item = self.outbox_record(item_id)
        if not self._transaction_depth or item is None or item["topic"] != authority.OUTBOX_TOPIC:
            raise StoreError("authority receipt requires publication and owner transaction")
        change = self.authority_change(item["payload"]["change_uuid"])
        if change is None or change != item["payload"] or item["idempotency_key"] != authority.publication_key(change["change_uuid"]):
            raise StoreError("authority publication differs from original history")
        authority.validate_receipt(receipt, change=change)
        if item["status"] == "sent":
            if item["receipt"] != receipt:
                raise StoreError("conflicting authority receipt")
            return
        self._execute("UPDATE outbox SET status = 'sent', receipt_status = ?, receipt_json = ?, terminal_at = ?, next_attempt_at = NULL, last_error_code = NULL WHERE id = ?",
                      ("accepted" if receipt["status"] == "registered" else "duplicate", _canonical_json(receipt), receipt["registered_at"], item_id))

    def block_authority_publication(self, item_id: int) -> None:
        item = self.outbox_record(item_id)
        if not self._transaction_depth or item is None or item["topic"] != authority.OUTBOX_TOPIC or item["status"] != "pending":
            raise StoreError("authority block requires pending publication and owner transaction")
        self._execute("UPDATE outbox SET status = 'sent', receipt_status = 'rejected', last_error_code = 'authority.intervention_required', terminal_at = ? WHERE id = ?",
                      (_utc_now(), item_id))

    def enqueue_outbox(self, topic: str, payload: Mapping[str, Any], idempotency_key: str) -> int:
        if not topic or not idempotency_key:
            raise ValueError("topic and idempotency_key are required")
        try:
            cursor = self._execute(
                "INSERT INTO outbox(topic, payload_json, idempotency_key, created_at, command_uuid) "
                "VALUES (?, ?, ?, ?, ?)",
                (topic, _canonical_json(payload), idempotency_key, _utc_now(), _command_link(topic, payload)),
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
        self, limit: int, *, due_at: str | None = None, topic: str | None = None
    ) -> Iterator[Mapping[str, Any]]:
        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000")
        if due_at is not None and (not isinstance(due_at, str) or not due_at):
            raise ValueError("due_at must be a nonempty timestamp when present")
        due_clause = "" if due_at is None else "AND (next_attempt_at IS NULL OR next_attempt_at <= ?) "
        parameters: tuple[Any, ...] = (limit,) if due_at is None else (due_at, limit)
        topic_clause = "" if topic is None else "AND topic = ? "
        if topic is not None:
            parameters = (*parameters[:-1], topic, limit)
        rows = self._execute(
            "SELECT id, topic, payload_json, idempotency_key, attempts, created_at, "
            "next_attempt_at, last_error_code, receipt_status, receipt_json, terminal_at "
            "FROM outbox WHERE status = 'pending' " + due_clause + topic_clause + "ORDER BY id LIMIT ?",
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

    def pending_sync_outbox(self, limit: int) -> Iterator[Mapping[str, Any]]:
        """Filter dependent results BEFORE LIMIT, so local conflicts cannot starve telemetry."""
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("sync outbox limit must be between 1 and 1000")
        rows = self._execute(
            "SELECT o.id FROM outbox o WHERE o.status = 'pending' AND o.topic NOT IN (?, ?) "
            "AND NOT EXISTS (SELECT 1 FROM command_inbox c WHERE c.command_uuid = o.command_uuid "
            "AND c.origin IN ('smart_rule', 'local_recovery', 'automation') AND NOT EXISTS (SELECT 1 FROM outbox r "
            "WHERE r.idempotency_key = ? || c.command_uuid AND r.topic = ? "
            "AND r.status = 'sent' AND r.receipt_status IN ('accepted', 'duplicate') "
            "AND r.receipt_json IS NOT NULL)) "
            "AND NOT EXISTS (SELECT 1 FROM command_inbox c WHERE c.command_uuid = o.command_uuid "
            "AND c.origin = 'local_recovery' AND NOT EXISTS (SELECT 1 FROM control_authority_changes a "
            "JOIN outbox r ON r.id = a.outbox_id WHERE a.command_uuid = c.command_uuid AND r.status = 'sent' "
            "AND r.receipt_status IN ('accepted', 'duplicate') AND r.receipt_json IS NOT NULL)) "
            # Original authority dependencies must be filtered BEFORE LIMIT. A
            # backlog of waiting/rejected facts cannot hide ready health/telemetry.
            # Missing/corrupt evidence is still selected for explicit validation.
            "AND NOT EXISTS (SELECT 1 FROM control_authority_changes a JOIN outbox r ON r.id=a.outbox_id "
            "WHERE o.topic=? AND a.change_uuid IN (json_extract(o.payload_json, '$.proof.change_uuid'), "
            "json_extract(o.payload_json, '$.proof.requested_change_uuid'), "
            "json_extract(o.payload_json, '$.proof.observed_change_uuid')) "
            "AND (r.status!='sent' OR r.receipt_status NOT IN ('accepted','duplicate') OR r.receipt_json IS NULL)) "
            "ORDER BY o.id LIMIT ?",
            (OUTBOX_TOPIC, authority.OUTBOX_TOPIC, registration_key(""), OUTBOX_TOPIC, policy_omission.OUTBOX_TOPIC, limit),
        ).fetchall()
        for row in rows:
            yield self.outbox_record(int(row["id"]))

    def pending_local_command_registrations(self, *, due_at: str) -> Iterator[Mapping[str, Any]]:
        # Filter dependencies BEFORE LIMIT: a waiting calendar cannot hide the
        # recovery fact needed by an earlier authority predecessor. Broken or
        # rejected dependencies are selected for explicit validation/blocking.
        rows = self._execute(
            "SELECT o.id FROM outbox o LEFT JOIN command_inbox c ON c.command_uuid=o.command_uuid "
            "LEFT JOIN control_authority_changes a ON a.change_uuid="
            "json_extract(c.payload_json, '$.local_registration.authority_change_uuid') "
            "LEFT JOIN outbox r ON r.id=a.outbox_id WHERE o.topic=? AND o.status='pending' "
            "AND (o.next_attempt_at IS NULL OR o.next_attempt_at<=?) "
            "AND (c.origin IS NULL OR c.origin!='automation' OR a.change_uuid IS NULL OR r.id IS NULL OR r.status='sent') "
            "ORDER BY o.id LIMIT 1", (OUTBOX_TOPIC, due_at),
        ).fetchall()
        for row in rows:
            yield self.outbox_record(int(row["id"]))

    def local_command_registration(self, command_uuid: str) -> Mapping[str, Any] | None:
        row = self._execute("SELECT id FROM outbox WHERE topic = ? AND idempotency_key = ?",
                            (OUTBOX_TOPIC, registration_key(command_uuid))).fetchone()
        return None if row is None else self.outbox_record(int(row["id"]))

    def record_local_command_receipt(self, item_id: int, receipt: Mapping[str, Any]) -> None:
        item = self.outbox_record(item_id)
        if item is None or item["topic"] != OUTBOX_TOPIC or not self._transaction_depth:
            raise StoreError("local receipt requires registration and owner transaction")
        command = self.command_record(item["payload"]["command_uuid"])
        if command is None or command["origin"] not in LOCAL_ORIGINS:
            raise StoreError("local receipt lacks original intent")
        validate_receipt(receipt, registration=command["payload"]["local_registration"])
        raw = _canonical_json(receipt)
        if item["status"] == "sent":
            if item["receipt"] != receipt:
                raise StoreError("conflicting local command receipt")
            return
        # receipt_status describes delivery in the shared queue, NOT physical ACK.
        # Preserve the actual registered/duplicate receipt verbatim in receipt_json.
        self._execute(
            "UPDATE outbox SET status = 'sent', receipt_status = ?, receipt_json = ?, "
            "terminal_at = ?, next_attempt_at = NULL, last_error_code = NULL WHERE id = ?",
            ("accepted" if receipt["status"] == "registered" else "duplicate", raw,
             receipt["registered_at"], item_id),
        )

    def block_local_command_registration(self, item_id: int, *, error_code: str) -> None:
        item = self.outbox_record(item_id)
        if (not self._transaction_depth or item is None or item["topic"] != OUTBOX_TOPIC
                or item["status"] != "pending"):
            raise StoreError("local registration block requires pending item and owner transaction")
        self._execute(
            "UPDATE outbox SET status = 'sent', receipt_status = 'rejected', "
            "last_error_code = ?, terminal_at = ? WHERE id = ?",
            (error_code, _utc_now(), item_id),
        )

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
        item = self.outbox_record(item_id)
        if item is not None and item["topic"] in {OUTBOX_TOPIC, authority.OUTBOX_TOPIC}:
            raise StoreError("local registrations require their own validated receipt")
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

    def recovery_state(self) -> tuple[RecoveryCredential, RecoveryGuard] | None:
        row = self._execute("SELECT * FROM local_recovery WHERE singleton = 1").fetchone()
        if row is None:
            return None
        try:
            credential = RecoveryCredential(
                row["principal_uuid"], row["generation"], row["salt"], row["verifier"], row["profile"],
            )
            raw = row["failures_json"]
            if not isinstance(raw, str) or len(raw) > 256:
                raise ValueError
            failures = json.loads(raw)
            if type(failures) is not list:
                raise ValueError
            guard = RecoveryGuard(tuple(failures), row["blocked_until"])
        except (ValueError, TypeError, KeyError):
            raise StoreError("invalid local recovery state") from None
        return credential, guard

    def replace_recovery_credential(self, credential: RecoveryCredential, *, changed_at: str) -> None:
        if not self._transaction_depth:
            raise StoreError("local recovery update requires owner transaction")
        parse_utc(changed_at)
        previous = self.recovery_state()
        if previous is not None and (
            previous[0].principal_uuid != credential.principal_uuid
            or previous[0].generation == credential.generation
        ):
            raise StoreError("local recovery rotation must preserve principal and change generation")
        self._execute(
            "INSERT INTO local_recovery(singleton, principal_uuid, generation, profile, salt, "
            "verifier, changed_at) VALUES (1, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(singleton) DO UPDATE SET generation = excluded.generation, "
            "profile = excluded.profile, salt = excluded.salt, verifier = excluded.verifier, "
            "changed_at = excluded.changed_at, failures_json = '[]', blocked_until = NULL",
            (credential.principal_uuid, credential.generation, credential.profile,
             credential.salt, credential.verifier, changed_at),
        )

    def save_recovery_guard(self, generation: str, guard: RecoveryGuard) -> None:
        if not self._transaction_depth:
            raise StoreError("local recovery update requires owner transaction")
        cursor = self._execute(
            "UPDATE local_recovery SET failures_json = ?, blocked_until = ? "
            "WHERE singleton = 1 AND generation = ?",
            (json.dumps(guard.failures, separators=(",", ":")), guard.blocked_until, generation),
        )
        if cursor.rowcount != 1:
            raise StoreError("local recovery generation changed")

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
            rebuild = version == 13
            if rebuild:
                connection.execute("PRAGMA foreign_keys = OFF")
            try:
                connection.executescript("BEGIN IMMEDIATE;\n" + _MIGRATIONS[version])
                if version == 8:
                    self._migrate_command_links(connection)
                connection.execute("INSERT INTO edge_schema_versions(version, applied_at) VALUES (?, ?)",
                                   (version, _utc_now()))
                if rebuild and connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise StoreError("calendar migration foreign key violation")
                connection.execute("COMMIT")
            except BaseException:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise
            finally:
                if rebuild:
                    connection.execute("PRAGMA foreign_keys = ON")
        if self.schema_version != SCHEMA_VERSION:
            raise StoreError(f"unsupported Edge store schema version {self.schema_version}")

    def _migrate_command_links(self, connection: sqlite3.Connection) -> None:
        # Python JSON avoids requiring an optional SQLite JSON extension on Jetson.
        for row in connection.execute("SELECT id, topic, payload_json FROM outbox"):
            payload = _migration_payload(row["payload_json"])
            connection.execute("UPDATE outbox SET command_uuid = ? WHERE id = ?",
                               (_command_link(row["topic"], payload), row["id"]))
        for row in connection.execute(
            "SELECT command_uuid, payload_json, received_at FROM command_inbox WHERE origin = 'smart_rule'"
        ):
            payload = _migration_payload(row["payload_json"])
            if isinstance(payload.get("local_registration"), dict):
                # Only copy already recorded facts from v7; NEVER invent an actor.
                connection.execute(
                    "INSERT INTO outbox(topic, payload_json, idempotency_key, created_at, command_uuid) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (OUTBOX_TOPIC, _canonical_json({"command_uuid": row["command_uuid"]}),
                     registration_key(row["command_uuid"]), row["received_at"], row["command_uuid"]),
                )
            else:
                connection.execute(
                    "INSERT INTO journal(event_type,aggregate_id,payload_json,created_at) VALUES (?, ?, ?, ?)",
                    ("local_command.registration_unavailable", row["command_uuid"],
                     _canonical_json({"code": "registration.provenance_unavailable"}), _utc_now()),
                )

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


def _calendar_stamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _automation_cursor_row(row: sqlite3.Row) -> AutomationCursor:
    from ...domain.automation_planning import AutomationCursor
    try:
        initial = parse_calendar_utc(row["initialized_at"])
        advanced = parse_calendar_utc(row["last_advanced_at"])
        due = None if row["next_due_at"] is None else parse_calendar_utc(row["next_due_at"])
        occurrence_id(row["rule_uuid"], row["initialized_at"])
        validate_revision(row["definition_hash"])
        if (type(row["rule_version"]) is not int or not 1 <= row["rule_version"] <= 4294967295
                or advanced < initial or (due is not None and (due < initial or due < advanced))):
            raise ValueError("invalid stored cursor chronology")
    except (ValueError, TypeError, ProtocolViolation) as error:
        raise StoreError("corrupt stored Automation cursor") from error
    return AutomationCursor(row["rule_uuid"], row["rule_version"], row["definition_hash"], initial, due, advanced)


def _automation_occurrence_row(row: sqlite3.Row) -> Mapping[str, Any]:
    try:
        definition = validate_definition(json.loads(row["definition_json"]))
        serialized = _canonical_json(definition)
        due = parse_calendar_utc(row["scheduled_for"])
        recorded = parse_calendar_utc(row["recorded_at"])
        validate_revision(row["snapshot_revision"])
        expected_status = "skipped" if recorded - due > timedelta(
            seconds=definition["schedule"]["misfire_grace_seconds"]
        ) else "recorded"
        if (row["rule_uuid"] != definition["rule_uuid"] or row["rule_version"] != definition["version"]
                or row["execution_uuid"] != occurrence_id(row["rule_uuid"], row["scheduled_for"])
                or serialized != row["definition_json"] or recorded < due
                or row["status_key"] != expected_status
                or hashlib.sha256(serialized.encode("ascii")).hexdigest() != row["definition_hash"]):
            raise ValueError("stored occurrence metadata mismatch")
    except (ValueError, TypeError, ProtocolViolation) as error:
        raise StoreError("corrupt stored Automation occurrence") from error
    return {key: row[key] for key in (
        "execution_uuid", "rule_uuid", "rule_version", "scheduled_for", "recorded_at",
        "status_key", "snapshot_revision",
    )} | {"definition": definition}


def _automation_row(row: sqlite3.Row) -> Mapping[str, Any]:
    try:
        payload = validate_definition(json.loads(row["payload_json"]))
        serialized = _canonical_json(payload)
        if (payload["rule_uuid"] != row["rule_uuid"] or payload["version"] != row["version"]
                or serialized != row["payload_json"]
                or hashlib.sha256(serialized.encode("ascii")).hexdigest() != row["payload_hash"]):
            raise ValueError("stored metadata mismatch")
        parse_utc(row["installed_at"])
    except (ValueError, TypeError, ProtocolViolation) as error:
        raise StoreError("corrupt stored Automation definition") from error
    return payload


def _canonical_json(payload: Mapping[str, Any]) -> str:
    try:
        return json.dumps(payload, separators=(",", ":"), sort_keys=True, ensure_ascii=True, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError("payload must be JSON serializable") from error


def _command_link(topic: str, payload: Mapping[str, Any]) -> str | None:
    if topic in {"automation_omission", "automation_omission_v2"}:
        value = payload.get("winner_command_uuid")
        return value if isinstance(value, str) and value else None
    if topic in {OUTBOX_TOPIC, "command_received", "command_accepted", "command_result", "command_rejected"}:
        value = payload.get("command_uuid")
        return value if isinstance(value, str) and value else None
    return None


def _migration_payload(raw: str) -> Mapping[str, Any]:
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError):
        raise StoreError("malformed Edge payload during upgrade") from None
    if not isinstance(payload, Mapping):
        raise StoreError("malformed Edge payload during upgrade")
    return payload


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
        "origin": row["origin"],
        "actuator_key": row["actuator_key"],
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
