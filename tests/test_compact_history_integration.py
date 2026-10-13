"""Run ONLY via the existing isolated MariaDB repository verifier."""
import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from models.db_connection import connect_v2_db
from models.repositories.measurement_repository import MeasurementRepository
from models.telemetry_compatibility import MEASUREMENT_KEYS, snapshot_to_legacy_tuple, history_row_to_legacy_tuple
from models import database
from unittest.mock import patch


class CompactHistoryIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.repository = MeasurementRepository()
        self.uuids = []
        self.start = datetime(2030, 1, 1, 12)
        self.end = self.start + timedelta(seconds=1)
        for offset, values in ((0, {'ph': 0}), (0, {'ph': 6.2, 'orp': 350}),
                               (.5, {}), (1, {'water_level': 10})):
            uuid = str(uuid4())
            self.uuids.append(uuid)
            self.repository.save_snapshot(**values,
                captured_at=(self.start + timedelta(seconds=offset)).replace(tzinfo=timezone.utc),
                event_uuid=uuid, source_key='desktop', source_record_key='compact-test:' + uuid,
                allow_empty=True)

    def tearDown(self):
        connection = connect_v2_db()
        cursor = connection.cursor()
        try:
            for uuid in self.uuids:
                cursor.execute('DELETE FROM measurement_batches WHERE event_uuid = %s', (uuid,))
            connection.commit()
        finally:
            cursor.close()
            connection.close()

    def test_real_projection_equals_full_snapshot_values_order_and_bounds(self):
        full = self.repository.get_snapshots(start_at=self.start, end_at=self.end)
        compact = self.repository.get_history_rows(start_at=self.start, end_at=self.end)
        self.assertEqual(compact, [tuple(row[key] for key in (*MEASUREMENT_KEYS, 'captured_at')) for row in full])
        self.assertEqual(len(compact), 3)
        self.assertTrue(all(len(row) == 7 for row in compact))
        # Same captured_at is ordered by batch ID descending, just like the full API.
        self.assertEqual(full[1]['event_uuid'], self.uuids[1])
        self.assertEqual(full[2]['event_uuid'], self.uuids[0])
        self.assertEqual(compact[2][0], 0)
        self.assertTrue(all(value is None for value in compact[0][:6]))
        self.assertEqual([history_row_to_legacy_tuple(row) for row in compact],
                         [snapshot_to_legacy_tuple(row) for row in full])

    def test_real_adapter_preserves_all_rows_and_display_contract(self):
        with patch.object(database, 'MEASUREMENT_REPOSITORY', self.repository), \
                patch.object(database, '_local_period_start_utc', return_value=self.start):
            result = database.get_measurements_by_month(strict=True)
        full = self.repository.get_snapshots(start_at=self.start)
        self.assertEqual(result, [snapshot_to_legacy_tuple(row) for row in full])
        self.assertEqual(len(result), 4)
