import unittest
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, call, patch

from models import database


class TelemetryDatabaseAdapterTests(unittest.TestCase):
    def test_weekly_averages_use_utc_boundaries_and_legacy_empty_zero(self):
        local_timezone = timezone(timedelta(hours=-6))
        periods = [
            (
                datetime(2026, 8, 21, 12, 0, tzinfo=local_timezone),
                datetime(2026, 8, 28, 12, 0, tzinfo=local_timezone),
            ),
            (
                datetime(2026, 8, 28, 12, 0, tzinfo=local_timezone),
                datetime(2026, 9, 4, 12, 0, tzinfo=local_timezone),
            ),
        ]
        repository = Mock()
        repository.get_averages.side_effect = [
            None,
            {
                "ph": 0,
                "orp": 100,
                "water_temperature": 20,
                "water_level": 30,
                "air_temperature": 22,
                "air_humidity": 50,
            },
        ]

        with (
            patch.object(database, "MEASUREMENT_REPOSITORY", repository),
            patch.object(database, "recent_week_periods", return_value=periods),
        ):
            result = database.get_weekly_averages(weeks=2)

        self.assertEqual(
            repository.get_averages.call_args_list,
            [
                call(
                    start_at=datetime(2026, 8, 21, 18, 0),
                    end_at=datetime(2026, 8, 28, 18, 0),
                ),
                call(
                    start_at=datetime(2026, 8, 28, 18, 0),
                    end_at=datetime(2026, 9, 4, 18, 0),
                ),
            ],
        )
        self.assertEqual(result[0], (0, 0, 0, 0, 0, 0))
        self.assertEqual(result[1], (0, 100, 20, 30, 22, 50))

    def test_history_filter_passes_local_midnight_boundary(self):
        boundary = datetime(2026, 8, 4, 6, 0)
        repository = Mock()
        repository.stream_history_rows.return_value = nullcontext([])

        with (
            patch.object(database, "MEASUREMENT_REPOSITORY", repository),
            patch.object(
                database,
                "_local_period_start_utc",
                return_value=boundary,
            ) as period_start,
        ):
            self.assertEqual(database.get_measurements_by_month(), [])

        period_start.assert_called_once_with(1)
        repository.stream_history_rows.assert_called_once_with(start_at=boundary)

    def test_date_range_contract_delegates_to_shared_period_logic(self):
        with patch.object(
            database,
            "date_range_labels",
            return_value=["oldest", "newest"],
        ) as labels:
            result = database.get_date_ranges(months=2)

        self.assertEqual(result, ["oldest", "newest"])
        labels.assert_called_once_with(weeks=False, months=2)


if __name__ == "__main__":
    unittest.main()
