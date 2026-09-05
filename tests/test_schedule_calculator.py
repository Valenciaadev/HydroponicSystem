import unittest
from datetime import datetime, timedelta

from services.schedule_calculator import ScheduleCalculator


class ScheduleCalculatorTests(unittest.TestCase):
    def setUp(self):
        self.calculator = ScheduleCalculator()

    def test_daily_utc_is_strictly_after_cursor(self):
        occurrence = self.calculator.next_occurrence(
            schedule_type="daily",
            after_utc=datetime(2026, 9, 4, 8, 30),
            time_of_day="08:30:00",
            timezone_name="UTC",
        )
        self.assertEqual(occurrence, datetime(2026, 9, 5, 8, 30))

    def test_weekdays_selects_next_iso_day(self):
        occurrence = self.calculator.next_occurrence(
            schedule_type="weekdays",
            after_utc=datetime(2026, 9, 4, 10, 0),
            time_of_day="09:00",
            timezone_name="UTC",
            weekdays=[1, 3],
        )
        self.assertEqual(occurrence, datetime(2026, 9, 7, 9, 0))

    def test_nonexistent_dst_time_advances_to_first_valid_minute(self):
        occurrence = self.calculator.next_occurrence(
            schedule_type="daily",
            after_utc=datetime(2026, 3, 8, 6, 0),
            time_of_day="02:30:00",
            timezone_name="America/New_York",
        )
        self.assertEqual(occurrence, datetime(2026, 3, 8, 7, 0))

    def test_ambiguous_dst_time_selects_standard_occurrence(self):
        occurrence = self.calculator.next_occurrence(
            schedule_type="daily",
            after_utc=datetime(2026, 11, 1, 4, 0),
            time_of_day="01:30:00",
            timezone_name="America/New_York",
        )
        self.assertEqual(occurrence, datetime(2026, 11, 1, 6, 30))

    def test_once_returns_none_after_the_occurrence(self):
        self.assertIsNone(
            self.calculator.next_occurrence(
                schedule_type="once",
                after_utc=datetime(2026, 9, 5, 12, 0),
                once_at_utc=datetime(2026, 9, 5, 12, 0),
            )
        )

    def test_mariadb_time_timedelta_is_supported(self):
        occurrence = self.calculator.next_occurrence(
            schedule_type="daily",
            after_utc=datetime(2026, 9, 4, 7, 0),
            time_of_day=timedelta(hours=8, minutes=30),
            timezone_name="UTC",
        )
        self.assertEqual(occurrence, datetime(2026, 9, 4, 8, 30))


if __name__ == "__main__":
    unittest.main()
