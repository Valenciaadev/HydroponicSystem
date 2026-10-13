"""One SELECT consumed in bounded batches; no partial adapter success."""
import unittest
from contextlib import nullcontext
from unittest.mock import Mock, patch

from tests import test_compact_history_read as fixtures
from models import database
from models.repositories.measurement_repository import MeasurementRepository, HISTORY_FETCH_BATCH_ROWS


ROW = fixtures.RAW_ROW
PRIVATE = fixtures.PRIVATE


class HistoryStreamReadTests(unittest.TestCase):
    def setUp(self):
        self.cursor = Mock()
        self.cursor.fetchmany.side_effect = [[ROW], []]
        self.connection = Mock()
        self.connection.unread_result = False
        self.connection.cursor.return_value = self.cursor
        self.repository = MeasurementRepository(lambda: self.connection)

    def test_adapter_converts_each_batch_without_materializing_raw_period(self):
        second = (0, *ROW[1:])
        self.cursor.fetchmany.side_effect = [[ROW] * 512, [second], []]
        with patch.object(database, 'MEASUREMENT_REPOSITORY', self.repository):
            result = database.get_all_measurements(strict=True)
        self.assertEqual(len(result), 513)
        self.assertEqual(result[-1][0], 0)
        self.connection.cursor.assert_called_once_with(dictionary=False, buffered=False)
        self.cursor.fetchall.assert_not_called()
        self.assertEqual(self.cursor.fetchmany.call_count, 3)
        for call in self.cursor.fetchmany.call_args_list:
            self.assertEqual(call.args, (HISTORY_FETCH_BATCH_ROWS,))
        self.cursor.execute.assert_called_once()
        self.connection.close.assert_called_once_with()
        self.connection.commit.assert_not_called()

    def test_stream_only_fetches_when_consumer_requests_rows(self):
        with self.repository.stream_history_rows() as rows:
            self.cursor.fetchmany.assert_not_called()
            self.assertEqual(next(rows), ROW)
        self.cursor.close.assert_called_once_with()
        self.connection.close.assert_called_once_with()
        self.assertEqual(self.cursor.fetchmany.call_count, 1)
        with self.assertRaises(StopIteration):
            next(rows)

    def test_unread_connection_is_discarded_without_drain_or_cursor_reuse(self):
        self.connection.unread_result = True
        with self.repository.stream_history_rows() as rows:
            next(rows)
        self.cursor.close.assert_not_called()
        self.connection.close.assert_called_once_with()
        self.assertEqual(self.cursor.fetchmany.call_count, 1)
        self.cursor.fetchall.assert_not_called()

    def test_consumer_failure_discards_unread_connection_and_closes_iterator(self):
        self.connection.unread_result = True
        with self.assertRaisesRegex(ValueError, 'synthetic consumer'):
            with self.repository.stream_history_rows() as rows:
                next(rows)
                raise ValueError('synthetic consumer')
        self.connection.close.assert_called_once_with()
        with self.assertRaises(StopIteration):
            next(rows)

    def test_late_fetch_failure_cannot_return_partial_success_or_private_message(self):
        self.cursor.fetchmany.side_effect = [[ROW], RuntimeError(PRIVATE)]
        with patch.object(database, 'MEASUREMENT_REPOSITORY', self.repository), \
                patch.object(database, 'log_event') as log:
            with self.assertRaises(database.DesktopReadError) as caught:
                database.get_all_measurements(strict=True)
        self.assertNotIn(PRIVATE, str(caught.exception))
        self.assertNotIn(PRIVATE, str(log.call_args_list))
        self.connection.close.assert_called_once_with()

    def test_invalid_or_oversized_batch_is_not_a_successful_eof(self):
        for batch in (None, {}, [ROW] * 513):
            with self.subTest(kind=type(batch).__name__):
                self.setUp()
                self.cursor.fetchmany.side_effect = [[ROW], batch]
                with patch.object(database, 'MEASUREMENT_REPOSITORY', self.repository), self.assertRaises(database.DesktopReadError):
                    database.get_all_measurements(strict=True)
                self.connection.close.assert_called_once_with()

    def test_bad_row_conversion_drops_prefix_and_keeps_default_fallback(self):
        self.cursor.fetchmany.side_effect = [[ROW], [(1,) * 6]]
        self.connection.unread_result = True
        with patch.object(database, 'MEASUREMENT_REPOSITORY', self.repository):
            self.assertEqual(database.get_all_measurements(), [])
        self.connection.close.assert_called_once_with()
        self.cursor.close.assert_not_called()

    def test_complete_compatibility_getter_keeps_raw_utc_list_contract(self):
        self.assertEqual(self.repository.get_history_rows(), [ROW])
        self.cursor.fetchall.assert_not_called()
        self.cursor.close.assert_called_once_with()
        self.connection.close.assert_called_once_with()

    def test_close_error_still_discards_connection_and_prevents_adapter_success(self):
        self.cursor.close.side_effect = RuntimeError(PRIVATE)
        with patch.object(database, 'MEASUREMENT_REPOSITORY', self.repository), self.assertRaises(database.DesktopReadError):
            database.get_all_measurements(strict=True)
        self.connection.close.assert_called_once_with()

    def test_empty_eof_and_five_adapters_keep_public_contract(self):
        for reader in (database.get_all_measurements, database.get_measurements_by_month,
                       database.get_measurements_by_quarter, database.get_measurements_by_semester,
                       database.get_measurements_by_year):
            with self.subTest(reader=reader.__name__):
                repository = Mock()
                repository.stream_history_rows.return_value = nullcontext(iter(()))
                with patch.object(database, 'MEASUREMENT_REPOSITORY', repository):
                    self.assertEqual(reader(strict=True), [])
