import unittest
from datetime import datetime, timezone

from services.edge_telemetry_ingestion_service import (
    EdgeTelemetryIngestionService,
)


EVENT_UUID = "22222222-2222-4222-8222-222222222222"
CAPTURED_AT = datetime(2026, 9, 6, 12, 30, tzinfo=timezone.utc)


def payload(**overrides):
    value = {
        "event_uuid": EVENT_UUID,
        "source_key": "edge",
        "source_record_key": "boot-a:batch-7",
        "captured_at": "2026-09-06T12:30:00Z",
        "readings": {"ph": 0, "air_temperature": 24.5},
    }
    value.update(overrides)
    return value


class FakeMeasurementRepository:
    def __init__(self, existing=None):
        self.existing = existing
        self.saved = []

    def get_snapshot_by_event_uuid(self, event_uuid):
        self.requested_event_uuid = event_uuid
        return self.existing

    def save_snapshot(self, **kwargs):
        self.saved.append(kwargs)
        return {
            "measurement_batch_id": 41,
            "event_uuid": kwargs["event_uuid"],
        }


class EdgeTelemetryIngestionServiceTests(unittest.TestCase):
    def test_zero_and_missing_are_distinct_and_source_is_preserved(self):
        repository = FakeMeasurementRepository()
        service = EdgeTelemetryIngestionService(repository)

        result = service.ingest(payload())

        self.assertEqual(result["disposition"], "inserted")
        saved = repository.saved[0]
        self.assertEqual(saved["ph"], 0)
        self.assertIsNone(saved["orp"])
        self.assertIsNone(saved["water_level"])
        self.assertEqual(saved["captured_at"], CAPTURED_AT)
        self.assertEqual(saved["source_key"], "edge")
        self.assertEqual(saved["source_record_key"], "boot-a:batch-7")
        self.assertTrue(saved["allow_empty"])
        self.assertEqual(result["view_payload"]["ph"], 0)
        self.assertIsNone(result["view_payload"]["orp"])

    def test_identical_replay_is_idempotent_and_not_saved_again(self):
        existing = {
            "measurement_batch_id": 41,
            "event_uuid": EVENT_UUID,
            "source_key": "edge",
            "source_record_key": "boot-a:batch-7",
            "captured_at": CAPTURED_AT.replace(tzinfo=None),
            "ph": 0,
            "orp": None,
            "water_temperature": None,
            "water_level": None,
            "air_temperature": 24.5,
            "air_humidity": None,
        }
        repository = FakeMeasurementRepository(existing)

        result = EdgeTelemetryIngestionService(repository).ingest(payload())

        self.assertEqual(result["disposition"], "duplicate")
        self.assertEqual(repository.saved, [])

    def test_conflicting_replay_is_rejected(self):
        existing = {
            "event_uuid": EVENT_UUID,
            "source_key": "edge",
            "source_record_key": "boot-a:batch-7",
            "captured_at": CAPTURED_AT.replace(tzinfo=None),
            "ph": 1,
        }
        service = EdgeTelemetryIngestionService(
            FakeMeasurementRepository(existing)
        )

        with self.assertRaisesRegex(ValueError, "lectura Edge: ph"):
            service.ingest(payload())

    def test_invalid_time_sensor_or_nonfinite_value_is_rejected(self):
        service = EdgeTelemetryIngestionService(
            FakeMeasurementRepository()
        )
        invalid_payloads = (
            payload(captured_at="2026-09-06T12:30:00"),
            payload(readings={"unknown": 1}),
            payload(readings={"ph": float("nan")}),
            payload(readings={"ph": False}),
        )
        for invalid in invalid_payloads:
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    service.ingest(invalid)

    def test_all_missing_snapshot_keeps_batch_identity(self):
        repository = FakeMeasurementRepository()
        result = EdgeTelemetryIngestionService(repository).ingest(
            payload(readings={})
        )

        self.assertEqual(result["disposition"], "inserted")
        self.assertTrue(repository.saved[0]["allow_empty"])
        self.assertTrue(
            all(
                repository.saved[0][sensor_key] is None
                for sensor_key in (
                    "ph",
                    "orp",
                    "water_temperature",
                    "water_level",
                    "air_temperature",
                    "air_humidity",
                )
            )
        )


if __name__ == "__main__":
    unittest.main()
