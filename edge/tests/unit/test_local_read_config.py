from pathlib import Path
import unittest
from unittest.mock import patch

from hydrobox_edge.config import EdgeConfig, LocalReadConfig
from hydrobox_edge.domain.errors import ConfigurationError


class LocalReadConfigTests(unittest.TestCase):
    def setUp(self):
        self.root = Path.cwd().anchor
        self.socket = Path(self.root) / "hb-ipc" / "r.sock"
        self.values = {"HYDROBOX_EDGE_SITE_ID": "site_test", "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
                       "HYDROBOX_EDGE_STATE_DIR": str(Path(self.root) / "hb-state")}

    def test_default_is_disabled_without_any_filesystem_probe(self):
        with patch.object(Path, "lstat", side_effect=AssertionError("no I/O during config")), \
                patch.object(Path, "mkdir", side_effect=AssertionError("no provisioning")):
            self.assertIsNone(EdgeConfig.from_environment(self.values).local_read)
            self.values.update(HYDROBOX_EDGE_LOCAL_READ_SOCKET=str(self.socket),
                               HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS="0,1000")
            config = EdgeConfig.from_environment(self.values)
            self.assertEqual(config.local_read, LocalReadConfig(self.socket, frozenset({0, 1000})))

    def test_partial_duplicate_noncanonical_or_unbounded_uid_list_rejects(self):
        for uids in ("", "1000,1000", "01", "-1", "1, 2", "true", "1,2,3,4,5", "2147483648"):
            with self.subTest(uids=uids), self.assertRaises(ConfigurationError):
                EdgeConfig.from_environment({**self.values,
                    "HYDROBOX_EDGE_LOCAL_READ_SOCKET": str(self.socket), "HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS": uids})
        with self.assertRaises(ConfigurationError):
            EdgeConfig.from_environment({**self.values, "HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS": "1000"})

    def test_relative_abstract_parent_traversal_or_overlong_path_rejects(self):
        for path in ("relative", "\0abstract", str(self.socket.parent / ".." / "r.sock"),
                     str(self.socket.parent / ("x" * 108))):
            with self.subTest(path=path[:20]), self.assertRaises(ConfigurationError):
                EdgeConfig.from_environment({**self.values, "HYDROBOX_EDGE_LOCAL_READ_SOCKET": path,
                                            "HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS": "1000"})

    def test_ipc_is_separate_from_private_state_and_external_database_directory(self):
        for socket in (Path(self.values["HYDROBOX_EDGE_STATE_DIR"]) / "read.sock",
                       Path(self.root) / "private-db" / "read.sock"):
            with self.assertRaises(ConfigurationError):
                EdgeConfig.from_environment({**self.values,
                    "HYDROBOX_EDGE_DATABASE_PATH": str(Path(self.root) / "private-db" / "edge.sqlite3"),
                    "HYDROBOX_EDGE_LOCAL_READ_SOCKET": str(socket), "HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS": "1000"})

    def test_direct_configuration_rejects_bool_uid_or_empty_allowlist(self):
        for uids in (frozenset(), frozenset({True}), frozenset({-1}), {1000}):
            with self.assertRaises(ConfigurationError):
                LocalReadConfig(self.socket, uids)
