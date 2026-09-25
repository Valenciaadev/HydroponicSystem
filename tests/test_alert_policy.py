from datetime import datetime, timedelta, timezone
import unittest

from services.alert_policy import derive_alert_evaluation


NOW = datetime(2026, 9, 24, 12, 0, tzinfo=timezone.utc)


class AlertPolicyTests(unittest.TestCase):
    def test_fresh_install_does_not_invent_alerts(self):
        result = derive_alert_evaluation(
            {"sensors": [], "actuators": [], "commands": [], "dosing": [],
             "automation": [], "devices": []}, now_utc=NOW
        )
        self.assertEqual(result.active_conditions, ())
        self.assertEqual(result.evaluated_dedupe_keys, frozenset())

    def test_zero_is_real_and_low_water_is_critical_without_duplicate_range(self):
        result = derive_alert_evaluation({
            "sensors": [{"sensor_key": "water_level", "value": 0,
                         "min_value": 10, "max_value": 50,
                         "captured_at": NOW - timedelta(seconds=30),
                         "event_uuid": "11111111-1111-4111-8111-111111111111"}]
        }, now_utc=NOW)
        self.assertEqual([item.alert_key for item in result.active_conditions],
                         ["water_level_critical"])
        self.assertIn("sensor_out_of_range:sensor:water_level",
                      result.evaluated_dedupe_keys)

    def test_stale_out_of_range_offline_and_failures_are_evidence_based(self):
        result = derive_alert_evaluation({
            "sensors": [{"sensor_key": "ph", "value": 9,
                         "min_value": 5.5, "max_value": 7,
                         "captured_at": NOW - timedelta(minutes=6)}],
            "actuators": [{"actuator_key": "fan", "availability_key": "offline",
                           "last_seen_at": NOW - timedelta(minutes=1)}],
            "commands": [{"command_uuid": "22222222-2222-4222-8222-222222222222",
                          "status_key": "sent", "expires_at": NOW - timedelta(seconds=1)}],
            "dosing": [{"subject_key": "flora_grow:flora_grow_pump",
                        "request_uuid": "33333333-3333-4333-8333-333333333333",
                        "status_key": "failed", "evidence_at": NOW}],
            "automation": [{"rule_uuid": "44444444-4444-4444-8444-444444444444",
                            "execution_uuid": "55555555-5555-4555-8555-555555555555",
                            "status_key": "failed", "evidence_at": NOW}],
            "devices": [{"device_key": "edge_main", "event_uuid": "66666666-6666-4666-8666-666666666666",
                         "observed_at": NOW - timedelta(minutes=6),
                         "components": [{"component_key": "serial_link",
                                         "state": "failed", "updated_at": NOW}]}],
        }, now_utc=NOW)
        self.assertEqual(
            {item.alert_key for item in result.active_conditions},
            {"telemetry_stale", "sensor_out_of_range", "actuator_offline",
             "command_timeout", "dosing_failed", "automation_failed",
             "edge_offline", "arduino_offline"},
        )

    def test_unknown_missing_and_command_without_expiry_do_not_alert(self):
        result = derive_alert_evaluation({
            "sensors": [{"sensor_key": "ph", "value": None,
                         "min_value": 5, "max_value": 7, "captured_at": None}],
            "actuators": [{"actuator_key": "fan", "availability_key": "unknown"}],
            "commands": [{"command_uuid": "22222222-2222-4222-8222-222222222222",
                          "status_key": "sent", "expires_at": None}],
        }, now_utc=NOW)
        self.assertEqual(result.active_conditions, ())


if __name__ == "__main__":
    unittest.main()
