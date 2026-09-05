import unittest
from datetime import datetime, timedelta, timezone

from models.telemetry_compatibility import (
    averages_to_legacy_tuple,
    date_range_labels,
    local_period_start_utc,
    recent_month_periods,
    recent_week_periods,
    snapshot_to_legacy_tuple,
    to_utc_naive,
)


class TelemetryCompatibilityTests(unittest.TestCase):
    def test_missing_and_zero_remain_distinct(self):
        row = {
            "ph": 0,
            "orp": None,
            "water_temperature": 0.0,
            "water_level": None,
            "air_temperature": 21,
            "air_humidity": 0,
        }

        self.assertEqual(
            averages_to_legacy_tuple(row),
            (0, None, 0.0, None, 21, 0),
        )
        self.assertEqual(
            averages_to_legacy_tuple(row, empty_value=0),
            (0, 0, 0.0, 0, 21, 0),
        )

    def test_snapshot_converts_core_utc_to_requested_local_time(self):
        row = {
            "ph": 0,
            "orp": 100,
            "water_temperature": 20,
            "water_level": 30,
            "air_temperature": 22,
            "air_humidity": 50,
            "captured_at": datetime(2026, 9, 4, 3, 15),
        }

        result = snapshot_to_legacy_tuple(
            row,
            timezone(timedelta(hours=-6)),
        )

        self.assertEqual(result[:6], (0, 100, 20, 30, 22, 50))
        self.assertEqual(result[6], datetime(2026, 9, 3, 21, 15))

    def test_local_month_filter_starts_at_local_midnight_in_utc(self):
        local_now = datetime(
            2026,
            9,
            4,
            15,
            30,
            tzinfo=timezone(timedelta(hours=-6)),
        )

        self.assertEqual(
            local_period_start_utc(1, now=local_now),
            datetime(2026, 8, 4, 6, 0),
        )

    def test_utc_conversion_rejects_ambiguous_naive_input(self):
        with self.assertRaises(ValueError):
            to_utc_naive(datetime(2026, 9, 4, 12, 0))

    def test_periods_and_labels_share_oldest_to_newest_order(self):
        now = datetime(2026, 9, 4, 12, 0, tzinfo=timezone.utc)

        weeks = recent_week_periods(4, now=now)
        months = recent_month_periods(3, now=now)

        self.assertEqual(
            weeks[0][0],
            datetime(2026, 8, 7, 12, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(weeks[-1][1], now)
        self.assertEqual(
            months[0][0],
            datetime(2026, 6, 4, 12, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(months[-1][1], now)
        self.assertEqual(
            date_range_labels(weeks=True, now=now),
            [
                f"{start:%b %d} - {end:%b %d}"
                for start, end in weeks
            ],
        )
        self.assertEqual(
            date_range_labels(months=3, now=now),
            [f"{start:%b} - {end:%b}" for start, end in months],
        )


if __name__ == "__main__":
    unittest.main()
