from dataclasses import replace
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.adapters.local_password import ScryptRecoveryHasher
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import _MIGRATIONS
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.domain.local_recovery import (
    RecoveryCredential, RecoveryGuard, RecoveryUnavailable, password_bytes, parse_utc,
)
import sqlite3

PASSWORD = "synthetic recovery phrase - never a real credential"
PRINCIPAL = "11111111-1111-4111-8111-111111111111"
NOW = "2026-10-23T12:00:00.000Z"


def credential(password=PASSWORD, *, principal=PRINCIPAL):
    salt = b"0123456789abcdef"
    return RecoveryCredential(principal, str(uuid4()), salt, hashlib.sha256(password.encode() + salt).digest())


class RecoveryDomainTests(unittest.TestCase):
    def test_password_boundaries_preserve_unicode_and_spaces_without_truncation(self):
        for value in (" " * 15, "a" * 128, "🌱" * 128, " e\u0301 phrase with spaces "):
            self.assertEqual(password_bytes(value), value.encode("utf-8"))
        for value in (None, 123, "a" * 14, "a" * 129, "a" * 14 + "\ud800"):
            with self.subTest(value=type(value)), self.assertRaises(ValueError):
                password_bytes(value)

    def test_credential_rejects_unknown_profile_cost_or_bad_secret_sizes(self):
        record = credential()
        for changes in ({"profile": "scrypt-weak"}, {"salt": b"short"}, {"verifier": b"short"},
                        {"principal_uuid": "not-an-api-id"}, {"generation": "invalid"}):
            with self.subTest(changes=list(changes)), self.assertRaises(ValueError):
                replace(record, **changes)
        self.assertNotIn(record.salt.decode(), repr(record))
        self.assertNotIn(record.verifier.hex(), repr(record))

    def test_guard_is_bounded_and_requires_utc(self):
        for values in (RecoveryGuard(), RecoveryGuard((NOW,) * 5, NOW)):
            self.assertLessEqual(len(values.failures), 5)
        for values in ((NOW,) * 6, ("2026-10-23Z",), ("2026-10-23T12:00:00",), ("x" * 100,)):
            with self.assertRaises(ValueError):
                RecoveryGuard(values)
        self.assertEqual(parse_utc(NOW), datetime(2026, 10, 23, 12, tzinfo=timezone.utc))

    def test_hasher_uses_fixed_cost_and_compares_derived_bytes(self):
        hasher = ScryptRecoveryHasher()
        with patch("hydrobox_edge.adapters.local_password.hashlib.scrypt", return_value=b"v" * 32) as derive:
            record = hasher.create(PASSWORD)
            self.assertTrue(hasher.verify(PASSWORD, record))
            self.assertFalse(hasher.verify("short", record))
            self.assertEqual(derive.call_count, 2)
            self.assertEqual(derive.call_args.kwargs,
                             {"salt": record.salt, "n": 65536, "r": 8, "p": 2,
                              "maxmem": 96 * 1024**2, "dklen": 32})
        with patch("hydrobox_edge.adapters.local_password.hashlib.scrypt", side_effect=MemoryError("secret")):
            with self.assertRaises(RecoveryUnavailable) as raised:
                hasher.verify(PASSWORD, record)
            self.assertNotIn("secret", str(raised.exception))


class RecoveryStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)
        self.record = credential()

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def test_fresh_install_is_unprovisioned_and_credentials_survive_reopen(self):
        self.store.open()
        self.assertIsNone(self.store.recovery_state())
        with self.store.transaction():
            self.store.replace_recovery_credential(self.record, changed_at=NOW)
            self.store.save_recovery_guard(self.record.generation, RecoveryGuard((NOW,), NOW))
        self.store.close()
        self.store.open()
        self.assertEqual(self.store.recovery_state(), (self.record, RecoveryGuard((NOW,), NOW)))
        self.assertEqual(list(self.store.pending_outbox(10)), [])

    def test_v6_upgrade_preserves_old_evidence_and_does_not_create_recovery_account(self):
        with sqlite3.connect(self.path) as connection:
            for version in range(1, 7):
                connection.executescript(_MIGRATIONS[version])
                connection.execute("INSERT INTO edge_schema_versions VALUES (?, ?)", (version, NOW))
                connection.commit()
            connection.execute("INSERT INTO metadata VALUES ('probe', 'preserved')")
            connection.execute("INSERT INTO reported_states(actuator_key, state, basis, observed_at) "
                               "VALUES ('fan', 1, 'output_applied', ?)", (NOW,))
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.assertEqual(self.store.metadata("probe"), "preserved")
        self.assertEqual(self.store.reported_state("fan")["state"], 1)
        self.assertIsNone(self.store.recovery_state())

    def test_failed_v7_migration_rolls_back_table_and_version(self):
        with sqlite3.connect(self.path) as connection:
            for version in range(1, 7):
                connection.executescript(_MIGRATIONS[version])
                connection.execute("INSERT INTO edge_schema_versions VALUES (?, ?)", (version, NOW))
                connection.commit()
        with patch.dict(_MIGRATIONS, {7: _MIGRATIONS[7] + "\nINVALID SQL;"}):
            with self.assertRaises(StoreError):
                self.store.open()
        self.assertIsNone(self.store._connection)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute("SELECT MAX(version) FROM edge_schema_versions").fetchone()[0], 6)
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='local_recovery'").fetchone())
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)

    def test_credential_and_guard_require_transaction_and_generation(self):
        self.store.open()
        with self.assertRaises(StoreError):
            self.store.replace_recovery_credential(self.record, changed_at=NOW)
        with self.store.transaction():
            self.store.replace_recovery_credential(self.record, changed_at=NOW)
        with self.assertRaises(StoreError), self.store.transaction():
            self.store.save_recovery_guard(str(uuid4()), RecoveryGuard())
        for invalid in (self.record, credential(principal=str(uuid4()))):
            with self.assertRaises(StoreError), self.store.transaction():
                self.store.replace_recovery_credential(invalid, changed_at=NOW)

    def test_failed_rotation_rolls_back_credential_guard_and_audit(self):
        self.store.open()
        with self.store.transaction():
            self.store.replace_recovery_credential(self.record, changed_at=NOW)
            self.store.save_recovery_guard(self.record.generation, RecoveryGuard((NOW,), NOW))
        with self.assertRaises(RuntimeError), self.store.transaction():
            self.store.replace_recovery_credential(credential(), changed_at=NOW)
            self.store.append_journal("local.recovery.rotated", {"safe": True})
            raise RuntimeError("injected")
        self.assertEqual(self.store.recovery_state(), (self.record, RecoveryGuard((NOW,), NOW)))
        self.assertEqual(list(self.store.journal_events()), [])

    def test_corrupt_persisted_guard_is_not_treated_as_unprovisioned(self):
        self.store.open()
        with self.store.transaction():
            self.store.replace_recovery_credential(self.record, changed_at=NOW)
        self.store._execute("UPDATE local_recovery SET failures_json='{}'")
        with self.assertRaises(StoreError):
            self.store.recovery_state()
