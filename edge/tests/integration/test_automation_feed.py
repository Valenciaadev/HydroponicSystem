import asyncio
from contextlib import closing
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import _MIGRATIONS
from hydrobox_edge.application.automation_feed import AutomationFeedCoordinator
from hydrobox_edge.domain.automations import REVISION_KEY
from hydrobox_edge.domain.errors import ProtocolViolation, StoreError, TransientAdapterError
from hydrobox_edge.ports.central_api import AutomationPage


NOW = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)
STAMP = "2026-11-03T12:00:00.000Z"
GOLDEN = json.loads((Path(__file__).resolve().parents[3] / "protocol" / "automation" /
                     "v1" / "golden_definitions.json").read_text(encoding="utf-8"))["definitions"]


def rule(number=1, version=1):
    result = deepcopy(GOLDEN[0])
    result.update(rule_uuid=f"00000000-0000-4000-8000-{number:012x}", version=version)
    return result


class ScriptedApi:
    def __init__(self, *pages):
        self.pages = list(pages)
        self.calls = []

    async def fetch_automations(self, cursor, revision):
        self.calls.append((cursor, revision))
        page = self.pages.pop(0)
        if isinstance(page, BaseException):
            raise page
        return page


class StoreFixture:
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "edge.sqlite3"
        self.store = SQLiteEventStore(self.path)
        self.store.open()

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def install(self, definitions, revision="a" * 64):
        return self.store.replace_automations(
            definitions, updated_at=STAMP, revision=revision,
            expected_revision=self.store.metadata(REVISION_KEY),
        )

    def snapshot(self):
        return (list(self.store.automations()), self.store.metadata(REVISION_KEY),
                list(self.store.journal_events()))


class AutomationStoreTests(StoreFixture, unittest.TestCase):
    def test_other_calendar_updates_preserve_first_receipt_for_the_unchanged_version(self):
        self.install([rule(1), rule(2)])
        later = "2026-11-03T12:01:00.000Z"
        self.store.replace_automations([rule(1), rule(2, 2)], updated_at=later,
                                      revision="b" * 64, expected_revision="a" * 64)
        with closing(sqlite3.connect(self.path)) as db:
            receipts = dict(db.execute("SELECT rule_uuid, installed_at FROM automation_definitions_local"))
        self.assertEqual(receipts, {rule(1)["rule_uuid"]: STAMP, rule(2)["rule_uuid"]: later})
        self.assertEqual(list(self.store.automations()), [rule(1), rule(2, 2)])

    def test_all_action_and_schedule_definitions_survive_restart_without_commands(self):
        self.install(GOLDEN)
        self.store.close()
        self.store.open()
        self.assertEqual(self.store.schema_version, SCHEMA_VERSION)
        self.assertEqual(list(self.store.automations()), GOLDEN)
        self.assertEqual(self.store.metadata(REVISION_KEY), "a" * 64)
        self.assertEqual(self.store.operational_metrics()["commands_by_status"], {})
        self.assertEqual(list(self.store.pending_outbox(100)), [])
        self.assertTrue(self.store.integrity_check())

    def test_pause_delete_and_new_version_resume_are_atomic_and_durable(self):
        self.install([rule(1), rule(2)])
        self.install([rule(2)], "b" * 64)
        self.assertEqual(list(self.store.automations()), [rule(2)])
        self.install([], "c" * 64)
        self.store.close()
        self.store.open()
        before = self.snapshot()
        with self.assertRaisesRegex(StoreError, "version conflict"):
            self.install([rule(1)], "d" * 64)
        self.assertEqual(self.snapshot(), before)
        self.install([rule(1, 3)], "e" * 64)
        self.assertEqual(list(self.store.automations()), [rule(1, 3)])

    def test_version_regression_and_same_version_edit_reject_whole_snapshot(self):
        self.install([rule(1, 3), rule(2)])
        before = self.snapshot()
        changed = rule(1, 3)
        changed["schedule"]["time_of_day"] = "12:34:56"
        for definition in (rule(1, 2), changed):
            with self.subTest(definition=definition), self.assertRaises(StoreError):
                self.install([definition, rule(3)], "b" * 64)
            self.assertEqual(self.snapshot(), before)

    def test_replayed_snapshot_does_not_append_journal_and_revision_cannot_change_contents(self):
        self.install([rule()])
        before = self.snapshot()
        self.assertFalse(self.install([rule()]))
        self.assertEqual(self.snapshot(), before)
        with self.assertRaisesRegex(StoreError, "revision reused"):
            self.install([])
        self.assertEqual(self.snapshot(), before)

    def test_journal_failure_rolls_back_definitions_and_revision_together(self):
        self.install([rule()])
        before = self.snapshot()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TRIGGER synthetic_failure BEFORE INSERT ON journal "
                       "BEGIN SELECT RAISE(ABORT, 'synthetic disk failure'); END")
        with self.assertRaises(StoreError):
            self.install([rule(2)], "b" * 64)
        self.store.close()
        self.store.open()
        self.assertEqual(self.snapshot(), before)

    def test_invalid_duplicate_or_oversized_snapshot_never_replaces_valid_copy(self):
        self.install([rule()])
        before = self.snapshot()
        invalid = rule(2)
        invalid["is_enabled"] = False
        for definitions in ([rule(2), invalid], [rule(2), rule(2)], [rule()] * 10_001):
            with self.subTest(size=len(definitions)), self.assertRaises(ProtocolViolation):
                self.install(definitions, "b" * 64)
            self.assertEqual(self.snapshot(), before)

    def test_stored_corruption_is_rejected_before_exposing_or_replacing_definitions(self):
        for column, value in (("payload_json", "{"), ("payload_hash", "0" * 64),
                              ("version", 2), ("installed_at", "invalid")):
            with self.subTest(column=column):
                with closing(sqlite3.connect(self.path)) as db, db:
                    db.execute("DELETE FROM automation_definitions_local")
                    db.execute("DELETE FROM metadata WHERE key = ?", (REVISION_KEY,))
                self.install([rule(1), rule(2)])
                with closing(sqlite3.connect(self.path)) as db, db:
                    db.execute(f"UPDATE automation_definitions_local SET {column} = ? WHERE rule_uuid = ?",
                               (value, rule(2)["rule_uuid"]))
                with self.assertRaisesRegex(StoreError, "corrupt"):
                    next(self.store.automations())
                with self.assertRaisesRegex(StoreError, "corrupt"):
                    self.install([], "b" * 64)
                self.assertEqual(self.store.metadata(REVISION_KEY), "a" * 64)

    def test_upgrade_v9_preserves_existing_inbox_journal_outbox_and_rolls_back_failure(self):
        self.store.close()
        # A separate synthetic v9 store, not a downgraded production database.
        path = Path(self.directory.name) / "v9.sqlite3"
        with closing(sqlite3.connect(path)) as db, db:
            for version in range(1, 10):
                db.executescript(_MIGRATIONS[version])
                db.execute("INSERT INTO edge_schema_versions VALUES (?, ?)", (version, STAMP))
            db.execute("INSERT INTO journal(event_type, payload_json, created_at) VALUES ('old', '{}', ?)", (STAMP,))
            db.execute("INSERT INTO command_inbox(command_uuid, payload_hash, payload_json, status, received_at) "
                       "VALUES ('old', 'old-hash', '{}', 'expired', ?)", (STAMP,))
            db.execute("INSERT INTO outbox(topic, payload_json, idempotency_key, created_at) "
                       "VALUES ('health', '{}', 'old', ?)", (STAMP,))
            original = {table: db.execute(f"SELECT * FROM {table}").fetchall()
                        for table in ("journal", "command_inbox", "outbox")}
        upgraded = SQLiteEventStore(path)
        try:
            with patch.dict(_MIGRATIONS, {10: _MIGRATIONS[10] + "SELECT synthetic_missing_function();"}):
                with self.assertRaises(StoreError):
                    upgraded.open()
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT MAX(version) FROM edge_schema_versions").fetchone()[0], 9)
                self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='automation_definitions_local'").fetchone())
            upgraded.open()
            self.assertEqual(upgraded.schema_version, SCHEMA_VERSION)
            self.assertEqual(list(upgraded.automations()), [])
            self.assertIsNone(upgraded.metadata(REVISION_KEY))
            with closing(sqlite3.connect(path)) as db:
                for table, expected in original.items():
                    self.assertEqual(db.execute(f"SELECT * FROM {table}").fetchall(), expected)
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        finally:
            upgraded.close()


class AutomationFeedTests(StoreFixture, unittest.IsolatedAsyncioTestCase):
    async def pull(self, api, now=NOW):
        return await AutomationFeedCoordinator(store=self.store, central_api=api).pull_once(now=now)

    async def test_complete_download_installs_once_with_utc_time_and_distinct_revision(self):
        self.store.set_metadata("sync.smart_rules.revision.v1", "f" * 64)
        api = ScriptedApi(AutomationPage([rule(1)], "next", "a" * 64),
                          AutomationPage([rule(2)], None, "a" * 64))
        result = await self.pull(api, NOW.astimezone(timezone(timedelta(hours=-6))))
        self.assertEqual((result.received, result.changed), (2, True))
        self.assertEqual(api.calls, [(None, None), ("next", None)])
        self.assertEqual(self.store.metadata("sync.smart_rules.revision.v1"), "f" * 64)
        self.assertEqual(list(self.store.journal_events())[0]["payload"]["installed_at"], "2026-11-03T12:00:00.000000Z")
        self.assertEqual(list(self.store.automations()), [rule(1), rule(2)])

    async def test_receipt_is_after_all_pages_and_does_not_round_into_a_past_once(self):
        from hydrobox_edge.domain.automation_planning import initialize_cursor
        definition = deepcopy(GOLDEN[1])
        due = datetime.fromisoformat(definition["schedule"]["once_at"].replace("Z", "+00:00"))
        received = due + timedelta(microseconds=1)
        completed = False

        async def fetch(cursor, revision):
            nonlocal completed
            if cursor is None:
                return AutomationPage([deepcopy(GOLDEN[0])], "next", "a" * 64)
            self.assertEqual(cursor, "next")
            completed = True
            return AutomationPage([definition], None, "a" * 64)

        def clock():
            self.assertTrue(completed, "receipt clock read before the download completed")
            return received

        api = ScriptedApi()
        api.fetch_automations = fetch
        with patch("hydrobox_edge.application.automation_feed._receipt_time", side_effect=clock):
            await AutomationFeedCoordinator(store=self.store, central_api=api).pull_once()
        with closing(sqlite3.connect(self.path)) as db:
            stamp = db.execute("SELECT installed_at FROM automation_definitions_local").fetchone()[0]
        self.assertEqual(stamp, "2026-11-04T12:00:00.000001Z")
        cursor = initialize_cursor(definition, received_at=datetime.fromisoformat(stamp.replace("Z", "+00:00")))
        self.assertIsNone(cursor.next_due_at)

    async def test_injected_runtime_clock_is_read_only_after_the_last_calendar_page(self):
        from hydrobox_edge.adapters.simulation import FakeClock
        clock = FakeClock(NOW)
        first, second = rule(1), rule(2)
        for definition in (first, second):
            definition['schedule'] = dict(schedule_type='once', once_at='2026-11-03T12:00:01.000000Z', misfire_grace_seconds=300)
        class SlowApi(ScriptedApi):
            async def fetch_automations(self, cursor, revision):
                clock.advance_ms(1000)
                return await super().fetch_automations(cursor, revision)
        api = SlowApi(AutomationPage([first], 'next', 'a'*64), AutomationPage([second], None, 'a'*64))
        await AutomationFeedCoordinator(store=self.store, central_api=api, clock=clock).pull_once()
        with closing(sqlite3.connect(self.path)) as db:
            stamps = [row[0] for row in db.execute('SELECT installed_at FROM automation_definitions_local')]
        self.assertEqual(stamps, ['2026-11-03T12:00:02.000000Z']*2)
        from hydrobox_edge.domain.automation_planning import initialize_cursor
        cursor = initialize_cursor(first, received_at=clock.now_utc())
        self.assertIsNone(cursor.next_due_at)

    async def test_invalid_injected_receipt_clock_cannot_replace_the_cached_catalog(self):
        from types import SimpleNamespace
        self.install([rule()])
        before = self.snapshot()
        clock = SimpleNamespace(now_utc=lambda: datetime(2026, 11, 3, 12, 1))
        api = ScriptedApi(AutomationPage([rule(2)], None, 'b'*64))
        with self.assertRaises(ValueError):
            await AutomationFeedCoordinator(store=self.store, central_api=api, clock=clock).pull_once()
        self.assertEqual(self.snapshot(), before)

    async def test_invalid_remote_page_sequence_keeps_cache_and_next_valid_pull_recovers(self):
        from hydrobox_edge.domain.errors import RemoteProtocolViolation
        self.install([rule()])
        before = self.snapshot()
        broken = ScriptedApi(AutomationPage([rule(2)], 'next', 'b'*64), AutomationPage([rule(3)], None, 'c'*64))
        with self.assertRaises(RemoteProtocolViolation):
            await self.pull(broken)
        self.store.close()
        self.store.open()
        self.assertEqual(self.snapshot(), before)
        good = ScriptedApi(AutomationPage([rule(2)], None, 'b'*64))
        result = await self.pull(good)
        self.assertTrue(result.changed)
        self.assertEqual(list(self.store.automations()), [rule(2)])

    async def test_valid_not_modified_preserves_copy_and_journal(self):
        self.install([rule()])
        before = self.snapshot()
        api = ScriptedApi(AutomationPage((), None, "a" * 64, True))
        result = await self.pull(api)
        self.assertEqual((result.received, result.changed), (0, False))
        self.assertEqual(api.calls, [(None, "a" * 64)])
        self.assertEqual(self.snapshot(), before)

    async def test_partial_download_network_error_or_cancel_preserves_copy_after_restart(self):
        self.install([rule()])
        before = self.snapshot()
        for error in (TransientAdapterError("https.http_503"), asyncio.CancelledError()):
            api = ScriptedApi(AutomationPage([rule(2)], "next", "b" * 64), error)
            with self.subTest(error=type(error)), self.assertRaises(type(error)):
                await self.pull(api)
            self.store.close()
            self.store.open()
            self.assertEqual(self.snapshot(), before)

    async def test_bad_pages_or_revision_never_install_a_partial_snapshot(self):
        self.install([rule()])
        before = self.snapshot()
        first = AutomationPage([rule(2)], "next", "b" * 64)
        cases = [
            [first, AutomationPage([rule(3)], None, "c" * 64)],
            [first, AutomationPage([rule(2)], None, "b" * 64)],
            [first, AutomationPage([rule(1)], None, "b" * 64)],
            [first, AutomationPage([rule(3)], "next", "b" * 64)],
            [AutomationPage([], "next", "b" * 64)],
            [AutomationPage([rule()] * 101, None, "b" * 64)],
            [AutomationPage([], None, "invalid")],
            [AutomationPage([rule(2)], "", "b" * 64)],
            [first, AutomationPage([rule(3)], "other", "b" * 64),
             AutomationPage([rule(4)], "next", "b" * 64)],
        ]
        for pages in cases:
            with self.subTest(pages=pages), self.assertRaises(ProtocolViolation):
                await self.pull(ScriptedApi(*pages))
            self.assertEqual(self.snapshot(), before)

    async def test_invalid_304_is_not_an_install_or_success(self):
        with self.assertRaises(ProtocolViolation):
            await self.pull(ScriptedApi(AutomationPage([], None, "a" * 64, True)))
        self.install([rule()])
        before = self.snapshot()
        for pages in ([AutomationPage([], None, "b" * 64, True)],
                      [AutomationPage([rule()], None, "a" * 64, True)],
                      [AutomationPage([], "next", "a" * 64, True)],
                      [AutomationPage([rule(2)], "next", "b" * 64),
                       AutomationPage([], None, "a" * 64, True)]):
            with self.subTest(pages=pages), self.assertRaises(ProtocolViolation):
                await self.pull(ScriptedApi(*pages))
            self.assertEqual(self.snapshot(), before)

    async def test_page_limit_is_bounded_and_preserves_installed_copy(self):
        self.install([rule()])
        before = self.snapshot()
        api = ScriptedApi(*(AutomationPage([rule(n + 2)], str(n), "b" * 64) for n in range(100)))
        with self.assertRaisesRegex(ProtocolViolation, "page limit"):
            await self.pull(api)
        self.assertEqual(len(api.calls), 100)
        self.assertEqual(self.snapshot(), before)

    async def test_simultaneous_install_cannot_be_overwritten_by_an_older_download(self):
        self.install([rule()])
        entered, finish = asyncio.Event(), asyncio.Event()

        async def delayed(cursor, revision):
            entered.set()
            await finish.wait()
            return AutomationPage([rule(2)], None, "b" * 64)

        api = ScriptedApi()
        api.fetch_automations = delayed
        task = asyncio.create_task(self.pull(api))
        await entered.wait()
        self.install([rule(3)], "c" * 64)
        finish.set()
        with self.assertRaisesRegex(StoreError, "changed before installation"):
            await task
        self.assertEqual(list(self.store.automations()), [rule(3)])
        self.assertEqual(self.store.metadata(REVISION_KEY), "c" * 64)

    async def test_one_coordinator_serializes_overlapping_downloads(self):
        entered, finish = asyncio.Event(), asyncio.Event()
        api = ScriptedApi(AutomationPage([rule()], None, "a" * 64),
                          AutomationPage([], None, "a" * 64, True))
        fetch = api.fetch_automations

        async def delayed(cursor, revision):
            if not api.calls:
                entered.set()
                await finish.wait()
            return await fetch(cursor, revision)

        api.fetch_automations = delayed
        coordinator = AutomationFeedCoordinator(store=self.store, central_api=api)
        first = asyncio.create_task(coordinator.pull_once(now=NOW))
        await entered.wait()
        second = asyncio.create_task(coordinator.pull_once(now=NOW))
        finish.set()
        results = await asyncio.gather(first, second)
        self.assertEqual([result.changed for result in results], [True, False])
        self.assertEqual(api.calls, [(None, None), (None, "a" * 64)])
        self.assertEqual(len(list(self.store.journal_events())), 1)


if __name__ == "__main__":
    unittest.main()
