from datetime import datetime, timezone
import json
import logging
import unittest

from hydrobox_edge.backoff import ExponentialBackoff
from hydrobox_edge.health import ComponentState, HealthMonitor, RuntimeState
from hydrobox_edge.logging import JsonFormatter, REDACTED, redact


class HealthLoggingBackoffTests(unittest.TestCase):
    def test_health_distinguishes_storage_hardware_and_remote(self) -> None:
        now = datetime(2026, 9, 5, tzinfo=timezone.utc)
        health = HealthMonitor(lambda: now)
        self.assertEqual(health.snapshot().state, RuntimeState.STARTING)

        health.update("store", ComponentState.ONLINE, "STORE_OK")
        self.assertEqual(health.snapshot().state, RuntimeState.DEGRADED_HARDWARE)
        health.update("serial", ComponentState.ONLINE, "HANDSHAKE_OK")
        snapshot = health.snapshot()
        self.assertEqual(snapshot.state, RuntimeState.DEGRADED_REMOTE)
        self.assertTrue(snapshot.ready)
        health.update("remote", ComponentState.ONLINE, "REMOTE_OK")
        self.assertEqual(health.snapshot().state, RuntimeState.READY)
        health.begin_shutdown()
        self.assertEqual(health.snapshot().state, RuntimeState.STOPPING)
        self.assertFalse(health.snapshot().live)

    def test_redaction_is_recursive_and_json_formatter_omits_exception_text(self) -> None:
        redacted = redact({"site_id": "site_a", "password": "unsafe", "nested": {"api_token": "unsafe"}})
        self.assertEqual(redacted["password"], REDACTED)
        self.assertEqual(redacted["nested"]["api_token"], REDACTED)
        self.assertEqual(redact({"site_key": "site_a"})["site_key"], "site_a")
        self.assertEqual(redact("Authorization: unsafe"), f"Authorization={REDACTED}")

        record = logging.LogRecord("edge", logging.ERROR, __file__, 1, {"password": "unsafe"}, (), None)
        rendered = json.loads(JsonFormatter().format(record))
        self.assertEqual(rendered["password"], REDACTED)
        self.assertNotIn("unsafe", json.dumps(rendered))

    def test_all_configured_remote_components_must_be_online_for_ready(self) -> None:
        health = HealthMonitor()
        health.update("store", ComponentState.ONLINE, "STORE_OK")
        health.update("serial", ComponentState.ONLINE, "HANDSHAKE_OK")
        health.update("message_bus", ComponentState.ONLINE, "ONLINE")
        health.update("central_api", ComponentState.OFFLINE, "TRANSIENT_ERROR")

        self.assertEqual(health.snapshot().state, RuntimeState.DEGRADED_REMOTE)
        health.update("central_api", ComponentState.ONLINE, "ONLINE")
        self.assertEqual(health.snapshot().state, RuntimeState.READY)

    def test_backoff_is_bounded_resettable_and_jitter_is_deterministic(self) -> None:
        backoff = ExponentialBackoff(100, 400, 0.25, lambda: 1.0)
        self.assertEqual([backoff.next_delay_ms() for _ in range(4)], [125, 250, 400, 400])
        backoff.reset()
        self.assertEqual(backoff.next_delay_ms(), 125)


if __name__ == "__main__":
    unittest.main()
