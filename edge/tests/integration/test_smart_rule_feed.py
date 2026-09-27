from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.smart_rule_feed import SmartRuleFeedCoordinator
from hydrobox_edge.domain.errors import ProtocolViolation
from hydrobox_edge.ports.central_api import SmartRulePage


NOW = datetime(2026, 9, 27, 12, 0, tzinfo=timezone.utc)


class ScriptedApi:
    def __init__(self, pages):
        self.pages = list(pages)
        self.calls = []

    async def fetch_smart_rules(self, cursor, revision):
        self.calls.append((cursor, revision))
        return self.pages.pop(0)


class SmartRuleFeedCoordinatorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.directory.name) / "edge.sqlite3")
        self.store.open()

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    async def test_applies_all_pages_and_revision_as_one_snapshot(self):
        old_revision = "0" * 64
        self.store.replace_smart_rules(
            [_rule(1)], updated_at="2026-09-26T00:00:00.000Z", revision=old_revision
        )
        revision = "a" * 64
        api = ScriptedApi(
            [
                SmartRulePage([_rule(2)], "page-2", revision),
                SmartRulePage([_rule(3)], None, revision),
            ]
        )
        coordinator = SmartRuleFeedCoordinator(store=self.store, central_api=api)

        result = await coordinator.pull_once(now=NOW)

        self.assertTrue(result.changed)
        self.assertEqual(result.received, 2)
        self.assertEqual(api.calls, [(None, old_revision), ("page-2", None)])
        self.assertEqual(
            [item["rule_uuid"] for item in self.store.smart_rules()],
            [_rule(2)["rule_uuid"], _rule(3)["rule_uuid"]],
        )
        self.assertEqual(self.store.metadata("sync.smart_rules.revision.v1"), revision)
        events = list(self.store.journal_events(event_type="smart_rules.snapshot_applied"))
        self.assertEqual(events[-1]["payload"]["rule_count"], 2)

    async def test_not_modified_preserves_the_installed_snapshot(self):
        revision = "b" * 64
        rule = _rule(4)
        self.store.replace_smart_rules(
            [rule], updated_at="2026-09-26T00:00:00.000Z", revision=revision
        )
        api = ScriptedApi([SmartRulePage((), None, revision, not_modified=True)])

        result = await SmartRuleFeedCoordinator(
            store=self.store, central_api=api
        ).pull_once(now=NOW)

        self.assertFalse(result.changed)
        self.assertEqual(list(self.store.smart_rules()), [rule])
        self.assertEqual(api.calls, [(None, revision)])

    async def test_revision_change_mid_pagination_never_mutates_last_good_snapshot(self):
        old_revision = "c" * 64
        old_rule = _rule(5)
        self.store.replace_smart_rules(
            [old_rule], updated_at="2026-09-26T00:00:00.000Z", revision=old_revision
        )
        api = ScriptedApi(
            [
                SmartRulePage([_rule(6)], "next", "d" * 64),
                SmartRulePage([_rule(7)], None, "e" * 64),
            ]
        )

        with self.assertRaisesRegex(ProtocolViolation, "changed"):
            await SmartRuleFeedCoordinator(
                store=self.store, central_api=api
            ).pull_once(now=NOW)

        self.assertEqual(list(self.store.smart_rules()), [old_rule])
        self.assertEqual(
            self.store.metadata("sync.smart_rules.revision.v1"), old_revision
        )


def _rule(number: int):
    return {
        "rule_uuid": f"00000000-0000-4000-8000-{number:012x}",
        "version": 1,
        "sensor_key": "air_temperature",
        "direction": "above",
        "threshold": 30.0,
        "hysteresis": 2.0,
        "debounce_seconds": 30,
        "cooldown_seconds": 300,
        "freshness_seconds": 60,
        "priority": 50,
        "actuator_key": f"fan_{number}",
        "actuator_type": "fan",
        "active_state": 1,
        "inactive_state": 0,
        "is_enabled": True,
    }


if __name__ == "__main__":
    unittest.main()
