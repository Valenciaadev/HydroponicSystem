from copy import deepcopy
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
import unittest

from hydrobox_edge.application.physical_session import CANONICAL_CAPABILITIES
from hydrobox_edge.domain.local_snapshot import ACTUATOR_KEYS, project_local_snapshot
from hydrobox_edge.domain.telemetry import SENSOR_UNITS


NOW = datetime(2026, 10, 23, 12, tzinfo=timezone.utc)
BOOT = "0123456789abcdef"
SESSION = "11111111-1111-4111-8111-111111111111"
COMMAND = "22222222-2222-4222-8222-222222222222"


class LocalSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.record = {
            "observed_at": NOW.isoformat(),
            "payload": {
                "sensor_key": "ph", "unit": "pH", "status": "ok", "value": 0,
                "boot_id": BOOT, "edge_session": SESSION, "batch_seq": 1,
                "uptime_ms": 100,
            },
        }
        self.monotonic = {
            "boot_id": BOOT, "batch_seq": 1, "uptime_ms": 100,
            "sample_status": "ok", "age_ms": 0, "freshness": "fresh",
        }
        self.report = {
            "actuator_key": "fan", "state": 1, "basis": "output_applied",
            "observed_at": NOW.isoformat(), "command_uuid": COMMAND,
        }

    def snapshot(self, **changes):
        args = dict(
            now=NOW, boot_id=BOOT, edge_session=SESSION, link_online=True,
            telemetry={"ph": self.record}, reported_states={"fan": self.report},
            telemetry_freshness={"ph": self.monotonic}, freshness_ms=5_000,
        )
        args.update(changes)
        return project_local_snapshot(**args)

    def ph(self, **changes):
        return next(item for item in self.snapshot(**changes).sensors if item.sensor_key == "ph")

    def test_canonical_bounded_keys_match_physical_contract_and_ignore_unknowns(self):
        snapshot = self.snapshot(telemetry={"unknown": {"secret": "not-exported"}},
                                 reported_states={"unknown": self.report})
        self.assertEqual(tuple(item.sensor_key for item in snapshot.sensors), tuple(SENSOR_UNITS))
        self.assertEqual(tuple(item.actuator_key for item in snapshot.actuators), ACTUATOR_KEYS)
        self.assertEqual(set(ACTUATOR_KEYS), CANONICAL_CAPABILITIES - set(SENSOR_UNITS))
        self.assertTrue(all(item.evidence.freshness == "absent" for item in snapshot.sensors))
        self.assertNotIn("secret", repr(snapshot))

    def test_zero_is_live_only_with_matching_recent_monotonic_evidence(self):
        item = self.ph()
        self.assertEqual(item.value, 0)
        self.assertTrue(item.is_live)
        self.assertEqual(item.evidence.freshness, "current")
        self.assertEqual(item.evidence.observed_at, NOW)

    def test_all_six_readings_keep_their_canonical_units_and_drop_private_extras(self):
        telemetry, freshness = {}, {}
        for key, unit in SENSOR_UNITS.items():
            record = deepcopy(self.record)
            record["payload"].update(sensor_key=key, unit=unit, secret="PRIVATE_MARKER")
            telemetry[key] = record
            freshness[key] = dict(self.monotonic)
        snapshot = self.snapshot(telemetry=telemetry, telemetry_freshness=freshness)
        self.assertTrue(all(item.is_live for item in snapshot.sensors))
        self.assertEqual({item.sensor_key: item.unit for item in snapshot.sensors}, SENSOR_UNITS)
        self.assertNotIn("PRIVATE_MARKER", repr(snapshot))

    def test_missing_and_error_are_current_evidence_not_live_values(self):
        for status in ("missing", "error"):
            with self.subTest(status=status):
                self.record["payload"].update(status=status, value=None, error_code="NO_ECHO")
                self.monotonic["sample_status"] = status
                item = self.ph()
                self.assertFalse(item.is_live)
                self.assertEqual(item.status, status)
                self.assertIsNone(item.value)
                self.assertEqual(item.evidence.freshness, "current")

    def test_expiry_boundary_uses_both_clocks_without_extending_age(self):
        self.monotonic["age_ms"] = 4_999
        self.assertTrue(self.ph().is_live)
        self.monotonic["age_ms"] = 5_000
        self.assertEqual(self.ph().evidence.reason, "expired")
        self.monotonic["age_ms"] = 0
        self.assertFalse(self.ph(now=NOW + timedelta(seconds=5)).is_live)

    def test_old_session_or_boot_never_looks_live_after_restart(self):
        for changes in ({"boot_id": "fedcba9876543210"}, {"edge_session": COMMAND}):
            with self.subTest(changes=changes):
                item = self.ph(**changes)
                self.assertEqual(item.evidence.reason, "different_session")
                self.assertEqual(item.value, 0)
                self.assertFalse(item.is_live)

    def test_offline_link_and_unknown_session_do_not_hide_cached_values_or_claim_live(self):
        for changes, reason in (
            ({"link_online": False}, "link_offline"),
            ({"boot_id": None}, "session_unverified"),
            ({"edge_session": None}, "session_unverified"),
        ):
            with self.subTest(reason=reason):
                item = self.ph(**changes)
                self.assertEqual(item.evidence.reason, reason)
                self.assertEqual(item.value, 0)
                self.assertFalse(item.is_live)

    def test_future_including_submillisecond_or_naive_timestamps_are_not_fresh(self):
        for timestamp in ((NOW + timedelta(microseconds=1)).isoformat(),
                          NOW.replace(tzinfo=None).isoformat(), "not-a-time"):
            with self.subTest(timestamp=timestamp):
                self.record["observed_at"] = timestamp
                self.assertFalse(self.ph().is_live)
        self.record["observed_at"] = NOW.astimezone(timezone(timedelta(hours=-6))).isoformat()
        self.assertTrue(self.ph().is_live)

    def test_absent_monotonic_cache_does_not_restore_live_from_wall_time(self):
        item = self.ph(telemetry_freshness={})
        self.assertEqual(item.evidence.reason, "no_monotonic_evidence")
        self.assertFalse(item.is_live)

    def test_different_monotonic_sample_or_status_is_not_borrowed(self):
        for field, value in (("boot_id", "other"), ("batch_seq", 2),
                             ("uptime_ms", 101), ("batch_seq", True), ("sample_status", "error")):
            with self.subTest(field=field):
                mismatch = {**self.monotonic, field: value}
                item = self.ph(telemetry_freshness={"ph": mismatch})
                self.assertEqual(item.evidence.reason, "evidence_mismatch")
                self.assertFalse(item.is_live)

    def test_invalid_or_stale_monotonic_age_never_claims_live(self):
        for age in (-1, True, None, "0", 0.0):
            with self.subTest(age=age):
                self.monotonic["age_ms"] = age
                self.assertEqual(self.ph().evidence.reason, "invalid_monotonic_age")
        self.monotonic.update(age_ms=0, freshness="stale")
        self.assertFalse(self.ph().is_live)

    def test_bad_samples_are_not_silently_coerced_or_exposed(self):
        original = deepcopy(self.record["payload"])
        for field, value in (
            ("value", True), ("value", "0"), ("value", float("nan")),
            ("value", float("inf")), ("value", 10 ** 400),
            ("sensor_key", "orp"), ("unit", "mV"), ("status", []),
            ("batch_seq", True), ("uptime_ms", -1), ("error_code", "PRIVATE"),
        ):
            with self.subTest(field=field, kind=type(value).__name__):
                self.record["payload"] = {**original, field: value}
                item = self.ph()
                self.assertEqual(item.evidence.reason, "invalid_sample")
                self.assertIsNone(item.value)

    def test_malformed_records_do_not_poison_other_canonical_readings(self):
        for record in ([], "PRIVATE", {"payload": []}, {"payload": None}):
            with self.subTest(record=type(record).__name__):
                snapshot = self.snapshot(telemetry={"ph": record})
                self.assertEqual(len(snapshot.sensors), 6)
                self.assertTrue(all(not item.is_live for item in snapshot.sensors))

    def test_absent_and_recent_legacy_report_are_not_fake_off_or_ack(self):
        fan = next(item for item in self.snapshot().actuators if item.actuator_key == "fan")
        self.assertEqual(fan.reported_state, 1)
        self.assertEqual(fan.basis, "output_applied")
        self.assertEqual(fan.command_uuid, COMMAND)
        self.assertEqual(fan.evidence.reason, "session_unverified")
        missing = next(item for item in self.snapshot().actuators if item.actuator_key == "water_pump")
        self.assertIsNone(missing.reported_state)
        self.assertEqual(missing.evidence.freshness, "absent")

    def test_invalid_reports_fail_closed_without_converting_bool_string_or_desired(self):
        for changes in ({"state": True}, {"state": "1"}, {"state": None, "desired_state": 1},
                        {"basis": []}, {"basis": "PRIVATE"}, {"command_uuid": "PRIVATE"},
                        {"actuator_key": "water_pump"}):
            with self.subTest(changes=changes):
                report = {**self.report, **changes}
                fan = self.snapshot(reported_states={"fan": report}).actuators[0]
                self.assertIsNone(fan.reported_state)
                self.assertEqual(fan.evidence.reason, "invalid_report")

    def test_all_canonical_report_bases_are_preserved_without_upgrading_to_live(self):
        for basis in ("output_applied", "feedback_verified", "safe_state_applied"):
            with self.subTest(basis=basis):
                self.report["basis"] = basis
                fan = self.snapshot().actuators[0]
                self.assertEqual(fan.basis, basis)
                self.assertEqual(fan.evidence.freshness, "unverified")

    def test_input_mutation_cannot_change_frozen_snapshot_and_projection_does_not_write(self):
        original = deepcopy((self.record, self.monotonic, self.report))
        snapshot = self.snapshot()
        self.assertEqual((self.record, self.monotonic, self.report), original)
        self.record["payload"]["value"] = 7
        self.report["state"] = 0
        self.assertEqual(next(item for item in snapshot.sensors if item.sensor_key == "ph").value, 0)
        self.assertEqual(snapshot.actuators[0].reported_state, 1)
        with self.assertRaises(FrozenInstanceError):
            snapshot.actuators[0].reported_state = 0

    def test_invalid_policy_clock_or_input_is_rejected_before_projection(self):
        for changes in ({"freshness_ms": True}, {"freshness_ms": 0},
                        {"now": NOW.replace(tzinfo=None)}, {"link_online": "yes"},
                        {"boot_id": True}, {"edge_session": ""},
                        {"telemetry": []}, {"reported_states": None}, {"telemetry_freshness": []},
                        {"reported_freshness": []}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.snapshot(**changes)

    def current_report(self, *, age=0, record_changes=None, cache_changes=None, **changes):
        report = {**self.report, "boot_id": BOOT, "edge_session": SESSION,
                  "uptime_ms": 100, "frame_seq": 2, **(record_changes or {})}
        cache = {**report, "age_ms": age, **(cache_changes or {})}
        return self.snapshot(reported_states={"fan": report}, reported_freshness={"fan": cache},
                             **changes).actuators[0]

    def test_current_report_requires_correlated_committed_monotonic_evidence(self):
        fan = self.current_report()
        self.assertEqual(fan.reported_state, 1)
        self.assertEqual(fan.basis, "output_applied")
        self.assertEqual(fan.evidence.freshness, "current")
        self.assertFalse(hasattr(fan, "acknowledged"))

    def test_report_mismatch_and_invalid_ages_do_not_borrow_freshness(self):
        for field, value in (("state", 0), ("basis", "feedback_verified"),
                             ("command_uuid", None), ("frame_seq", 3), ("uptime_ms", True),
                             ("observed_at", "other")):
            with self.subTest(field=field):
                fan = self.current_report(cache_changes={field: value})
                self.assertEqual(fan.evidence.reason, "evidence_mismatch")
        for age in (-1, None, True, "0"):
            with self.subTest(age=age):
                self.assertEqual(self.current_report(age=age).evidence.reason, "invalid_monotonic_age")
        self.assertEqual(self.current_report(record_changes={"frame_seq": True}).evidence.reason,
                         "invalid_report_identity")

    def test_report_future_expired_other_session_and_offline_are_not_current(self):
        for options, reason in (
            ({"now": NOW + timedelta(seconds=5)}, "expired"),
            ({"age": 5_000}, "expired"),
            ({"now": NOW - timedelta(microseconds=1)}, "clock_future"),
            ({"edge_session": COMMAND}, "different_session"),
            ({"link_online": False}, "link_offline"),
        ):
            with self.subTest(reason=reason):
                self.assertEqual(self.current_report(**options).evidence.reason, reason)


if __name__ == "__main__":
    unittest.main()
