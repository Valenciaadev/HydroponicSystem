"""Composed Core + camera UID + Qt/PyAV; no real camera, network or controller."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import unittest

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

    async def test_closing_desktop_retires_only_local_viewer_and_preserves_composed_crop_and_remote_camera(self):
        from PyQt5.QtCore import QCoreApplication, QEvent
        from PyQt5.QtWidgets import QApplication
        from config.local_read import LocalReadConfig
        from controllers.local_read_controller import LocalReadController
        from views.local_read_dialog import LocalReadDialog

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
            env={**os.environ, 'PYTHONPATH': str(source)}, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        self.processes.append(process)
        ready = await asyncio.wait_for(process.stdout.readline(), 3)
        if ready != b'READY\n':
            diagnostic = (await process.stderr.read()).decode('utf-8', 'replace')
            self.fail('synthetic composed camera failed: '+diagnostic)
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
            process.stdin.write(b'{"op":"status"}\n')
            await process.stdin.drain()
            return json.loads(await asyncio.wait_for(process.stdout.readline(), 2))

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
