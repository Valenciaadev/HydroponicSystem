import unittest
from datetime import datetime, timedelta, timezone

from services.edge_command_gateway import (
    DisabledEdgeCommandGateway,
    SimulatedEdgeCommandGateway,
)
from services.operational_status import OperationalStatusService


NOW = datetime(2026, 9, 23, 18, 0, tzinfo=timezone.utc)


class OperationalStatusTests(unittest.TestCase):
    def setUp(self):
        self.service = OperationalStatusService(
            stale_after=timedelta(minutes=5),
            now_utc=lambda: NOW,
        )

    def test_freshness_distinguishes_unknown_online_stale_and_clock_skew(self):
        self.assertEqual(self.service.freshness(None).key, "unknown")
        self.assertEqual(
            self.service.freshness(NOW - timedelta(minutes=2)).key,
            "online",
        )
        stale = self.service.freshness(NOW - timedelta(minutes=6))
        self.assertEqual(stale.key, "stale")
        self.assertEqual(stale.age_seconds, 360)
        self.assertEqual(
            self.service.freshness(NOW + timedelta(seconds=1)).key,
            "unknown",
        )

    def test_telemetry_keeps_zero_distinct_from_missing(self):
        zero = self.service.telemetry(
            {"value": 0, "captured_at": NOW - timedelta(seconds=5)}
        )
        missing = self.service.telemetry(
            {"value": None, "captured_at": NOW - timedelta(seconds=5)}
        )
        self.assertEqual(zero.key, "online")
        self.assertEqual(missing.key, "unknown")

    def test_actuator_explicit_offline_wins_and_old_online_is_stale(self):
        offline = self.service.actuator(
            {"availability_key": "offline", "last_seen_at": NOW}
        )
        stale = self.service.actuator(
            {
                "availability_key": "online",
                "last_seen_at": NOW - timedelta(minutes=8),
            }
        )
        self.assertEqual(offline.key, "offline")
        self.assertEqual(stale.key, "stale")

    def test_command_lifecycle_never_promotes_sent_to_ack(self):
        cases = {
            "pending": "requested",
            "sent": "sent",
            "accepted": "accepted",
            "failed": "failed",
            "expired": "expired",
        }
        for stored, expected in cases.items():
            with self.subTest(stored=stored):
                self.assertEqual(
                    self.service.command(
                        {
                            "status_key": stored,
                            "requested_at": NOW,
                            "sent_at": NOW,
                            "accepted_at": NOW,
                            "failed_at": NOW,
                            "expires_at": NOW,
                        }
                    ).key,
                    expected,
                )
        self.assertEqual(
            self.service.command(
                {"status_key": "acknowledged", "acknowledged_at": NOW}
            ).key,
            "completed",
        )
        self.assertEqual(
            self.service.command(
                {"status_key": "acknowledged", "acknowledged_at": None}
            ).key,
            "unknown",
        )

    def test_command_timeout_is_visible_without_inventing_a_terminal_state(self):
        delayed = self.service.command(
            {
                "status_key": "sent",
                "sent_at": NOW - timedelta(minutes=8),
                "expires_at": NOW - timedelta(minutes=1),
            }
        )

        self.assertEqual(delayed.key, "sent")
        self.assertEqual(delayed.tone, "warning")
        self.assertIn("Esperando confirmación", delayed.label)
        self.assertIn("Todavía no se sabe si se ejecutó", delayed.detail)

    def test_reported_state_is_separate_from_command_lifecycle(self):
        reported = self.service.reported(
            {"reported_state": 0, "reported_at": NOW}
        )
        self.assertEqual(reported.key, "reported")
        self.assertIn("apagado", reported.label)
        self.assertEqual(
            self.service.command({"status_key": "sent", "sent_at": NOW}).key,
            "sent",
        )

    def test_gateway_reconnection_and_simulation_are_explicit(self):
        gateway = SimulatedEdgeCommandGateway(now_utc=lambda: NOW)
        self.assertEqual(
            self.service.gateway(gateway.status_snapshot()).key,
            "offline",
        )
        gateway.start()
        online = self.service.gateway(gateway.status_snapshot())
        self.assertEqual(online.key, "online")
        self.assertIn("simuladas", online.detail)
        gateway.close()
        self.assertEqual(
            self.service.gateway(gateway.status_snapshot()).key,
            "offline",
        )
        self.assertEqual(
            self.service.gateway(
                DisabledEdgeCommandGateway().status_snapshot()
            ).key,
            "offline",
        )


if __name__ == "__main__":
    unittest.main()
