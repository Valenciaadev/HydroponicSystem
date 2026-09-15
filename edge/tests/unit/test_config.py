from pathlib import Path
import unittest

from hydrobox_edge.config import EdgeConfig, Environment
from hydrobox_edge.domain.errors import ConfigurationError


class EdgeConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.values = {
            "HYDROBOX_EDGE_SITE_ID": "site_test",
            "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
            "HYDROBOX_EDGE_ENVIRONMENT": "test",
            "HYDROBOX_EDGE_STATE_DIR": str((Path.cwd() / "edge-test-state").resolve()),
        }

    def test_safe_test_defaults_are_typed(self) -> None:
        config = EdgeConfig.from_environment(self.values)

        self.assertEqual(config.environment, Environment.TEST)
        self.assertEqual(config.serial_adapter, "fake")
        self.assertEqual(config.message_bus_adapter, "fake")
        self.assertEqual(config.central_api_adapter, "disabled")
        self.assertEqual(config.api_request_timeout_seconds, 15)
        self.assertEqual(config.database_path, config.state_dir / "edge.sqlite3")
        self.assertEqual(config.retry.initial_ms, 250)

    def test_missing_identity_and_relative_state_fail_closed(self) -> None:
        for key in ("HYDROBOX_EDGE_SITE_ID", "HYDROBOX_EDGE_DEVICE_ID"):
            values = dict(self.values)
            del values[key]
            with self.subTest(key=key), self.assertRaises(ConfigurationError):
                EdgeConfig.from_environment(values)
        values = dict(self.values, HYDROBOX_EDGE_STATE_DIR="relative/state")
        with self.assertRaises(ConfigurationError):
            EdgeConfig.from_environment(values)

    def test_adapter_specific_fields_are_validated(self) -> None:
        values = dict(self.values, HYDROBOX_EDGE_SERIAL_ADAPTER="pyserial")
        with self.assertRaises(ConfigurationError):
            EdgeConfig.from_environment(values)
        values["HYDROBOX_EDGE_SERIAL_PORT"] = "COM_TEST"
        self.assertEqual(EdgeConfig.from_environment(values).serial_port, "COM_TEST")
        values["HYDROBOX_EDGE_MESSAGE_BUS_ADAPTER"] = "https"
        with self.assertRaises(ConfigurationError):
            EdgeConfig.from_environment(values)

    def test_production_rejects_fakes_and_requires_central_transport(self) -> None:
        values = dict(self.values, HYDROBOX_EDGE_ENVIRONMENT="production")
        with self.assertRaisesRegex(ConfigurationError, "fake"):
            EdgeConfig.from_environment(values)

        values.update(
            HYDROBOX_EDGE_SERIAL_ADAPTER="pyserial",
            HYDROBOX_EDGE_SERIAL_PORT="/dev/ttyACM0",
            HYDROBOX_EDGE_MESSAGE_BUS_ADAPTER="disabled",
        )
        with self.assertRaisesRegex(ConfigurationError, "central transport"):
            EdgeConfig.from_environment(values)

        values["HYDROBOX_EDGE_CENTRAL_API_ADAPTER"] = "https"
        values.update(
            HYDROBOX_EDGE_API_BASE_URL="https://api.example.invalid",
            HYDROBOX_EDGE_API_CA_FILE=str((Path.cwd() / "ca.pem").resolve()),
            HYDROBOX_EDGE_API_CREDENTIAL_FILE=str((Path.cwd() / "credential").resolve()),
        )
        config = EdgeConfig.from_environment(values)
        self.assertEqual(config.environment, Environment.PRODUCTION)
        self.assertEqual(config.api_request_timeout_seconds, 15)

        values["HYDROBOX_EDGE_API_BASE_URL"] = "https://user@example.invalid"
        with self.assertRaisesRegex(ConfigurationError, "valid HTTPS"):
            EdgeConfig.from_environment(values)

    def test_real_remote_adapters_require_tls_material_without_reading_it(self) -> None:
        values = dict(self.values, HYDROBOX_EDGE_MESSAGE_BUS_ADAPTER="mqtt")
        with self.assertRaisesRegex(ConfigurationError, "mqtt requires"):
            EdgeConfig.from_environment(values)
        values.update(
            HYDROBOX_EDGE_MQTT_HOST="broker.example.invalid",
            HYDROBOX_EDGE_MQTT_CA_FILE=str((Path.cwd() / "ca.pem").resolve()),
            HYDROBOX_EDGE_MQTT_CERT_FILE=str((Path.cwd() / "cert.pem").resolve()),
            HYDROBOX_EDGE_MQTT_KEY_FILE=str((Path.cwd() / "key.pem").resolve()),
        )
        self.assertEqual(EdgeConfig.from_environment(values).mqtt_port, 8883)

        values = dict(self.values, HYDROBOX_EDGE_CENTRAL_API_ADAPTER="https")
        with self.assertRaisesRegex(ConfigurationError, "HTTPS"):
            EdgeConfig.from_environment(values)

    def test_retry_ranges_are_bounded_and_ordered(self) -> None:
        values = dict(
            self.values,
            HYDROBOX_EDGE_RETRY_INITIAL_MS="2000",
            HYDROBOX_EDGE_RETRY_MAX_MS="1000",
        )
        with self.assertRaises(ConfigurationError):
            EdgeConfig.from_environment(values)
        values["HYDROBOX_EDGE_RETRY_MAX_MS"] = "3000"
        values["HYDROBOX_EDGE_RETRY_JITTER_RATIO"] = "1.1"
        with self.assertRaises(ConfigurationError):
            EdgeConfig.from_environment(values)


if __name__ == "__main__":
    unittest.main()
