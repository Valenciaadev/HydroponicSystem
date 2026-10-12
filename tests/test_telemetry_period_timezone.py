"""Read-only period boundaries: OS source retained, civil offsets not frozen."""
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, call, patch
from types import SimpleNamespace

import pytz
from dateutil import tz

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models import database
from models import telemetry_compatibility as periods


class TelemetryPeriodTimezoneTests(unittest.TestCase):
    def test_month_filter_relocalizes_pytz_boundary_across_autumn_dst(self):
        now = pytz.timezone("America/New_York").localize(datetime(2026, 11, 12, 12))
        self.assertEqual(periods.local_period_start_utc(1, now), datetime(2026, 10, 12, 4))

    def test_month_filter_relocalizes_pytz_boundary_across_spring_dst(self):
        now = pytz.timezone("America/New_York").localize(datetime(2026, 4, 12, 12))
        self.assertEqual(periods.local_period_start_utc(1, now), datetime(2026, 3, 12, 4))
        self.assertEqual(periods.local_period_start_utc(2, now), datetime(2026, 2, 12, 5))

    def test_historical_mexico_dst_boundary_uses_historical_offset(self):
        now = pytz.timezone("America/Mexico_City").localize(datetime(2021, 11, 12, 12))
        self.assertEqual(periods.local_period_start_utc(1, now), datetime(2021, 10, 12, 5))

    def test_tijuana_week_crosses_dst_without_changing_wall_clock(self):
        now = pytz.timezone("America/Tijuana").localize(datetime(2026, 11, 5, 12))
        result = periods.recent_week_periods(1, now)
        self.assertEqual(periods.to_utc_naive(result[0][0]), datetime(2026, 10, 29, 19))
        self.assertEqual(periods.to_utc_naive(result[0][1]), datetime(2026, 11, 5, 20))
        self.assertEqual(result[0][0].hour, 12)

    def test_month_periods_relocalize_each_boundary(self):
        now = pytz.timezone("America/New_York").localize(datetime(2026, 11, 12, 12))
        result = periods.recent_month_periods(2, now)
        self.assertEqual([periods.to_utc_naive(start) for start, _ in result],
                         [datetime(2026, 9, 12, 16), datetime(2026, 10, 12, 16)])
        self.assertEqual(periods.to_utc_naive(result[-1][1]), datetime(2026, 11, 12, 17))

    def test_month_end_clipping_does_not_drop_final_days(self):
        now = datetime(2026, 5, 31, 12, tzinfo=timezone.utc)
        result = periods.recent_month_periods(3, now)
        boundaries = [start for start, _ in result] + [result[-1][1]]
        self.assertEqual(boundaries, [datetime(2026, month, day, 12, tzinfo=timezone.utc)
                                     for month, day in ((2, 28), (3, 31), (4, 30), (5, 31))])

    def test_leap_month_clipping_is_anchored_to_requested_end(self):
        now = datetime(2024, 5, 31, 12, tzinfo=timezone.utc)
        result = periods.recent_month_periods(3, now)
        self.assertEqual(result[0][0].day, 29)
        self.assertEqual(result[-1][1], now)

    def test_labels_follow_same_clipped_month_partition(self):
        now = datetime(2026, 5, 31, 12, tzinfo=timezone.utc)
        self.assertEqual(periods.date_range_labels(months=3, now=now),
                         ["Feb - Mar", "Mar - Apr", "Apr - May"])

    def test_periods_are_contiguous_and_nonoverlapping_in_utc(self):
        now = pytz.timezone("America/New_York").localize(datetime(2026, 11, 12, 12))
        for result in (periods.recent_week_periods(4, now), periods.recent_month_periods(3, now)):
            with self.subTest(periods=len(result)):
                self.assertIs(result[-1][1], now)
                for start, end in result:
                    self.assertLess(periods.to_utc_naive(start), periods.to_utc_naive(end))
                for left, right in zip(result, result[1:]):
                    self.assertIs(left[1], right[0])

    def test_explicit_now_does_not_read_os_or_application_timezone(self):
        now = datetime(2026, 10, 12, 12, tzinfo=timezone(timedelta(hours=-6)))
        with patch.object(periods, "_system_timezone", side_effect=AssertionError("OS read")):
            self.assertEqual(periods.local_period_start_utc(1, now), datetime(2026, 9, 12, 6))
            self.assertEqual(periods.recent_week_periods(1, now)[-1][1], now)

    def test_default_clock_reads_rule_bearing_os_zone_not_fixed_current_offset(self):
        zone = pytz.timezone("America/New_York")
        class Clock(datetime):
            pass
        clock = Clock
        clock.now = Mock()
        clock.now.side_effect = lambda supplied_zone=None: (
            zone.localize(Clock(2026, 11, 12, 12)) if supplied_zone is zone
            else Clock(2026, 11, 12, 12, tzinfo=timezone(timedelta(hours=-5)))
        )
        with patch.object(periods, "_system_timezone", return_value=zone) as source, \
                patch.object(periods, "datetime", clock):
            self.assertEqual(periods.local_period_start_utc(1), datetime(2026, 10, 12, 4))
            source.assert_called_once_with()
            clock.now.assert_called_once_with(zone)

    def test_windows_source_uses_registry_zone_not_iana_default(self):
        zone = Mock()
        with patch.object(periods, "os", SimpleNamespace(name="nt")), \
                patch.object(periods.tz, "tzwinlocal", return_value=zone) as source:
            self.assertIs(periods._system_timezone(), zone)
            source.assert_called_once_with()

    def test_posix_source_uses_local_os_zone(self):
        zone = tz.tzoffset("fixture", -6 * 3600)
        with patch.object(periods, "os", SimpleNamespace(name="posix")), \
                patch.object(periods.tz, "gettz", return_value=zone) as source:
            self.assertIs(periods._system_timezone(), zone)
            source.assert_called_once_with()

    def test_unavailable_os_zone_has_no_silent_utc_fallback(self):
        with patch.object(periods, "os", SimpleNamespace(name="posix")), \
                patch.object(periods.tz, "gettz", return_value=None):
            with self.assertRaises(ValueError):
                periods.recent_week_periods(1)

    def test_naive_now_is_rejected_for_all_period_builders(self):
        for builder in (periods.local_period_start_utc, periods.recent_week_periods,
                        periods.recent_month_periods):
            with self.subTest(builder=builder.__name__), self.assertRaises(ValueError):
                builder(1, datetime(2026, 11, 12, 12))

    def test_zero_and_negative_aggregate_counts_still_return_empty(self):
        for count in (0, -1):
            self.assertEqual(periods.recent_week_periods(count), [])
            self.assertEqual(periods.recent_month_periods(count), [])

    def test_pytz_gap_endpoint_is_rejected_instead_of_guessing(self):
        now = pytz.timezone("America/New_York").localize(datetime(2026, 3, 15, 2, 30))
        with self.assertRaises(ValueError):
            periods.recent_week_periods(1, now)

    def test_pytz_fold_endpoint_is_rejected_instead_of_guessing(self):
        now = pytz.timezone("America/New_York").localize(datetime(2026, 11, 8, 1, 30))
        with self.assertRaises(ValueError):
            periods.recent_week_periods(1, now)

    def test_dateutil_rule_zone_resolves_offsets_for_normal_endpoints(self):
        zone = tz.tzstr("EST5EDT,M3.2.0/2,M11.1.0/2")
        now = datetime(2026, 11, 12, 12, tzinfo=zone)
        self.assertEqual(periods.local_period_start_utc(1, now), datetime(2026, 10, 12, 4))

    def test_dateutil_gap_and_fold_endpoints_are_rejected(self):
        zone = tz.tzstr("EST5EDT,M3.2.0/2,M11.1.0/2")
        for now in (datetime(2026, 3, 15, 2, 30, tzinfo=zone),
                    datetime(2026, 11, 8, 1, 30, tzinfo=zone)):
            with self.subTest(now=now), self.assertRaises(ValueError):
                periods.recent_week_periods(1, now)

    def test_existing_aware_fold_at_exact_end_is_preserved(self):
        zone = pytz.timezone("America/New_York")
        now = zone.localize(datetime(2026, 11, 1, 1, 30), is_dst=False)
        self.assertIs(periods.recent_week_periods(1, now)[-1][1], now)

    def test_core_utc_snapshot_display_keeps_existing_os_conversion(self):
        source = datetime(2026, 11, 12, 17)
        expected = source.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
        with patch.object(periods, "_system_timezone", side_effect=AssertionError("new display policy")):
            self.assertEqual(periods.utc_naive_to_local(source), expected)
        self.assertEqual(source, datetime(2026, 11, 12, 17))

    def test_missing_historical_midnight_is_not_silently_shifted(self):
        # Sao Paulo skipped midnight at the start of DST on 2018-11-04.
        now = pytz.timezone("America/Sao_Paulo").localize(datetime(2018, 12, 4, 12))
        with self.assertRaises(ValueError):
            periods.local_period_start_utc(1, now)

    def test_midnight_offset_differs_from_later_same_day_after_dst_transition(self):
        now = pytz.timezone("America/New_York").localize(datetime(2026, 4, 8, 12))
        self.assertEqual(periods.local_period_start_utc(1, now), datetime(2026, 3, 8, 5))


class TelemetryPeriodAdapterTests(unittest.TestCase):
    def test_monthly_adapter_preserves_full_clipped_window_and_zero_contract(self):
        now = datetime(2026, 5, 31, 12, tzinfo=timezone.utc)
        repository = Mock()
        repository.get_averages.return_value = None
        with patch.object(database, "MEASUREMENT_REPOSITORY", repository), \
                patch.object(database, "recent_month_periods", side_effect=lambda count: periods.recent_month_periods(count, now)):
            self.assertEqual(database.get_monthly_averages(3, strict=True), [(0,) * 6] * 3)
        self.assertEqual(repository.mock_calls, [call.get_averages(
            start_at=datetime(2026, start_month, start_day, 12),
            end_at=datetime(2026, end_month, end_day, 12),
        ) for start_month, start_day, end_month, end_day in (
            (2, 28, 3, 31), (3, 31, 4, 30), (4, 30, 5, 31))])

    def test_weekly_adapter_passes_correct_half_open_utc_bounds_without_writes(self):
        zone = pytz.timezone("America/Tijuana")
        now = zone.localize(datetime(2026, 11, 5, 12))
        repository = Mock()
        repository.get_averages.return_value = None
        with patch.object(database, "MEASUREMENT_REPOSITORY", repository), \
                patch.object(database, "recent_week_periods", side_effect=lambda count: periods.recent_week_periods(count, now)):
            self.assertEqual(database.get_weekly_averages(1, strict=True), [(0,) * 6])
        self.assertEqual(repository.mock_calls, [call.get_averages(
            start_at=datetime(2026, 10, 29, 19), end_at=datetime(2026, 11, 5, 20))])

    def test_invalid_period_is_unknown_read_not_empty_success_in_strict_adapter(self):
        zone = pytz.timezone("America/New_York")
        now = zone.localize(datetime(2026, 3, 15, 2, 30))
        repository = Mock()
        with patch.object(database, "MEASUREMENT_REPOSITORY", repository), \
                patch.object(database, "recent_week_periods", side_effect=lambda count: periods.recent_week_periods(count, now)), \
                patch.object(database, "LOGGER"):
            with self.assertRaises(database.DesktopReadError):
                database.get_weekly_averages(1, strict=True)
        self.assertEqual(repository.mock_calls, [])
