from pathlib import Path
import unittest
from unittest.mock import patch

from hydrobox_edge.config import EdgeConfig, LocalCameraAuthConfig
from hydrobox_edge.domain.errors import ConfigurationError


class LocalCameraConfigTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(Path.cwd().anchor)
        self.values = {'HYDROBOX_EDGE_SITE_ID': 'site_test', 'HYDROBOX_EDGE_DEVICE_ID': 'edge_test',
                      'HYDROBOX_EDGE_STATE_DIR': str(self.root/'private-state'),
                      'HYDROBOX_EDGE_LOCAL_READ_SOCKET': str(self.root/'reader'/'read.sock'),
                      'HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS': '0,1000'}
        self.camera = {'HYDROBOX_EDGE_LOCAL_CAMERA_AUTH_SOCKET': str(self.root/'camera-auth'/'auth.sock'),
                       'HYDROBOX_EDGE_LOCAL_CAMERA_SERVICE_UID': '10001'}

    def test_opt_in_pair_is_pure_and_default_keeps_camera_disabled(self):
        with patch.object(Path, 'lstat', side_effect=AssertionError('no filesystem probe')), \
                patch.object(Path, 'mkdir', side_effect=AssertionError('no provisioning')):
            self.assertIsNone(EdgeConfig.from_environment(self.values).local_camera_auth)
            config = EdgeConfig.from_environment({**self.values, **self.camera})
            self.assertEqual(config.local_camera_auth, LocalCameraAuthConfig(self.root/'camera-auth'/'auth.sock', 10001))

    def test_partial_noncanonical_or_out_of_range_service_uid_rejects(self):
        for uid in ('', '01', '-1', 'true', '1,2', '2147483648'):
            with self.subTest(uid=uid), self.assertRaises(ConfigurationError):
                EdgeConfig.from_environment({**self.values, **self.camera, 'HYDROBOX_EDGE_LOCAL_CAMERA_SERVICE_UID': uid})
        with self.assertRaises(ConfigurationError):
            EdgeConfig.from_environment({**self.values, 'HYDROBOX_EDGE_LOCAL_CAMERA_SERVICE_UID': '10001'})
        for uid in (True, -1, 2**31):
            with self.subTest(uid=uid), self.assertRaises(ConfigurationError):
                LocalCameraAuthConfig(self.root/'auth.sock', uid)

    def test_camera_requires_readers_and_distinct_service_role(self):
        for changes in ({'HYDROBOX_EDGE_LOCAL_READ_SOCKET': '', 'HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS': ''},
                        {'HYDROBOX_EDGE_LOCAL_CAMERA_SERVICE_UID': '0'},
                        {'HYDROBOX_EDGE_LOCAL_CAMERA_SERVICE_UID': '1000'}):
            with self.subTest(changes=changes), self.assertRaises(ConfigurationError):
                EdgeConfig.from_environment({**self.values, **self.camera, **changes})

    def test_camera_directory_is_separate_from_state_database_readers_and_admin(self):
        for directory in (self.root/'private-state', self.root/'private-db', self.root/'reader',
                          self.root/'reader'/'nested', self.root/'administrator', self.root):
            with self.subTest(directory=directory), self.assertRaises(ConfigurationError):
                EdgeConfig.from_environment({**self.values, **self.camera,
                    'HYDROBOX_EDGE_DATABASE_PATH': str(self.root/'private-db'/'edge.sqlite3'),
                    'HYDROBOX_EDGE_LOCAL_ADMIN_SOCKET': str(self.root/'administrator'/'admin.sock'),
                    'HYDROBOX_EDGE_LOCAL_CAMERA_AUTH_SOCKET': str(directory/'auth.sock')})

    def test_camera_path_requires_bounded_absolute_filesystem_endpoint(self):
        for value in ('relative', '\0abstract', str(self.root/'camera-auth'/'..'/'auth.sock'),
                      str(self.root/('x'*108))):
            with self.subTest(value=value[:30]), self.assertRaises(ConfigurationError):
                EdgeConfig.from_environment({**self.values, **self.camera,
                    'HYDROBOX_EDGE_LOCAL_CAMERA_AUTH_SOCKET': value})
