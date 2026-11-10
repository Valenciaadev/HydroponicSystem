import json
import unittest
from unittest.mock import patch

from hydrobox_edge.camera.config import CameraConfig
from hydrobox_edge.camera.domain import CameraConfigurationError
from hydrobox_edge.camera_main import main


class CameraConfigTests(unittest.TestCase):
    def test_disabled_is_safe_default(self) -> None:
        config = CameraConfig.from_environment({})
        self.assertFalse(config.enabled)
        self.assertEqual(config.adapter, "disabled")
        self.assertEqual(config.capture_format, 'mjpeg')

    def test_capture_format_is_explicit_bounded_and_never_a_pipeline_string(self):
        from dataclasses import replace
        config = CameraConfig.from_environment({'HYDROBOX_CAMERA_CAPTURE_FORMAT': ' NV12 '})
        self.assertEqual(config.capture_format, 'nv12')
        for value in ('', 'auto', 'yuyv', 'nv12 ! filesink location=private'):
            with self.subTest(value=value), self.assertRaises(CameraConfigurationError) as raised:
                CameraConfig.from_environment({'HYDROBOX_CAMERA_CAPTURE_FORMAT': value})
            self.assertNotIn('private', str(raised.exception))
        with self.assertRaises(CameraConfigurationError):
            replace(config, capture_format='arbitrary')

    def test_enabled_fake_is_allowed_only_outside_production(self) -> None:
        config = CameraConfig.from_environment({
            "HYDROBOX_CAMERA_ENABLED": "true",
            "HYDROBOX_CAMERA_ADAPTER": "fake",
            "HYDROBOX_CAMERA_SITE_ID": "site_a",
            "HYDROBOX_CAMERA_DEVICE_ID": "edge_main",
            "HYDROBOX_CAMERA_ENVIRONMENT": "test",
        })
        self.assertTrue(config.enabled)
        with self.assertRaises(CameraConfigurationError):
            CameraConfig.from_environment({
                "HYDROBOX_CAMERA_ENABLED": "true",
                "HYDROBOX_CAMERA_ADAPTER": "fake",
                "HYDROBOX_CAMERA_SITE_ID": "site_a",
                "HYDROBOX_CAMERA_DEVICE_ID": "edge_main",
                "HYDROBOX_CAMERA_ENVIRONMENT": "production",
            })

    def test_whip_requires_https_ca_and_credential(self) -> None:
        base = {
            "HYDROBOX_CAMERA_ENABLED": "1",
            "HYDROBOX_CAMERA_ADAPTER": "whip",
            "HYDROBOX_CAMERA_SITE_ID": "site_a",
            "HYDROBOX_CAMERA_DEVICE_ID": "edge_main",
        }
        with self.assertRaises(CameraConfigurationError):
            CameraConfig.from_environment(base)
        config = CameraConfig.from_environment({
            **base,
            "HYDROBOX_CAMERA_API_BASE_URL": "https://api.example.invalid",
            "HYDROBOX_CAMERA_API_CA_FILE": "/run/secrets/ca.pem",
            "HYDROBOX_CAMERA_API_CREDENTIAL_FILE": "/run/secrets/token",
        })
        self.assertEqual(config.adapter, "whip")

    def test_cli_self_test_never_opens_media(self) -> None:
        with patch.dict("os.environ", {}, clear=True), patch("builtins.print") as output:
            self.assertEqual(main(["--self-test"]), 0)
        document = json.loads(output.call_args.args[0])
        self.assertEqual(document["media"], "not-opened")


if __name__ == "__main__":
    unittest.main()
