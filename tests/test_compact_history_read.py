"""Read-only projection preserves History rows, bounds and full snapshot API."""
import unittest
from contextlib import nullcontext
from datetime import datetime
from decimal import Decimal
from unittest.mock import Mock, patch

from models import database
from models.repositories.measurement_repository import MeasurementRepository
from models.repositories.base import RepositoryConnectionError
from models.telemetry_compatibility import (
    MEASUREMENT_KEYS, history_row_to_legacy_tuple, snapshot_to_legacy_tuple,
)


RAW_ROW = (Decimal('6.200'), None, Decimal('20.0'), 0, 22, 65, datetime(2026, 10, 12, 12, 0, 0, 123456))
PRIVATE = 'SQL private@example.invalid password=synthetic-private'


class CompactHistoryRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.cursor = Mock()
        self.cursor.fetchall.return_value = [RAW_ROW]
        self.cursor.fetchmany.side_effect = [[RAW_ROW], []]
        self.connection = Mock()
        self.connection.cursor.return_value = self.cursor
        self.repository = MeasurementRepository(lambda: self.connection)

    def test_projection_has_only_seven_columns_same_order_no_limit_or_metadata(self):
        self.assertEqual(self.repository.get_history_rows(), [RAW_ROW])
        self.connection.cursor.assert_called_once_with(dictionary=False, buffered=False)
        query, params = self.cursor.execute.call_args.args
        projection = query.split('SELECT')[1].split('FROM')[0]
        self.assertEqual([column.strip() for column in projection.split(',')], [*MEASUREMENT_KEYS, 'captured_at'])
        self.assertIn('ORDER BY captured_at DESC, measurement_batch_id DESC', query)
        self.assertNotIn('LIMIT', query)
        self.assertNotIn('WHERE', query)
        self.assertEqual(params, ())
        self.cursor.close.assert_called_once_with()
        self.connection.close.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_bounds_keep_inclusive_start_exclusive_end_and_parameter_order(self):
        start, end = datetime(2026, 1, 1), datetime(2026, 2, 1)
        for lower, upper in ((start, None), (None, end), (start, end)):
            with self.subTest(bounds=(lower, upper)):
                self.cursor.fetchmany.side_effect = [[RAW_ROW], []]
                self.repository.get_history_rows(start_at=lower, end_at=upper)
                query, params = self.cursor.execute.call_args.args
                self.assertEqual('captured_at >= %s' in query, lower is not None)
                self.assertEqual('captured_at < %s' in query, upper is not None)
                self.assertEqual(params, tuple(value for value in (lower, upper) if value is not None))

    def test_execute_and_fetch_failures_always_close_both_resources(self):
        for method in ('execute', 'fetchmany'):
            with self.subTest(method=method):
                self.setUp()
                getattr(self.cursor, method).side_effect = RuntimeError(PRIVATE)
                with self.assertRaises(RuntimeError):
                    self.repository.get_history_rows()
                self.cursor.close.assert_called_once_with()
                self.connection.close.assert_called_once_with()

    def test_cursor_creation_failure_still_closes_connection(self):
        self.connection.cursor.side_effect = RuntimeError(PRIVATE)
        with self.assertRaises(RuntimeError):
            self.repository.get_history_rows()
        self.connection.close.assert_called_once_with()

    def test_cursor_close_failure_still_closes_connection(self):
        self.cursor.close.side_effect = RuntimeError(PRIVATE)
        with self.assertRaises(RuntimeError):
            self.repository.get_history_rows()
        self.connection.close.assert_called_once_with()

    def test_unavailable_connection_uses_existing_repository_boundary(self):
        with self.assertRaises(RepositoryConnectionError):
            MeasurementRepository(lambda: None).get_history_rows()

    def test_full_snapshot_api_keeps_dictionary_and_metadata(self):
        row = {**dict(zip(MEASUREMENT_KEYS, RAW_ROW)), 'captured_at': RAW_ROW[-1],
               'event_uuid': 'synthetic', 'crop_key': 'lettuce', 'source_key': 'edge'}
        self.cursor.fetchall.return_value = [row]
        self.assertEqual(self.repository.get_snapshots(), [row])
        self.connection.cursor.assert_called_once_with(dictionary=True)
        query, _ = self.cursor.execute.call_args.args
        self.assertIn('event_uuid', query)
        self.assertIn('source_key', query)
        self.assertIn('crop_key', query)


class CompactHistoryAdapterTests(unittest.TestCase):
    def test_all_five_filters_keep_arguments_and_public_list_of_seven_tuples(self):
        boundary = datetime(2026, 9, 12, 6)
        for reader, months in ((database.get_all_measurements, None),
                (database.get_measurements_by_month, 1), (database.get_measurements_by_quarter, 3),
                (database.get_measurements_by_semester, 6), (database.get_measurements_by_year, 12)):
            with self.subTest(reader=reader.__name__):
                repository = Mock()
                repository.stream_history_rows.return_value = nullcontext([RAW_ROW])
                with patch.object(database, 'MEASUREMENT_REPOSITORY', repository), \
                        patch.object(database, '_local_period_start_utc', return_value=boundary) as period:
                    result = reader(strict=True)
                self.assertIsInstance(result, list)
                self.assertEqual(result, [history_row_to_legacy_tuple(RAW_ROW)])
                repository.stream_history_rows.assert_called_once_with(start_at=boundary if months else None)
                repository.get_snapshots.assert_not_called()
                if months:
                    period.assert_called_once_with(months)
                else:
                    period.assert_not_called()

    def test_projection_conversion_equals_existing_snapshot_formatter(self):
        for row in (RAW_ROW, (None,) * 7):
            with self.subTest(row=row):
                full = dict(zip(MEASUREMENT_KEYS, row[:6]))
                full['captured_at'] = row[-1]
                self.assertEqual(history_row_to_legacy_tuple(row), snapshot_to_legacy_tuple(full))

    def test_timestamp_conversion_reuses_shared_policy_without_precision_loss(self):
        display = datetime(2026, 10, 12, 6, 0, 0, 123456)
        zone = object()
        with patch('models.telemetry_compatibility.utc_naive_to_local', return_value=display) as convert:
            result = history_row_to_legacy_tuple(RAW_ROW, zone)
        convert.assert_called_once_with(RAW_ROW[-1], zone)
        self.assertEqual(result[:6], RAW_ROW[:6])
        self.assertEqual(result[-1], display)

    def test_query_failure_is_safe_strict_error_and_default_empty_fallback(self):
        repository = Mock()
        repository.stream_history_rows.side_effect = RuntimeError(PRIVATE)
        with patch.object(database, 'MEASUREMENT_REPOSITORY', repository), \
                patch.object(database, 'log_event') as log:
            self.assertEqual(database.get_all_measurements(), [])
            with self.assertRaises(database.DesktopReadError) as caught:
                database.get_all_measurements(strict=True)
        self.assertNotIn(PRIVATE, str(caught.exception))
        self.assertNotIn(PRIVATE, str(log.call_args_list))
        self.assertTrue(caught.exception.__suppress_context__)

    def test_invalid_projection_rows_cannot_be_partial_success(self):
        for rows in (None, [(1,) * 6], [(1,) * 8], [{'ph': 6} ]):
            with self.subTest(rows=rows):
                repository = Mock()
                repository.stream_history_rows.return_value = nullcontext(rows)
                with patch.object(database, 'MEASUREMENT_REPOSITORY', repository):
                    with self.assertRaises(database.DesktopReadError):
                        database.get_all_measurements(strict=True)

    def test_successful_empty_projection_is_not_read_failure(self):
        repository = Mock()
        repository.stream_history_rows.return_value = nullcontext([])
        with patch.object(database, 'MEASUREMENT_REPOSITORY', repository), patch.object(database, 'log_event') as log:
            self.assertEqual(database.get_all_measurements(strict=True), [])
        log.assert_not_called()
