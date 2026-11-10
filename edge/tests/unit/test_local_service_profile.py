"""Deployment admission must reject unsafe profiles before creating local state."""
from contextlib import redirect_stderr
from dataclasses import replace
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch

from hydrobox_edge.__main__ import main, validate_local_recovery_profile
from hydrobox_edge.config import EdgeConfig, LocalCameraAuthConfig
from hydrobox_edge.domain.errors import ConfigurationError


def values(root):
    return {
        'HYDROBOX_EDGE_SITE_ID': 'site_test', 'HYDROBOX_EDGE_DEVICE_ID': 'edge_test',
        'HYDROBOX_EDGE_ENVIRONMENT': 'development',
        'HYDROBOX_EDGE_STATE_DIR': str(root / 'state'),
        'HYDROBOX_EDGE_SERIAL_ADAPTER': 'disabled',
        'HYDROBOX_EDGE_MESSAGE_BUS_ADAPTER': 'disabled',
        'HYDROBOX_EDGE_CENTRAL_API_ADAPTER': 'disabled',
        'HYDROBOX_EDGE_LOCAL_READ_SOCKET': str(root / 'read' / 'read.sock'),
        'HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS': '10002',
        'HYDROBOX_EDGE_LOCAL_ADMIN_SOCKET': str(root / 'admin' / 'admin.sock'),
    }


class LocalServiceAdmissionTests(unittest.TestCase):
    def setUp(self):
        # Pure configuration paths: stay under the Unix 108-byte wire bound on
        # Windows too. These paths are never created or opened by this fixture.
        self.root = Path(Path.cwd().anchor) / 'hb-service-profile'
        self.values = values(self.root)
        self.config = EdgeConfig.from_environment(self.values)
        for target, value in [('sys.platform', 'linux'), ('os.geteuid', lambda: 10001)]:
            guard = patch(target, value, create=True)
            guard.start()
            self.addCleanup(guard.stop)

    def test_profile_validation_has_no_filesystem_or_transport_io(self):
        with patch.object(Path, 'mkdir', side_effect=AssertionError('no state yet')):
            validate_local_recovery_profile(self.config)
        self.assertFalse(self.config.state_dir.exists())

    def test_fake_real_missing_endpoint_and_role_changes_are_rejected(self):
        changes = [
            {'serial_adapter': 'fake'}, {'message_bus_adapter': 'fake'},
            {'central_api_adapter': 'fake'}, {'serial_adapter': 'pyserial'},
            {'message_bus_adapter': 'mqtt'}, {'central_api_adapter': 'https'},
            {'local_read': None}, {'local_admin': None},
            {'local_read': replace(self.config.local_read, allowed_uids=frozenset({10001}))},
            {'local_camera_auth': LocalCameraAuthConfig(self.root/'auth'/'auth.sock', 10001)},
            {'database_path': self.root/'another.sqlite3'},
        ]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ConfigurationError):
                validate_local_recovery_profile(replace(self.config, **change))

    def test_root_and_nonlinux_are_rejected(self):
        with patch('os.geteuid', return_value=0), self.assertRaises(ConfigurationError):
            validate_local_recovery_profile(self.config)
        with patch('sys.platform', 'win32'), self.assertRaises(ConfigurationError):
            validate_local_recovery_profile(self.config)

    def test_existing_camera_auth_is_optional_only_for_a_distinct_service(self):
        validate_local_recovery_profile(replace(self.config,
            local_camera_auth=LocalCameraAuthConfig(self.root/'auth'/'auth.sock', 10003)))

    def test_cli_rejection_precedes_bootstrap_and_does_not_echo_values(self):
        self.values['HYDROBOX_EDGE_SERIAL_ADAPTER'] = 'fake'
        self.values['HYDROBOX_EDGE_SITE_ID'] = 'private-site-value'
        output = StringIO()
        with patch.dict('os.environ', self.values, clear=True), redirect_stderr(output), \
                patch('hydrobox_edge.__main__.bootstrap_resources', side_effect=AssertionError('no bootstrap')):
            self.assertEqual(main(['--run-local-recovery']), 2)
        self.assertNotIn('private-site-value', output.getvalue())
        self.assertFalse(self.config.state_dir.exists())

    def test_cli_uses_existing_runtime_and_production_checks_remain_intact(self):
        def complete(coroutine):
            coroutine.close()
            return 0
        with patch.dict('os.environ', self.values, clear=True), \
                patch('hydrobox_edge.__main__.run_configured', new_callable=AsyncMock, return_value=0) as run, \
                patch('hydrobox_edge.__main__.asyncio.run', side_effect=complete):
            self.assertEqual(main(['--run-local-recovery']), 0)
            self.assertEqual(run.call_args.args[0], self.config)
        with self.assertRaises(ConfigurationError):
            EdgeConfig.from_environment({**self.values, 'HYDROBOX_EDGE_ENVIRONMENT': 'production'})


if __name__ == '__main__':
    unittest.main()
