"""Local physical selection is explicit; these fixtures never open a device."""
import asyncio
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, Mock, patch

from hydrobox_edge.camera.config import CameraConfig
from hydrobox_edge.camera.composition import CameraAssembly
from hydrobox_edge.adapters.unix_local_read import LocalIPCError
from hydrobox_edge.camera.domain import CameraConfigurationError, CameraDemand, PermanentCameraError
from hydrobox_edge.camera.local_runtime import (
    DisabledRemoteDemand, DisabledRemotePublisher, local_camera_assembly, run_local_camera,
)
from hydrobox_edge.camera_main import main


def values():
    root = Path(Path.cwd().anchor)
    return {'HYDROBOX_CAMERA_ENABLED': 'true', 'HYDROBOX_CAMERA_ENVIRONMENT': 'test',
        'HYDROBOX_CAMERA_ADAPTER': 'local', 'HYDROBOX_CAMERA_SITE_ID': 'site_test',
        'HYDROBOX_CAMERA_DEVICE_ID': 'edge_test',
        'HYDROBOX_CAMERA_CAPTURE_DEVICE': '/dev/v4l/by-id/test-camera-video-index0',
        'HYDROBOX_CAMERA_LOCAL_PREVIEW_SOCKET': str(root/'hb-media'/'preview.sock'),
        'HYDROBOX_CAMERA_LOCAL_VIEWER_UIDS': '1000',
        'HYDROBOX_CAMERA_LOCAL_AUTH_SOCKET': str(root/'hb-auth'/'auth.sock'),
        'HYDROBOX_CAMERA_LOCAL_AUTH_SERVER_UID': '10001'}


class CameraLocalProfileTests(unittest.TestCase):
    def test_config_and_check_are_pure_and_do_not_discover_devices(self):
        output = StringIO()
        with patch.dict('os.environ', values(), clear=True), redirect_stdout(output), \
                patch.object(Path, 'read_text', side_effect=AssertionError('no discovery')), \
                patch('hydrobox_edge.camera.local_runtime.GStreamerCapture') as capture:
            config = CameraConfig.from_environment(values())
            self.assertEqual(config.adapter, 'local')
            self.assertEqual(main(['--check-config']), 0)
            self.assertEqual(main(['--self-test']), 0)
            capture.assert_not_called()

    def test_device_remote_settings_and_incomplete_roles_fail_closed(self):
        changes = [{'HYDROBOX_CAMERA_CAPTURE_DEVICE': value} for value in
                   ('', '/dev/video0', 'relative', '/dev/v4l/by-id/../video0', '/tmp/test',
                    '/dev/v4l/by-id/x\0y', '/dev/v4l/by-id/x\\y', '/dev/v4l/by-id/x\ny')]
        changes += [{field: ''} for field in ('HYDROBOX_CAMERA_LOCAL_PREVIEW_SOCKET',
                    'HYDROBOX_CAMERA_LOCAL_VIEWER_UIDS', 'HYDROBOX_CAMERA_LOCAL_AUTH_SOCKET',
                    'HYDROBOX_CAMERA_LOCAL_AUTH_SERVER_UID')]
        changes += [{'HYDROBOX_CAMERA_API_BASE_URL': 'https://unused.example.invalid'},
                    {'HYDROBOX_CAMERA_API_CA_FILE': '/tmp/ca'},
                    {'HYDROBOX_CAMERA_API_CREDENTIAL_FILE': '/tmp/credential'},
                    {'HYDROBOX_CAMERA_ENVIRONMENT': 'production'},
                    {'HYDROBOX_CAMERA_ADAPTER': 'fake'}]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(CameraConfigurationError):
                CameraConfig.from_environment({**values(), **change})

    def test_role_and_platform_rejections_precede_clock_capture_and_media(self):
        config = CameraConfig.from_environment(values())
        with patch('hydrobox_edge.camera.local_runtime.SystemClock') as clock, \
                patch('hydrobox_edge.camera.local_runtime.GStreamerCapture') as capture, \
                patch('hydrobox_edge.camera.local_runtime.CameraAssembly') as assembly:
            for uid in (0, 1000, 10001):
                with self.subTest(uid=uid), patch('sys.platform', 'linux'), \
                        patch('os.geteuid', return_value=uid, create=True), self.assertRaises(CameraConfigurationError):
                    local_camera_assembly(config)
            with patch('sys.platform', 'win32'), self.assertRaises(CameraConfigurationError):
                local_camera_assembly(config)
            clock.assert_not_called()
            capture.assert_not_called()
            assembly.assert_not_called()

    def test_factory_wires_exact_device_and_existing_assembly_without_opening_capture(self):
        config = CameraConfig.from_environment(values())
        with patch('sys.platform', 'linux'), patch('os.geteuid', return_value=10002, create=True), \
                patch('hydrobox_edge.camera.local_runtime.SystemClock') as clock, \
                patch('hydrobox_edge.camera.local_runtime.GStreamerCapture') as capture, \
                patch('hydrobox_edge.camera.local_runtime.CameraAssembly') as assembly:
            self.assertIs(local_camera_assembly(config), assembly.return_value)
            capture.assert_called_once_with(config.capture_device, clock=clock.return_value, capture_format='mjpeg')
            capture.return_value.open.assert_not_called()
            self.assertIs(assembly.call_args.kwargs['capture'], capture.return_value)
            self.assertIsInstance(assembly.call_args.kwargs['publisher'], DisabledRemotePublisher)
            self.assertIsInstance(assembly.call_args.kwargs['control_plane'], DisabledRemoteDemand)


class CameraLocalRunTests(unittest.IsolatedAsyncioTestCase):
    async def test_local_listener_failure_is_fatal_without_opening_capture(self):
        config = CameraConfig.from_environment(values())
        capture, publisher = AsyncMock(), AsyncMock()
        media = Mock(start=AsyncMock(side_effect=LocalIPCError()), close=AsyncMock())
        with patch('hydrobox_edge.camera.composition.UnixLocalCameraAuthClient'), \
                patch('hydrobox_edge.camera.composition.UnixLocalMediaServer', return_value=media):
            assembly = CameraAssembly(config, control_plane=DisabledRemoteDemand(),
                capture=capture, publisher=publisher, clock=Mock(),
                boot_loader=lambda: '11111111-1111-4111-8111-111111111111')
            with self.assertRaises(CameraConfigurationError):
                await assembly.run(asyncio.Event())
        media.close.assert_awaited_once()
        capture.open.assert_not_awaited()
        publisher.open.assert_not_awaited()

    async def test_disabled_remote_never_grants_or_accepts_frames(self):
        self.assertEqual((await DisabledRemoteDemand().current_demand()).active_sessions, 0)
        publisher = DisabledRemotePublisher()
        with self.assertRaises(PermanentCameraError):
            await publisher.open(CameraDemand(0))
        with self.assertRaises(PermanentCameraError):
            await publisher.publish(Mock())
        await publisher.close()

    async def test_existing_owner_receives_the_same_stop_event(self):
        config = CameraConfig.from_environment(values())
        stop = asyncio.Event()
        assembly = Mock(run=AsyncMock())
        with patch('hydrobox_edge.camera.local_runtime.local_camera_assembly', return_value=assembly):
            self.assertEqual(await run_local_camera(config, stop), 0)
        assembly.run.assert_awaited_once_with(stop)

    async def test_cli_dispatches_only_explicit_local_run_and_reports_safe_errors(self):
        def complete(coroutine):
            coroutine.close()
            return 0
        with patch.dict('os.environ', values(), clear=True), \
                patch('hydrobox_edge.camera.local_runtime.run_local_camera', new_callable=AsyncMock) as run, \
                patch('hydrobox_edge.camera_main.asyncio.run', side_effect=complete):
            self.assertEqual(main(['--run-local-preview']), 0)
            self.assertEqual(run.call_args.args[0].capture_device, values()['HYDROBOX_CAMERA_CAPTURE_DEVICE'])
        output = StringIO()
        def fail(coroutine):
            coroutine.close()
            raise PermanentCameraError('private-device-detail')
        with patch.dict('os.environ', values(), clear=True), redirect_stdout(output), \
                patch('hydrobox_edge.camera_main.asyncio.run', side_effect=fail) as runner:
            self.assertEqual(main(['--run-local-preview']), 2)
            runner.assert_called_once()
        self.assertNotIn('private-device-detail', output.getvalue())
