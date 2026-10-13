"""Run ONLY via the isolated MariaDB verifier; tests real unread-result exits."""
import unittest
from unittest.mock import patch
from uuid import uuid4
from datetime import datetime

from tests import test_compact_history_integration as fixtures
from models import database
from models.db_connection import connect_v2_db
from models.repositories.measurement_repository import MeasurementRepository


class HistoryStreamIntegrationTests(unittest.TestCase):
    setUp = fixtures.CompactHistoryIntegrationTests.setUp
    tearDown = fixtures.CompactHistoryIntegrationTests.tearDown

    def seed_multiple_batches(self):
        ids = [str(uuid4()) for _ in range(515)]
        self.uuids.extend(ids)
        connection = connect_v2_db()
        cursor = connection.cursor()
        try:
            cursor.executemany('''INSERT INTO measurement_batches
                (event_uuid, source_key, source_record_key, captured_at)
                VALUES (%s, %s, %s, %s)''',
                [(uuid, 'desktop', 'stream-test:' + uuid, datetime(2031, 1, 1)) for uuid in ids])
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def test_real_unread_exit_disconnects_without_draining_remaining_rows(self):
        self.seed_multiple_batches()
        connections = []
        def connect():
            connection = connect_v2_db()
            connections.append(connection)
            return connection
        repository = MeasurementRepository(connect)
        with repository.stream_history_rows(start_at=datetime(2031, 1, 1)) as rows:
            first = next(rows)
            self.assertEqual(len(first), 7)
            self.assertTrue(connections[0].unread_result)
        self.assertFalse(connections[0].is_connected())
        with self.assertRaises(StopIteration):
            next(rows)
        self.assertEqual(len(repository.get_history_rows(start_at=datetime(2031, 1, 1))), 515)

    def test_mapper_failure_with_unread_results_is_safe_and_disconnects(self):
        self.seed_multiple_batches()
        connections = []
        def connect():
            connection = connect_v2_db()
            connections.append(connection)
            return connection
        mapper = database._history_row_to_legacy_tuple
        count = []
        def convert(row):
            count.append(row)
            if len(count) == 2:
                raise ValueError('synthetic private timestamp')
            return mapper(row)
        with patch.object(database, 'MEASUREMENT_REPOSITORY', MeasurementRepository(connect)), \
                patch.object(database, '_history_row_to_legacy_tuple', side_effect=convert):
            with self.assertRaises(database.DesktopReadError) as caught:
                database.get_all_measurements(strict=True)
        self.assertNotIn('synthetic private timestamp', str(caught.exception))
        self.assertFalse(connections[0].is_connected())
