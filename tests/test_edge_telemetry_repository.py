import unittest
from uuid import uuid4

from models.db_connection import connect_v2_db
from services.edge_telemetry_ingestion_service import (
    EdgeTelemetryIngestionService,
)


class EdgeTelemetryRepositoryIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.event_uuids = []
        self.service = EdgeTelemetryIngestionService()

    def tearDown(self):
        connection = connect_v2_db()
        cursor = connection.cursor()
        try:
            for event_uuid in self.event_uuids:
                cursor.execute(
                    "DELETE FROM measurement_batches WHERE event_uuid = %s",
                    (event_uuid,),
                )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def _payload(self, *, readings):
        event_uuid = str(uuid4())
        self.event_uuids.append(event_uuid)
        return {
            "event_uuid": event_uuid,
            "source_key": "edge",
            "source_record_key": f"boot-test:{event_uuid}",
            "captured_at": "2026-09-06T12:30:00.123Z",
            "readings": readings,
        }

    def test_zero_missing_and_replay_are_persisted_idempotently(self):
        telemetry = self._payload(readings={"ph": 0})

        first = self.service.ingest(telemetry)
        replay = self.service.ingest(telemetry)
        snapshot = self.service.measurement_repository.get_snapshot_by_event_uuid(
            telemetry["event_uuid"]
        )

        self.assertEqual(first["disposition"], "inserted")
        self.assertEqual(replay["disposition"], "duplicate")
        self.assertEqual(snapshot["ph"], 0)
        self.assertIsNone(snapshot["orp"])
        self.assertEqual(snapshot["source_key"], "edge")
        self.assertEqual(
            snapshot["source_record_key"],
            telemetry["source_record_key"],
        )

        conflicting = dict(telemetry, readings={"ph": 1})
        with self.assertRaisesRegex(ValueError, "lectura Edge: ph"):
            self.service.ingest(conflicting)

    def test_all_missing_snapshot_still_persists_batch_identity(self):
        telemetry = self._payload(readings={})

        result = self.service.ingest(telemetry)
        snapshot = self.service.measurement_repository.get_snapshot_by_event_uuid(
            telemetry["event_uuid"]
        )

        self.assertEqual(result["disposition"], "inserted")
        self.assertIsNotNone(snapshot["measurement_batch_id"])
        self.assertIsNone(snapshot["ph"])
        self.assertIsNone(snapshot["air_humidity"])


if __name__ == "__main__":
    unittest.main()
