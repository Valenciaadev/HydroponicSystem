import unittest
from datetime import datetime, timezone

from services.physical_evidence_service import PhysicalEvidenceService


UUID = "22222222-2222-4222-8222-222222222222"
NOW = datetime(2026, 9, 6, 18, 0, tzinfo=timezone.utc)


class FakeActuatorRepository:
    def __init__(self):
        self.calls = []

    def mark_acknowledged(self, *args, **kwargs):
        self.calls.append(("acknowledged", args, kwargs))
        return {"status_key": "acknowledged"}

    def mark_failed(self, *args, **kwargs):
        self.calls.append(("failed", args, kwargs))
        return {"status_key": "failed"}

    def mark_expired(self, *args, **kwargs):
        self.calls.append(("expired", args, kwargs))
        return {"status_key": "expired"}

    def record_reported_state(self, *args, **kwargs):
        self.calls.append(("state", args, kwargs))
        return {"reported_state": args[1]}


class PhysicalEvidenceServiceTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeActuatorRepository()
        self.service = PhysicalEvidenceService(self.repository)

    def test_completed_ack_and_state_are_independent_projections(self):
        result = self.service.project(
            "command_result",
            {
                "command_uuid": UUID,
                "status": "completed",
                "stage": "completed",
                "basis": "output_applied",
            },
            occurred_at=NOW,
        )
        state = self.service.project(
            "reported_state",
            {
                "command_uuid": UUID,
                "actuator_key": "fan",
                "state": 1,
                "basis": "output_applied",
            },
            occurred_at=NOW,
        )

        self.assertEqual(result["status_key"], "acknowledged")
        self.assertEqual(state["reported_state"], 1)
        self.assertEqual(self.repository.calls[0][0], "acknowledged")
        self.assertEqual(self.repository.calls[1][0], "state")
        self.assertEqual(self.repository.calls[1][2]["command_uuid"], UUID)

    def test_failed_and_expired_map_without_fake_ack(self):
        for status, code in (("failed", "HARDWARE_FAULT"), ("expired", "COMMAND_EXPIRED")):
            self.service.project(
                "command_result",
                {"command_uuid": UUID, "status": status, "code": code},
                occurred_at=NOW,
            )

        self.assertEqual([call[0] for call in self.repository.calls], ["failed", "expired"])
        self.assertEqual(self.repository.calls[0][1][1], "Edge/Arduino: HARDWARE_FAULT")

    def test_rejects_accepted_invalid_state_and_naive_time(self):
        invalid_cases = (
            (
                "command_result",
                {"command_uuid": UUID, "status": "accepted"},
                NOW,
            ),
            (
                "reported_state",
                {"actuator_key": "fan", "state": True, "basis": "output_applied"},
                NOW,
            ),
            (
                "reported_state",
                {"actuator_key": "fan", "state": 1, "basis": "desired"},
                NOW,
            ),
            (
                "reported_state",
                {"actuator_key": "fan", "state": 1, "basis": "output_applied"},
                datetime(2026, 9, 6, 18, 0),
            ),
        )
        for topic, payload, occurred_at in invalid_cases:
            with self.subTest(topic=topic, payload=payload):
                with self.assertRaises(ValueError):
                    self.service.project(topic, payload, occurred_at=occurred_at)
        self.assertEqual(self.repository.calls, [])


if __name__ == "__main__":
    unittest.main()
