from pathlib import Path
import tempfile
import unittest

from hydrobox_edge.bootstrap import bootstrap_resources
from hydrobox_edge.config import EdgeConfig
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.health import RuntimeState
from hydrobox_edge.instance_lock import InstanceLockError


class BootstrapTests(unittest.TestCase):
    def test_store_is_opened_before_transports_and_closed_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            values = {
                "HYDROBOX_EDGE_SITE_ID": "site_test",
                "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
                "HYDROBOX_EDGE_ENVIRONMENT": "test",
                "HYDROBOX_EDGE_STATE_DIR": str(Path(directory).resolve()),
            }
            resources = bootstrap_resources(EdgeConfig.from_environment(values))
            self.assertEqual(resources.health.snapshot().state, RuntimeState.DEGRADED_HARDWARE)
            resources.close()
            with self.assertRaises(StoreError):
                resources.store.integrity_check()

    def test_second_instance_is_rejected_before_store_ownership(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            values = {
                "HYDROBOX_EDGE_SITE_ID": "site_test",
                "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
                "HYDROBOX_EDGE_ENVIRONMENT": "test",
                "HYDROBOX_EDGE_STATE_DIR": str(Path(directory).resolve()),
            }
            config = EdgeConfig.from_environment(values)
            first = bootstrap_resources(config)
            try:
                with self.assertRaises(InstanceLockError):
                    bootstrap_resources(config)
            finally:
                first.close()
            reopened = bootstrap_resources(config)
            reopened.close()


if __name__ == "__main__":
    unittest.main()
