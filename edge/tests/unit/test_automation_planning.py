from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import unittest

from hydrobox_edge.domain.automation_planning import (
    CalendarClockUnavailable, initialize_cursor, plan_step,
)
from hydrobox_edge.domain.errors import ProtocolViolation


FIXTURE = Path(__file__).resolve().parents[3] / "protocol" / "automation" / "v1" / "golden_definitions.json"
GOLDEN = json.loads(FIXTURE.read_text(encoding="utf-8"))["definitions"]


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class AutomationPlanningTests(unittest.TestCase):
    def test_first_receipt_does_not_recover_old_once_even_inside_misfire(self):
        definition = deepcopy(GOLDEN[1])
        due = utc(definition["schedule"]["once_at"])
        cursor = initialize_cursor(definition, received_at=due + timedelta(seconds=1))
        result = plan_step(definition, cursor, now=due + timedelta(seconds=2))
        self.assertIsNone(cursor.next_due_at)
        self.assertEqual(result.status, "exhausted")
        self.assertIsNone(result.execution_uuid)

    def test_first_receipt_includes_the_exact_once_instant(self):
        definition = GOLDEN[1]
        due = utc(definition["schedule"]["once_at"])
        cursor = initialize_cursor(definition, received_at=due)
        result = plan_step(definition, cursor, now=due)
        self.assertEqual(result.status, "due")
        self.assertEqual(result.scheduled_for, due)
        self.assertIsNone(result.cursor.next_due_at)
        self.assertEqual(plan_step(definition, result.cursor, now=due).status, "exhausted")

    def test_first_receipt_daily_skips_past_today_and_keeps_site_timezone(self):
        definition = GOLDEN[0]  # 08:30 Mexico City == 14:30 UTC.
        cursor = initialize_cursor(definition, received_at=utc("2026-11-04T14:32:00Z"))
        self.assertEqual(cursor.next_due_at, utc("2026-11-05T14:30:00Z"))
        self.assertEqual(plan_step(definition, cursor, now=utc("2026-11-04T14:33:00Z")).status, "idle")

    def test_installed_calendar_keeps_pending_instant_after_a_short_outage(self):
        definition = GOLDEN[0]
        cursor = initialize_cursor(definition, received_at=utc("2026-11-04T14:29:00Z"))
        result = plan_step(definition, cursor, now=utc("2026-11-04T14:32:00Z"))
        self.assertEqual(result.status, "due")
        self.assertEqual(result.scheduled_for, utc("2026-11-04T14:30:00Z"))
        self.assertEqual(result.cursor.next_due_at, utc("2026-11-05T14:30:00Z"))
        self.assertEqual(cursor.next_due_at, result.scheduled_for)

    def test_misfire_boundary_is_inclusive_and_late_cursor_jumps_past_backlog(self):
        definition = GOLDEN[0]
        cursor = initialize_cursor(definition, received_at=utc("2026-11-04T14:29:00Z"))
        self.assertEqual(plan_step(definition, cursor, now=utc("2026-11-04T14:35:00Z")).status, "due")
        self.assertEqual(plan_step(definition, cursor, now=utc("2026-11-04T14:35:00.000001Z")).status, "skipped")
        result = plan_step(definition, cursor, now=utc("2026-12-05T18:00:00Z"))
        self.assertEqual(result.status, "skipped")
        self.assertEqual(result.scheduled_for, utc("2026-11-04T14:30:00Z"))
        self.assertEqual(result.cursor.next_due_at, utc("2026-12-06T14:30:00Z"))
        self.assertEqual(plan_step(definition, result.cursor, now=utc("2026-12-05T18:00:00Z")).status, "idle")

    def test_idle_polling_returns_the_same_cursor_without_renewing_its_watermark(self):
        definition = GOLDEN[0]
        received = utc("2026-11-04T13:00:00Z")
        cursor = initialize_cursor(definition, received_at=received)
        for seconds in (1, 10, 100):
            step = plan_step(definition, cursor, now=received + timedelta(seconds=seconds))
            self.assertIs(step.cursor, cursor)
            self.assertIsNone(step.execution_uuid)
            self.assertEqual(cursor.last_advanced_at, received)

    def test_new_version_starts_at_its_receipt_and_cannot_reuse_old_cursor(self):
        old = deepcopy(GOLDEN[0])
        cursor = initialize_cursor(old, received_at=utc("2026-11-04T14:29:00Z"))
        edited = deepcopy(old)
        edited["version"] += 1
        with self.assertRaises(ProtocolViolation):
            plan_step(edited, cursor, now=utc("2026-11-04T14:32:00Z"))
        fresh = initialize_cursor(edited, received_at=utc("2026-11-04T14:32:00Z"))
        self.assertEqual(fresh.next_due_at, utc("2026-11-05T14:30:00Z"))
        old["action"]["target_state"] = 0
        with self.assertRaises(ProtocolViolation):
            plan_step(old, cursor, now=utc("2026-11-04T14:32:00Z"))

    def test_iso_weekdays_and_once_lateness_are_preserved(self):
        definition = GOLDEN[2]  # Mon/Wed/Fri at09:00 UTC.
        cursor = initialize_cursor(definition, received_at=utc("2026-11-06T09:00:01Z"))
        self.assertEqual(cursor.next_due_at, utc("2026-11-09T09:00:00Z"))
        once = GOLDEN[1]
        due = utc(once["schedule"]["once_at"])
        cursor = initialize_cursor(once, received_at=due - timedelta(seconds=1))
        result = plan_step(once, cursor, now=due + timedelta(seconds=121))
        self.assertEqual(result.status, "skipped")
        self.assertIsNone(result.cursor.next_due_at)

    def test_dst_gap_and_fold_use_the_existing_deterministic_policy(self):
        definition = deepcopy(GOLDEN[0])
        definition["schedule"].update(timezone_name="America/New_York", time_of_day="02:30:00")
        gap = initialize_cursor(definition, received_at=utc("2026-03-08T06:00:00Z"))
        self.assertEqual(gap.next_due_at, utc("2026-03-08T07:00:00Z"))
        definition["schedule"]["time_of_day"] = "01:30:00"
        fold = initialize_cursor(definition, received_at=utc("2026-11-01T04:00:00Z"))
        self.assertEqual(fold.next_due_at, utc("2026-11-01T06:30:00Z"))
        wrong_fold = replace(fold, next_due_at=utc("2026-11-01T05:30:00Z"))
        with self.assertRaisesRegex(ProtocolViolation, "instant"):
            plan_step(definition, wrong_fold, now=utc("2026-11-01T05:30:00Z"))

    def test_retrograde_clock_blocks_the_affected_cursor_without_changing_it(self):
        definition = GOLDEN[0]
        cursor = initialize_cursor(definition, received_at=utc("2026-11-04T14:29:00Z"))
        step = plan_step(definition, cursor, now=utc("2026-11-04T14:30:00Z"))
        with self.assertRaises(CalendarClockUnavailable):
            plan_step(definition, step.cursor, now=utc("2026-11-04T14:29:59.999999Z"))
        self.assertEqual(step.cursor.next_due_at, utc("2026-11-05T14:30:00Z"))

    def test_equivalent_aware_times_are_utc_and_naive_clock_is_rejected(self):
        definition = GOLDEN[0]
        local = datetime(2026, 11, 4, 8, 29, tzinfo=timezone(timedelta(hours=-6)))
        cursor = initialize_cursor(definition, received_at=local)
        self.assertEqual(cursor.initialized_at, utc("2026-11-04T14:29:00Z"))
        for operation in (lambda: initialize_cursor(definition, received_at=local.replace(tzinfo=None)),
                          lambda: plan_step(definition, cursor, now=local.replace(tzinfo=None))):
            with self.assertRaises(ValueError):
                operation()

    def test_corrupt_chronology_and_exhausted_daily_cursor_are_rejected(self):
        definition = GOLDEN[0]
        cursor = initialize_cursor(definition, received_at=utc("2026-11-04T14:29:00Z"))
        for changed in (replace(cursor, next_due_at=None),
                        replace(cursor, last_advanced_at=cursor.initialized_at - timedelta(seconds=1)),
                        replace(cursor, next_due_at=utc("2026-11-04T14:30:01Z"))):
            with self.subTest(changed=changed), self.assertRaises(ProtocolViolation):
                plan_step(definition, changed, now=utc("2026-11-04T14:32:00Z"))
