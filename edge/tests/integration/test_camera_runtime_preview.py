"""Composed Core + camera UID + Qt/PyAV; no real camera, network or controller."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import unittest
from unittest.mock import Mock, patch

from hydrobox_edge.bootstrap import bootstrap_resources

from tests.integration.test_local_camera_runtime import LocalCameraRuntimeFixture
from tests.integration.test_unix_local_camera_auth import CAMERA_UID
from tests.unit.test_local_recovery import PASSWORD


AVAILABLE = (sys.platform == 'linux' and hasattr(os, 'geteuid') and os.geteuid() == 0
             and importlib.util.find_spec('av') is not None and importlib.util.find_spec('PyQt5') is not None)


@unittest.skipUnless(AVAILABLE, 'disposable Linux roles and optional Qt/PyAV required')
class ComposedCameraPreviewTests(LocalCameraRuntimeFixture, unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.roots = []
        from PyQt5.QtWidgets import QApplication
        quitter = patch.object(QApplication, 'quit')
        quitter.start()
        self.addCleanup(quitter.stop)

    async def asyncTearDown(self):
        from PyQt5.QtCore import QCoreApplication, QEvent
        try:
            for root in self.roots:
                root.request_exit()
                await self.until(lambda: root.closed)
                root.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.app.processEvents()
        finally:
            await super().asyncTearDown()

    async def until(self, predicate, timeout=4):
        async def wait():
            while not predicate():
                self.app.processEvents()
                await asyncio.sleep(.005)
        await asyncio.wait_for(wait(), timeout)

    async def start_camera(self, *, offline=False, gst=False, hold_gst=False, local_profile=False, nv12=False):
        root = Path(self.directory.name)
        media_dir = root/'camera'
        media_dir.mkdir(mode=0o750)
        os.chown(media_dir, CAMERA_UID, 0)
        media_path = media_dir/'media.sock'
        source = root/'source'
        source.mkdir()
        edge = Path(__file__).resolve().parents[2]
        shutil.copytree(edge/'src'/'hydrobox_edge', source/'hydrobox_edge',
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        fixture = source/'frames.json'
        fixture.write_bytes((edge.parent/'tests'/'fixtures'/'camera_local_h264.json').read_bytes())
        await self.start()
        process = await asyncio.create_subprocess_exec(sys.executable, '-B',
            str(edge/'tests'/'fixtures'/'local_camera_runtime_process.py'), str(CAMERA_UID),
            str(self.config.local_camera_auth.socket_path), str(media_path), str(fixture),
            *(['offline'] if offline else []),
            *(['gst'] if gst else []),
            *(['hold-gst'] if hold_gst else []),
            *(['local-profile'] if local_profile else []),
            *(['nv12'] if nv12 else []),
            env={**os.environ, 'PYTHONPATH': os.pathsep.join(filter(None,
                (str(source), os.environ.get('PYTHONPATH', ''))))}, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        self.processes.append(process)
        ready = await asyncio.wait_for(process.stdout.readline(), 3)
        if ready != b'READY\n':
            diagnostic = (await process.stderr.read()).decode('utf-8', 'replace')
            self.fail('synthetic composed camera failed: '+diagnostic)
        self.camera_process, self.media_path = process, media_path

    async def camera_status(self):
        self.camera_process.stdin.write(b'{"op":"status"}\n')
        await self.camera_process.stdin.drain()
        return json.loads(await asyncio.wait_for(self.camera_process.stdout.readline(), 2))

    async def open_local_entry(self, *, wait_for_camera=True, policies=False):
        from config.local_read import LocalReadConfig
        from views.api_application import APIAuthenticationWindow
        self.api_factory = Mock(side_effect=AssertionError('offline access must not construct an API session'))
        root = APIAuthenticationWindow(None, local_config=LocalReadConfig(
            str(self.config.local_read.socket_path), 0, str(self.media_path), CAMERA_UID,
            policies_enabled=policies),
            session_factory=self.api_factory)
        self.roots.append(root)
        root.show()
        await self.until(lambda: root.phase == 'local_available')
        root.open_local_recovery()
        root.local_dialog.password.setText(PASSWORD)
        root.local_dialog.submit.click()
        if wait_for_camera:
            await self.until(lambda: root.local_dialog._camera_pixmap is not None)
        return root

    async def emit_water_level(self, value, batch):
        link = self.assembly.physical_link
        await link.transport._emit('TELEMETRY', {'boot_id': link.session.boot_id,
            'edge_session': link.session.edge_session, 'batch_seq': str(batch), 'batch_size': '6',
            'index': '0', 'sensor_key': 'water_level', 'unit': 'cm', 'status': 'ok',
            'value': str(value), 'uptime_ms': str(100+batch)})

    async def test_closing_desktop_retires_only_local_viewer_and_preserves_composed_crop_and_remote_camera(self):
        from PyQt5.QtCore import QCoreApplication, QEvent
        from PyQt5.QtWidgets import QApplication
        from config.local_read import LocalReadConfig
        from controllers.local_read_controller import LocalReadController
        from views.local_read_dialog import LocalReadDialog

        await self.start_camera()
        process, media_path = self.camera_process, self.media_path
        app = QApplication.instance() or QApplication([])
        controller = LocalReadController(LocalReadConfig(str(self.config.local_read.socket_path), 0,
                                                        str(media_path), CAMERA_UID))
        dialog = LocalReadDialog(controller)

        async def until(predicate, timeout=4):
            async def wait():
                while not predicate():
                    app.processEvents()
                    await asyncio.sleep(.005)
            await asyncio.wait_for(wait(), timeout)

        async def status():
            return await self.camera_status()

        try:
            dialog.show()
            dialog.password.setText(PASSWORD)
            dialog.submit.click()
            await until(lambda: dialog._camera_pixmap is not None)
            before = await status()
            self.assertEqual(before['local'], 1)
            self.assertGreater(before['published'], 0)
            self.assertEqual(before['capture_opens'], 1)
            other = await self.client()
            dialog.reject()
            self.assertIsNone(dialog._camera_pixmap)
            await until(lambda: not controller.busy)
            async def remote_continues():
                while True:
                    current = await status()
                    if current['local'] == 0 and current['published'] > before['published']:
                        return current
                    await asyncio.sleep(.01)
            after = await asyncio.wait_for(remote_continues(), 2)
            self.assertEqual(after['capture_opens'], before['capture_opens'])
            self.assertEqual(after['publisher_opens'], before['publisher_opens'])
            self.assertEqual((after['capture_closes'], after['publisher_closes']),
                             (before['capture_closes'], before['publisher_closes']))
            self.assertIsNone(process.returncode)
            self.assertIsNotNone(await asyncio.to_thread(other.snapshot))
            self.assertTrue(self.assembly.physical_link.ready)
            self.assertFalse(self.stop.is_set())
            self.assertEqual(list(self.resources.store.pending_commands(10)), [])
        finally:
            dialog.reject()
            await until(lambda: not controller.busy)
            dialog.deleteLater()
            controller.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            app.processEvents()

    async def test_v4_home_navigates_policies_and_resumes_native_video_without_api_or_new_login(self):
        from views.home_view import HomeView
        await self.start_camera(offline=True)
        root = await self.open_local_entry(policies=True)
        home, controller = root.local_dialog.local_home, root.local_controller
        self.assertIsInstance(home, HomeView)
        self.assertIsNone(home._api_ports)
        self.assertEqual((root.local_dialog._camera_pixmap.width(), root.local_dialog._camera_pixmap.height()), (1280, 720))
        await self.emit_water_level(0, 1)
        await self.until(lambda: home.summary_widget.cards['water_level'][0].text() == '0 cm')
        logins = self.hasher.calls
        for button, collection in ((home.btn_automation, 'automations'), (home.btn_smart_rules, 'smart_rules')):
            button.click()
            await self.until(lambda: collection in controller.policy_pages and not controller.operation_busy)
            self.assertIsNone(controller.policy_pages[collection].revision)
            self.assertEqual(controller.policy_pages[collection].items, ())
        home.btn_home.click()
        await self.until(lambda: root.local_dialog._camera_pixmap is not None)
        self.assertEqual(self.hasher.calls, logins)
        self.assertIsNone(root.session)
        self.api_factory.assert_not_called()
        self.assertEqual(list(self.resources.store.pending_commands(10)), [])
        root.request_exit()
        await self.until(lambda: root.closed)
        self.assertFalse(self.running.done())
        self.assertIsNone(self.camera_process.returncode)

    async def test_fresh_offline_main_reads_new_zero_measurement_and_video_without_any_api_identity(self):
        await self.start_camera(offline=True)
        root = await self.open_local_entry()
        controller = root.local_controller
        await self.emit_water_level(0, 1)
        await self.until(lambda: controller.snapshot is not None and any(
            item.sensor_key == 'water_level' and item.is_live and item.value == 0
            for item in controller.snapshot.sensors))
        self.api_factory.assert_not_called()
        self.assertIsNone(root.session)
        status = await self.camera_status()
        self.assertEqual(status['local'], 1)
        self.assertGreater(status['remote_polls'], 0)
        self.assertEqual((status['publisher_opens'], status['published']), (0, 0))
        self.assertIsNotNone(root.local_dialog._camera_pixmap)
        self.assertEqual(list(self.resources.store.pending_commands(10)), [])
        self.assertTrue(list(self.resources.store.pending_outbox(10)))  # offline telemetry retained
        root.request_exit()
        self.assertIsNone(root.local_dialog._camera_pixmap)
        await self.until(lambda: root.closed)
        self.assertTrue(self.assembly.physical_link.ready)
        self.assertIsNone(self.camera_process.returncode)

    @unittest.skipUnless(os.environ.get('HYDROBOX_GST_TEST_NATIVE') == '1',
                         'explicit synthetic native GStreamer fixture required')
    async def test_live_gstreamer_encoder_reaches_offline_main_and_stops_only_its_viewer(self):
        await self.check_live_gstreamer_preview(nv12=False)

    @unittest.skipUnless(os.environ.get('HYDROBOX_GST_TEST_NATIVE') == '1', 'explicit synthetic native GStreamer fixture required')
    async def test_nv12_local_profile_reaches_offline_main_and_stops_only_its_viewer(self):
        await self.check_live_gstreamer_preview(nv12=True)

    async def check_live_gstreamer_preview(self, *, nv12):
        await self.start_camera(offline=True, gst=True, hold_gst=True, local_profile=True, nv12=nv12)
        root = await self.open_local_entry(wait_for_camera=False)
        dialog = root.local_dialog
        await self.until(lambda: root.local_controller.snapshot is not None)
        await self.emit_water_level(0, 1)
        await self.until(lambda: any(item.sensor_key == 'water_level' and item.is_live and item.value == 0
                                    for item in root.local_controller.snapshot.sensors))
        async def loader_started():
            while True:
                status = await self.camera_status()
                if status['native_loading']:
                    return status
                await asyncio.sleep(.01)
        blocked = await asyncio.wait_for(loader_started(), 2)
        self.assertTrue(blocked['native_loading'])
        self.assertEqual(blocked['native_pipelines'], 0)
        self.assertIsNone(dialog._camera_pixmap)
        self.camera_process.stdin.write(b'{"op":"release-gst"}\n')
        await self.camera_process.stdin.drain()
        await asyncio.wait_for(self.camera_process.stdout.readline(), 2)
        # Separate cold GI/pipeline startup from the unchanged <=1s permission
        # expiry tests. Production get_state alone allows five seconds.
        await self.until(lambda: dialog._camera_pixmap is not None, timeout=10)
        before = await self.camera_status()
        self.assertEqual(before['capture_format'], 'nv12' if nv12 else 'mjpeg')
        self.assertEqual(before['native_pipelines'], 1)
        self.assertEqual(before['capture_opens'], 1)
        self.assertEqual((before['publisher_opens'], before['published']), (0, 0))
        self.assertEqual((dialog._camera_pixmap.width(), dialog._camera_pixmap.height()), (1280, 720))
        first_key = dialog._camera_pixmap.cacheKey()
        await self.until(lambda: dialog._camera_pixmap is not None and
                         dialog._camera_pixmap.cacheKey() != first_key)
        self.api_factory.assert_not_called()
        root.request_exit()
        self.assertIsNone(dialog._camera_pixmap)
        await self.until(lambda: root.closed)
        async def viewer_retired():
            while True:
                status = await self.camera_status()
                if status['local'] == 0:
                    return status
                await asyncio.sleep(.01)
        after = await asyncio.wait_for(viewer_retired(), 2)
        self.assertEqual(after['native_pipelines'], 1)
        self.assertEqual(after['capture_opens'], 1)
        self.assertTrue(self.assembly.physical_link.ready)
        self.assertIsNone(self.camera_process.returncode)
        self.assertEqual(list(self.resources.store.pending_commands(10)), [])

    async def test_core_restart_keeps_credential_but_never_revives_old_session_or_replays_password(self):
        await self.start_camera()
        root = await self.open_local_entry()
        controller, dialog = root.local_controller, root.local_dialog
        await self.emit_water_level(0, 1)
        await self.until(lambda: controller.snapshot is not None and any(
            item.sensor_key == 'water_level' and item.is_live for item in controller.snapshot.sensors))
        stored_credential = self.resources.store.recovery_state()[0]
        logins = self.hasher.calls
        before = await self.camera_status()
        self.stop.set()
        await self.running
        await self.until(lambda: controller.phase == 'error' and not controller.busy)
        self.assertIsNone(dialog._camera_pixmap)
        self.assertEqual(dialog.password.text(), '')
        self.resources = bootstrap_resources(self.config)
        self.assertEqual(self.resources.store.recovery_state()[0], stored_credential)
        self.assertIsNotNone(self.resources.store.latest_telemetry('water_level'))
        self.stop = asyncio.Event()
        await self.start()
        self.assertEqual(len(self.assembly.local_read._access._sessions), 0)
        self.assertEqual(len(self.assembly.local_read._camera_authority._slots), 0)
        self.assertEqual(controller.phase, 'error')
        self.assertEqual(self.hasher.calls, logins)
        self.assertIsNone(dialog._camera_pixmap)
        # The credential persists; only an explicit new login may create a new session.
        dialog.password.setText(PASSWORD)
        dialog.submit.click()
        await self.until(lambda: controller.snapshot is not None and dialog._camera_pixmap is not None)
        self.assertEqual(self.hasher.calls, logins+1)
        self.assertFalse(any(item.is_live for item in controller.snapshot.sensors))
        await self.emit_water_level(7.5, 2)
        await self.until(lambda: any(item.sensor_key == 'water_level' and item.is_live and item.value == 7.5
                                     for item in controller.snapshot.sensors))
        after = await self.camera_status()
        self.assertGreater(after['published'], before['published'])
        self.assertEqual(after['capture_opens'], before['capture_opens'])
        self.assertEqual(after['capture_closes'], before['capture_closes'])
        self.api_factory.assert_not_called()
        self.assertEqual(list(self.resources.store.pending_commands(10)), [])
