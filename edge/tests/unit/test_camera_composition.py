"""Camera lifecycle composition, explicit fake ports, no devices or network."""
import asyncio
from dataclasses import replace
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, Mock, patch

from hydrobox_edge.adapters.simulation.clock import FakeClock
from hydrobox_edge.camera.composition import CameraAssembly
from hydrobox_edge.camera.config import CameraConfig, LocalPreviewConfig
from hydrobox_edge.camera.domain import CameraConfigurationError
from hydrobox_edge.camera.local_auth_client import LocalCameraAuthError
from hydrobox_edge.camera.simulation import FakeControlPlane, FakeCaptureDevice, FakeMediaPublisher
from hydrobox_edge.camera_main import main
from tests.unit.test_camera_runtime import NOW


BOOT = '11111111-1111-4111-8111-111111111111'


def settings(local=True):
    root = Path(Path.cwd().anchor)
    config = CameraConfig.from_environment({'HYDROBOX_CAMERA_ENABLED': 'true',
        'HYDROBOX_CAMERA_ADAPTER': 'fake', 'HYDROBOX_CAMERA_SITE_ID': 'site_test',
        'HYDROBOX_CAMERA_DEVICE_ID': 'edge_test', 'HYDROBOX_CAMERA_ENVIRONMENT': 'test'})
    return replace(config, local_preview=LocalPreviewConfig(root/'media'/'preview.sock', frozenset({1000}),
                   root/'auth'/'auth.sock', 1001)) if local else config


class CameraPreviewConfigTests(unittest.TestCase):
    def test_native_api_is_explicit_https_and_requires_local_preview_without_enabling_remote_media(self):
        config = replace(settings(), adapter='local', local_api_base_url='https://api.example.invalid/api/v1')
        self.assertIsNone(config.api_base_url)
        self.assertIsNone(config.api_credential_file)
        for changes in ({'local_preview': None}, {'enabled': False}, {'adapter': 'fake'},
                        {'local_api_base_url': 'http://api.example.invalid/api/v1'},
                        {'local_api_ca_file': Path('relative-ca')},
                        {'local_api_base_url': None, 'local_api_ca_file': Path(Path.cwd().anchor)/'ca.pem'}):
            with self.subTest(changes=changes), self.assertRaises(CameraConfigurationError):
                replace(config, **changes)

    def test_explicit_endpoints_and_allowlist_are_pure_and_disabled_by_default(self):
        root = Path(Path.cwd().anchor)
        values = {'HYDROBOX_CAMERA_ENABLED': 'true', 'HYDROBOX_CAMERA_ADAPTER': 'fake',
                  'HYDROBOX_CAMERA_SITE_ID': 'site_test', 'HYDROBOX_CAMERA_DEVICE_ID': 'edge_test',
                  'HYDROBOX_CAMERA_LOCAL_PREVIEW_SOCKET': str(root/'media'/'preview.sock'),
                  'HYDROBOX_CAMERA_LOCAL_VIEWER_UIDS': '1000',
                  'HYDROBOX_CAMERA_LOCAL_AUTH_SOCKET': str(root/'auth'/'auth.sock'),
                  'HYDROBOX_CAMERA_LOCAL_AUTH_SERVER_UID': '1001'}
        with patch.object(Path, 'read_text', side_effect=AssertionError('config must be pure')), \
                patch.object(Path, 'mkdir', side_effect=AssertionError('no provisioning')):
            self.assertIsNone(CameraConfig.from_environment({}).local_preview)
            self.assertEqual(CameraConfig.from_environment(values).local_preview, settings().local_preview)
        for field in ('HYDROBOX_CAMERA_LOCAL_PREVIEW_SOCKET', 'HYDROBOX_CAMERA_LOCAL_VIEWER_UIDS',
                      'HYDROBOX_CAMERA_LOCAL_AUTH_SOCKET', 'HYDROBOX_CAMERA_LOCAL_AUTH_SERVER_UID'):
            with self.subTest(field=field), self.assertRaises(CameraConfigurationError):
                CameraConfig.from_environment({**values, field: ''})
        for field, value in (('HYDROBOX_CAMERA_ENABLED', 'false'), ('HYDROBOX_CAMERA_SITE_ID', 'Invalid Site'),
                             ('HYDROBOX_CAMERA_LOCAL_VIEWER_UIDS', '1,1'), ('HYDROBOX_CAMERA_LOCAL_VIEWER_UIDS', '01'),
                             ('HYDROBOX_CAMERA_LOCAL_VIEWER_UIDS', '1,2,3,4,5'),
                             ('HYDROBOX_CAMERA_LOCAL_AUTH_SERVER_UID', '-1')):
            with self.subTest(field=field, value=value), self.assertRaises(CameraConfigurationError):
                CameraConfig.from_environment({**values, field: value})

    def test_invalid_nested_or_overlong_paths_and_bool_uid_are_rejected(self):
        good = settings().local_preview
        for changes in ({'socket_path': Path('relative')}, {'auth_server_uid': True}, {'viewer_uids': frozenset({True})},
                        {'socket_path': good.auth_socket_path}, {'socket_path': good.auth_socket_path.parent/'nested'/'p.sock'},
                        {'socket_path': good.socket_path.parent/('a'*108)}, {'auth_server_uid': 2**31}):
            with self.subTest(changes=changes), self.assertRaises(CameraConfigurationError):
                replace(good, **changes)

    def test_check_and_self_test_do_not_construct_boot_transport_or_capture(self):
        with patch.dict('os.environ', {}, clear=True), patch('builtins.print'), \
                patch('hydrobox_edge.camera.composition.CameraRuntime') as runtime, \
                patch('hydrobox_edge.camera.composition.UnixLocalMediaServer') as media:
            self.assertEqual(main(['--check-config']), 0)
            self.assertEqual(main(['--self-test']), 0)
            runtime.assert_not_called()
            media.assert_not_called()


class CameraCompositionTests(unittest.IsolatedAsyncioTestCase):
    async def test_optional_api_verifier_is_owned_by_existing_media_and_tls_failure_keeps_recovery(self):
        for failure in (False, True):
            with self.subTest(tls_failure=failure):
                media = Mock(start=AsyncMock(), close=AsyncMock())
                runtime = Mock(run=AsyncMock(), close=AsyncMock())
                verifier = Mock(start=AsyncMock(side_effect=LocalCameraAuthError('unavailable') if failure else None),
                                close=AsyncMock())
                config = replace(settings(), adapter='local', local_api_base_url='https://api.example.invalid/api/v1')
                with patch('hydrobox_edge.camera.composition.UnixLocalMediaServer', return_value=media) as factory, \
                        patch('hydrobox_edge.camera.composition.UnixLocalCameraAuthClient', return_value=AsyncMock()), \
                        patch('hydrobox_edge.camera.composition.HttpsLocalCameraVerifier', return_value=verifier), \
                        patch('hydrobox_edge.camera.composition.CameraRuntime', return_value=runtime) as runtime_factory:
                    assembly = self.assembly(config, boot_loader=lambda: BOOT)
                    await assembly.run(asyncio.Event())
                    verifier.start.assert_awaited_once()
                    media.start.assert_awaited_once()
                    if failure:
                        self.assertNotIn('api_authority', factory.call_args.kwargs)
                        verifier.close.assert_awaited_once()
                    else:
                        self.assertIs(factory.call_args.kwargs['api_authority'], assembly._api_auth)
                    self.assertIs(runtime_factory.call_args.kwargs['capture'], self.capture)

    def assembly(self, config=None, **kwargs):
        self.capture, self.publisher = FakeCaptureDevice(), FakeMediaPublisher()
        return CameraAssembly(config or settings(), control_plane=FakeControlPlane(), capture=self.capture,
                              publisher=self.publisher, clock=FakeClock(NOW), **kwargs)

    async def test_constructor_and_disabled_run_have_no_io_or_capture(self):
        with patch('hydrobox_edge.camera.composition.UnixLocalMediaServer') as media, \
                patch('hydrobox_edge.camera.composition.UnixLocalCameraAuthClient') as auth:
            boot = Mock(side_effect=AssertionError('no boot reads'))
            assembly = self.assembly(CameraConfig.from_environment({}), boot_loader=boot)
            media.assert_not_called()
            await assembly.run(asyncio.Event())
            auth.assert_not_called()
            boot.assert_not_called()
            self.assertEqual(self.capture.open_calls, 0)
            self.assertEqual(self.publisher.open_calls, 0)
            self.assertIsNone(assembly.runtime)
            with self.assertRaises(RuntimeError):
                await assembly.run(asyncio.Event())

    async def test_no_local_config_needs_no_boot_or_listener(self):
        stop = asyncio.Event()
        runtime = Mock()
        runtime.run = AsyncMock(side_effect=lambda _: stop.set())
        runtime.close = AsyncMock()
        with patch('hydrobox_edge.camera.composition.CameraRuntime', return_value=runtime) as factory:
            assembly = self.assembly(settings(False), boot_loader=Mock(side_effect=AssertionError('no boot read')))
            await assembly.run(stop)
            self.assertIsNone(factory.call_args.kwargs['local_preview'])
            runtime.close.assert_awaited_once()

    async def test_existing_capture_runtime_and_media_share_scope_and_lifecycle(self):
        media, auth, runtime = Mock(), AsyncMock(), Mock()
        media.start, media.close = AsyncMock(), AsyncMock()
        runtime.run, runtime.close = AsyncMock(), AsyncMock()
        with patch('hydrobox_edge.camera.composition.UnixLocalMediaServer', return_value=media) as media_factory, \
                patch('hydrobox_edge.camera.composition.UnixLocalCameraAuthClient', return_value=auth) as auth_factory, \
                patch('hydrobox_edge.camera.composition.CameraRuntime', return_value=runtime) as runtime_factory:
            assembly = self.assembly(boot_loader=lambda: BOOT)
            await assembly.run(asyncio.Event())
            self.assertIs(runtime_factory.call_args.kwargs['capture'], self.capture)
            self.assertIs(runtime_factory.call_args.kwargs['publisher'], self.publisher)
            self.assertIs(runtime_factory.call_args.kwargs['local_preview'], media)
            self.assertIs(media_factory.call_args.kwargs['auth_client'], auth)
            self.assertEqual(media_factory.call_args.kwargs['boot_id'], BOOT)
            self.assertEqual(auth_factory.call_args.kwargs['site_key'], 'site_test')
            media.start.assert_awaited_once()
            media.close.assert_awaited_once()
            runtime.close.assert_awaited_once()

    async def test_local_start_failure_closes_its_owner_and_preserves_remote_runtime(self):
        media = Mock()
        media.start, media.close = AsyncMock(side_effect=OSError('private path')), AsyncMock()
        runtime = Mock(run=AsyncMock(), close=AsyncMock())
        with patch('hydrobox_edge.camera.composition.UnixLocalMediaServer', return_value=media), \
                patch('hydrobox_edge.camera.composition.UnixLocalCameraAuthClient', return_value=AsyncMock()), \
                patch('hydrobox_edge.camera.composition.CameraRuntime', return_value=runtime) as factory:
            assembly = self.assembly(boot_loader=lambda: BOOT)
            with self.assertLogs('hydrobox_edge.camera.local', level='WARNING') as logs:
                await assembly.run(asyncio.Event())
            self.assertNotIn('private path', str(logs.output))
            self.assertEqual(assembly.local_error_code, 'LOCAL_PREVIEW_UNAVAILABLE')
            self.assertIsNone(factory.call_args.kwargs['local_preview'])
            runtime.run.assert_awaited_once()
            media.close.assert_awaited_once()

    async def test_boot_failure_closes_auth_without_opening_media_or_capture_on_qt(self):
        auth, runtime = AsyncMock(), Mock(run=AsyncMock(), close=AsyncMock())
        with patch('hydrobox_edge.camera.composition.UnixLocalCameraAuthClient', return_value=auth), \
                patch('hydrobox_edge.camera.composition.UnixLocalMediaServer') as media, \
                patch('hydrobox_edge.camera.composition.CameraRuntime', return_value=runtime):
            assembly = self.assembly(boot_loader=Mock(side_effect=OSError('boot path')))
            with self.assertLogs('hydrobox_edge.camera.local', level='WARNING'):
                await assembly.run(asyncio.Event())
            auth.close.assert_awaited_once()
            media.assert_not_called()
            self.assertEqual(self.capture.open_calls, 0)

    async def test_cancelled_local_start_drains_before_leaving(self):
        started = asyncio.Event()
        media = Mock(close=AsyncMock())
        async def held_start():
            started.set()
            await asyncio.Event().wait()
        media.start = AsyncMock(side_effect=held_start)
        with patch('hydrobox_edge.camera.composition.UnixLocalMediaServer', return_value=media), \
                patch('hydrobox_edge.camera.composition.UnixLocalCameraAuthClient', return_value=AsyncMock()):
            assembly = self.assembly(boot_loader=lambda: BOOT)
            running = asyncio.create_task(assembly.run(asyncio.Event()))
            await asyncio.wait_for(started.wait(), 1)
            running.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await running
            media.close.assert_awaited_once()
            self.assertIsNone(assembly.runtime)

    async def test_repeated_cancel_retains_cleanup_owner_until_drained(self):
        cleaning, release = asyncio.Event(), asyncio.Event()
        media = Mock(start=AsyncMock())
        async def held_close():
            cleaning.set()
            await release.wait()
        media.close = AsyncMock(side_effect=held_close)
        runtime = Mock(run=AsyncMock(), close=AsyncMock())
        with patch('hydrobox_edge.camera.composition.UnixLocalMediaServer', return_value=media), \
                patch('hydrobox_edge.camera.composition.UnixLocalCameraAuthClient', return_value=AsyncMock()), \
                patch('hydrobox_edge.camera.composition.CameraRuntime', return_value=runtime):
            assembly = self.assembly(boot_loader=lambda: BOOT)
            running = asyncio.create_task(assembly.run(asyncio.Event()))
            try:
                await asyncio.wait_for(cleaning.wait(), 1)
                running.cancel()
                await asyncio.sleep(0)
                running.cancel()
                self.assertFalse(running.done())
                release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await running
                media.close.assert_awaited_once()
            finally:
                release.set()
                await asyncio.gather(running, return_exceptions=True)

    async def test_runtime_cleanup_error_still_drains_media_and_propagates(self):
        media = Mock(start=AsyncMock(), close=AsyncMock())
        runtime = Mock(run=AsyncMock(), close=AsyncMock(side_effect=RuntimeError('cleanup failed')))
        with patch('hydrobox_edge.camera.composition.UnixLocalMediaServer', return_value=media), \
                patch('hydrobox_edge.camera.composition.UnixLocalCameraAuthClient', return_value=AsyncMock()), \
                patch('hydrobox_edge.camera.composition.CameraRuntime', return_value=runtime):
            assembly = self.assembly(boot_loader=lambda: BOOT)
            with self.assertRaises(RuntimeError):
                await assembly.run(asyncio.Event())
            media.close.assert_awaited_once()

    async def test_stop_during_media_start_does_not_open_capture_or_remote_runtime(self):
        stop = asyncio.Event()
        media = Mock(close=AsyncMock(), start=AsyncMock(side_effect=lambda: stop.set()))
        with patch('hydrobox_edge.camera.composition.UnixLocalMediaServer', return_value=media), \
                patch('hydrobox_edge.camera.composition.UnixLocalCameraAuthClient', return_value=AsyncMock()), \
                patch('hydrobox_edge.camera.composition.CameraRuntime') as runtime:
            assembly = self.assembly(boot_loader=lambda: BOOT)
            await assembly.run(stop)
            runtime.assert_not_called()
            media.close.assert_awaited_once()
