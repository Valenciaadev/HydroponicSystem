"""TZ-01: explicit civil-time expectations, independent of host timezone."""
import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytz

from models.telemetry_compatibility import (
    local_period_start_utc, recent_month_periods, recent_week_periods,
    snapshot_to_legacy_tuple, to_utc_naive,
)
from services.schedule_calculator import ScheduleCalculator
from views.presentation_text import local_time


ROOT = Path(__file__).resolve().parents[1]
MEXICO = "America/Mexico_City"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class TimezoneDataTests(unittest.TestCase):
    def test_runtime_uses_the_common_pinned_data_release(self):
        requirements = (ROOT / "requirements/base.txt").read_text(encoding="utf-8")
        self.assertIn(f"pytz=={pytz.__version__}", requirements.splitlines())
        self.assertEqual(pytz.OLSON_VERSION, "2026e")

    def test_all_profiles_include_common_pin_without_obsolete_override(self):
        for profile in ("desktop", "linux-package", "jetson"):
            with self.subTest(profile=profile):
                lines = (ROOT / f"requirements/{profile}.txt").read_text(
                    encoding="utf-8"
                ).splitlines()
                self.assertIn("-r base.txt", lines)
                self.assertFalse(any(line.startswith("pytz") for line in lines))

    def test_mexico_central_summer_and_winter_2026_have_no_dst(self):
        for month in (1, 7, 10, 12):
            with self.subTest(month=month):
                utc_value = datetime(2026, month, 12, 12, tzinfo=timezone.utc)
                local_value = utc_value.astimezone(pytz.timezone(MEXICO))
                self.assertEqual(local_value.hour, 6)
                self.assertEqual(local_value.utcoffset(), timedelta(hours=-6))
                self.assertEqual(local_value.dst(), timedelta(0))

    def test_formatter_corrects_october_2026_without_changing_input(self):
        value = datetime(2026, 10, 12, 12, tzinfo=timezone.utc)
        self.assertEqual(local_time(value, MEXICO), "12/10/2026 06:00")
        self.assertEqual(value, datetime(2026, 10, 12, 12, tzinfo=timezone.utc))

    def test_core_naive_utc_formatter_keeps_utc_contract(self):
        self.assertEqual(local_time(datetime(2026, 10, 12, 12), MEXICO),
                         "12/10/2026 06:00")
        self.assertEqual(local_time(None, MEXICO), "—")

    def test_historical_mexico_summer_dst_is_preserved(self):
        value = datetime(2021, 7, 12, 12, tzinfo=timezone.utc)
        self.assertEqual(local_time(value, MEXICO), "12/07/2021 07:00")
        self.assertEqual(value.astimezone(pytz.timezone(MEXICO)).dst(),
                         timedelta(hours=1))

    def test_border_tijuana_keeps_its_own_summer_and_winter_rules(self):
        for month, hour, offset in ((7, 5, -7), (12, 4, -8)):
            with self.subTest(month=month):
                value = datetime(2026, month, 12, 12, tzinfo=timezone.utc)
                actual = value.astimezone(pytz.timezone("America/Tijuana"))
                self.assertEqual(actual.hour, hour)
                self.assertEqual(actual.utcoffset(), timedelta(hours=offset))

    def test_calendar_daily_is_strictly_after_mexico_cursor(self):
        result = ScheduleCalculator().next_occurrence(
            schedule_type="daily", after_utc=datetime(2026, 10, 12, 12),
            time_of_day="06:00", timezone_name=MEXICO,
        )
        self.assertEqual(result, datetime(2026, 10, 13, 12))
        self.assertIsNone(result.tzinfo)

    def test_calendar_weekdays_uses_local_day_at_utc_midnight_boundary(self):
        result = ScheduleCalculator().next_occurrence(
            schedule_type="weekdays", after_utc=datetime(2026, 10, 13, 4),
            time_of_day="23:00", timezone_name=MEXICO, weekdays=[1],
        )
        self.assertEqual(result, datetime(2026, 10, 13, 5))

    def test_mexico_2026_has_no_old_spring_gap(self):
        result = ScheduleCalculator().next_occurrence(
            schedule_type="daily", after_utc=datetime(2026, 4, 5, 6),
            time_of_day="02:30", timezone_name=MEXICO,
        )
        self.assertEqual(result, datetime(2026, 4, 5, 8, 30))

    def test_mexico_2026_has_no_old_autumn_fold(self):
        tz = pytz.timezone(MEXICO)
        self.assertEqual(tz.localize(datetime(2026, 10, 25, 1, 30), is_dst=None)
                         .astimezone(timezone.utc),
                         datetime(2026, 10, 25, 7, 30, tzinfo=timezone.utc))

    def test_existing_new_york_gap_policy_is_preserved(self):
        self.assertEqual(ScheduleCalculator().next_occurrence(
            schedule_type="daily", after_utc=datetime(2026, 3, 8, 6),
            time_of_day="02:30", timezone_name="America/New_York",
        ), datetime(2026, 3, 8, 7))

    def test_existing_new_york_fold_policy_is_preserved(self):
        self.assertEqual(ScheduleCalculator().next_occurrence(
            schedule_type="daily", after_utc=datetime(2026, 11, 1, 4),
            time_of_day="01:30", timezone_name="America/New_York",
        ), datetime(2026, 11, 1, 6, 30))

    def test_once_aware_utc_normalization_does_not_reinterpret_stored_instant(self):
        once = datetime(2026, 10, 12, 6, tzinfo=timezone(timedelta(hours=-6)))
        self.assertEqual(ScheduleCalculator().next_occurrence(
            schedule_type="once", after_utc=datetime(2026, 10, 12, 11),
            once_at_utc=once,
        ), datetime(2026, 10, 12, 12))
        self.assertIsNone(ScheduleCalculator().next_occurrence(
            schedule_type="once", after_utc=datetime(2026, 10, 12, 12),
            once_at_utc=once,
        ))

    def test_unknown_zone_still_fails_closed(self):
        with self.assertRaises(ValueError):
            ScheduleCalculator.timezone("Not/AZone")

    def test_mexico_2026_rolling_month_starts_at_six_utc(self):
        now = pytz.timezone(MEXICO).localize(datetime(2026, 10, 12, 15, 30))
        self.assertEqual(local_period_start_utc(1, now=now),
                         datetime(2026, 9, 12, 6))

    def test_mexico_2026_rolling_periods_keep_order_and_utc_boundaries(self):
        now = pytz.timezone(MEXICO).localize(datetime(2026, 10, 12, 12))
        weeks = recent_week_periods(4, now=now)
        months = recent_month_periods(3, now=now)
        self.assertEqual(to_utc_naive(weeks[0][0]), datetime(2026, 9, 14, 18))
        self.assertEqual(to_utc_naive(months[0][0]), datetime(2026, 7, 12, 18))
        for periods in (weeks, months):
            self.assertEqual(periods[-1][1], now)
            for left, right in zip(periods, periods[1:]):
                self.assertEqual(left[1], right[0])

    def test_telemetry_display_preserves_values_and_utc_source(self):
        row = dict(ph=0, orp=100, water_temperature=20, water_level=30,
                   air_temperature=22, air_humidity=50,
                   captured_at=datetime(2026, 10, 12, 12))
        result = snapshot_to_legacy_tuple(row, pytz.timezone(MEXICO))
        self.assertEqual(result, (0, 100, 20, 30, 22, 50,
                                  datetime(2026, 10, 12, 6)))
        self.assertEqual(row["captured_at"], datetime(2026, 10, 12, 12))


class TimezoneEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from unittest.mock import patch
        from views import automation_view
        self.timezone_patch = patch.object(automation_view, "DEFAULT_TIMEZONE", MEXICO)
        self.timezone_patch.start()
        self.addCleanup(self.timezone_patch.stop)
        self.dialog = automation_view.AutomationDialog(
            None, [{"name": "Ventilador", "actuator_key": "fan",
                    "actuator_type": "fan"}], [],
        )
        self.addCleanup(self.dialog.deleteLater)
        self.addCleanup(self.dialog.close)

    def test_once_editor_converts_mexico_wall_time_to_utc(self):
        from PyQt5.QtCore import QDateTime
        self.dialog.once_at.setDateTime(QDateTime(datetime(2026, 10, 12, 6)))
        self.assertEqual(self.dialog._once_at_utc(), datetime(2026, 10, 12, 12))

    def test_editing_existing_once_keeps_the_same_persisted_instant(self):
        rule = dict(name="Calendario", action_key="set_state", actuator_key="fan",
                    target_state=1, schedule_type="once", weekdays=[],
                    once_at_utc=datetime(2026, 10, 12, 12))
        self.dialog._load(rule)
        self.assertEqual(self.dialog.once_at.dateTime().toPyDateTime(),
                         datetime(2026, 10, 12, 6))
        self.assertEqual(self.dialog._once_at_utc(), rule["once_at_utc"])

    def test_once_editor_preserves_gap_rejection_and_standard_fold_policy(self):
        from PyQt5.QtCore import QDateTime
        self.dialog._timezone_name = "America/New_York"
        self.dialog.once_at.setDateTime(QDateTime(datetime(2026, 3, 8, 2, 30)))
        with self.assertRaises(ValueError):
            self.dialog._once_at_utc()
        self.dialog.once_at.setDateTime(QDateTime(datetime(2026, 11, 1, 1, 30)))
        self.assertEqual(self.dialog._once_at_utc(), datetime(2026, 11, 1, 6, 30))
