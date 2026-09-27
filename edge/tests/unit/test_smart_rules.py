from datetime import datetime, timedelta, timezone
import unittest

from hydrobox_edge.domain.errors import ProtocolViolation
from hydrobox_edge.domain.smart_rules import SmartRuleDefinition, TelemetryEvidence


RULE_UUID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


def definition(**overrides):
    values = {
        "rule_uuid": RULE_UUID,
        "version": 1,
        "sensor_key": "air_temperature",
        "direction": "above",
        "threshold": 30.0,
        "hysteresis": 2.0,
        "debounce_seconds": 5,
        "cooldown_seconds": 60,
        "freshness_seconds": 30,
        "priority": 50,
        "actuator_key": "fan",
        "actuator_type": "fan",
        "active_state": 1,
        "inactive_state": 0,
        "is_enabled": True,
    }
    values.update(overrides)
    return SmartRuleDefinition.from_mapping(values)


class SmartRuleDomainTests(unittest.TestCase):
    def test_above_and_below_use_exact_edges_and_hysteresis(self) -> None:
        above = definition()
        self.assertTrue(above.target_active(30.0, currently_active=False))
        self.assertTrue(above.target_active(28.01, currently_active=True))
        self.assertFalse(above.target_active(28.0, currently_active=True))

        below = definition(direction="below")
        self.assertTrue(below.target_active(30.0, currently_active=False))
        self.assertTrue(below.target_active(31.99, currently_active=True))
        self.assertFalse(below.target_active(32.0, currently_active=True))

    def test_dosing_non_finite_and_irreversible_definitions_are_rejected(self) -> None:
        for override in (
            {"actuator_type": "dosing_pump"},
            {"threshold": float("nan")},
            {"active_state": 1, "inactive_state": 1},
        ):
            with self.subTest(override=override), self.assertRaises(ProtocolViolation):
                definition(**override)

    def test_evidence_rejects_missing_stale_and_future(self) -> None:
        now = datetime(2026, 9, 27, 12, 0, tzinfo=timezone.utc)
        rule = definition()
        valid = TelemetryEvidence(
            "sample", "air_temperature", "ok", now - timedelta(seconds=30), 0.0
        )
        self.assertEqual(valid.usable_for(rule, now), (True, "ok"))
        self.assertEqual(
            TelemetryEvidence("sample", "air_temperature", "missing", now, None).usable_for(
                rule, now
            ),
            (False, "telemetry_not_ok"),
        )
        self.assertEqual(
            TelemetryEvidence(
                "sample", "air_temperature", "ok", now - timedelta(seconds=31), 30.0
            ).usable_for(rule, now),
            (False, "stale_telemetry"),
        )
        self.assertEqual(
            TelemetryEvidence(
                "sample", "air_temperature", "ok", now + timedelta(milliseconds=1), 30.0
            ).usable_for(rule, now),
            (False, "future_telemetry"),
        )


if __name__ == "__main__":
    unittest.main()
