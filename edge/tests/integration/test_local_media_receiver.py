"""Optional native Core→camera UID→Desktop decoder, synthetic video only."""
import asyncio
import importlib.util
import os
import sys
import unittest

from tests.integration.test_local_media_roles import LocalMediaRoleFixture
from tests.integration.test_unix_local_camera_auth import CAMERA_UID
from tests.unit.test_local_recovery import PASSWORD


AVAILABLE = (sys.platform == 'linux' and hasattr(os, 'geteuid') and os.geteuid() == 0
             and importlib.util.find_spec('av') is not None and importlib.util.find_spec('PyQt5') is not None)


@unittest.skipUnless(AVAILABLE, 'optional native decoder and disposable Linux root fixture required')
class LocalMediaReceiverTests(LocalMediaRoleFixture, unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    async def asyncSetUp(self):
        await super().asyncSetUp()
        from services.local_read_client import LocalCameraControlClient
        self.desktop = LocalCameraControlClient(self.human._path, 0)
        self.addCleanup(self.desktop.close)
        await asyncio.to_thread(self.desktop.login, PASSWORD)
        self.receiver = None
        self.addAsyncCleanup(self.close_receiver)

    async def close_receiver(self):
        if self.receiver is not None:
            self.receiver.stop()
            await asyncio.to_thread(self.receiver.wait_stopped)

    async def receive_rgb(self):
        async def wait():
            while True:
                rgb, state = self.receiver.frames.take()
                if rgb is not None:
                    return rgb
                if state == 'unavailable':
                    raise AssertionError('synthetic local playback unavailable')
                await asyncio.sleep(.01)
        return await asyncio.wait_for(wait(), 3)

    async def test_real_human_session_camera_uid_socket_h264_decoder_and_independent_rgb_expiry(self):
        from services.camera_local_receiver import LocalCameraReceiver
        ticket = await asyncio.to_thread(self.desktop.camera_ticket)
        self.receiver = LocalCameraReceiver(ticket, self.media_path, CAMERA_UID)
        self.receiver.start()
        await self.ready(1)
        await self.command('emit', index=0, sequence=0)
        rgb = await self.receive_rgb()
        self.assertEqual((rgb.width, rgb.height), (1280, 720))
        async def expired():
            while self.receiver.frames.state != 'expired':
                await asyncio.sleep(.01)
        await asyncio.wait_for(expired(), 1.5)
        self.assertEqual(self.receiver.frames.take(), (None, 'expired'))
        self.assertTrue(self.receiver.alive)  # expiry needs no new frame/decoder progress
        await self.ready(1)  # Core renewals alone did not prolong displayed RGB
        self.assertEqual(self.hasher.calls, 2)

    async def test_wrong_camera_peer_sends_no_ticket_and_keeps_original_recovery_session(self):
        from services.camera_local_receiver import LocalCameraReceiver
        ticket = await asyncio.to_thread(self.desktop.camera_ticket)
        self.receiver = LocalCameraReceiver(ticket, self.media_path, 0)  # actually owned by camera UID
        self.receiver.start()
        await asyncio.to_thread(self.receiver.wait_stopped)
        self.assertEqual(self.receiver.frames.take(), (None, 'unavailable'))
        self.assertEqual(len(self.authority._slots), 1)
        self.assertEqual(next(iter(self.authority._slots.values())).kind, 'ticket')
        self.assertIsNotNone(await asyncio.to_thread(self.desktop.snapshot))

    async def test_stop_removes_native_rgb_immediately_and_keeps_human_session_usable(self):
        from services.camera_local_receiver import LocalCameraReceiver
        ticket = await asyncio.to_thread(self.desktop.camera_ticket)
        self.receiver = LocalCameraReceiver(ticket, self.media_path, CAMERA_UID)
        self.receiver.start()
        await self.ready(1)
        await self.command('emit', index=0, sequence=0)
        await self.receive_rgb()
        self.receiver.stop()
        self.assertEqual(self.receiver.frames.take(), (None, 'closed'))
        await asyncio.to_thread(self.receiver.wait_stopped)
        self.assertIsNotNone(await asyncio.to_thread(self.desktop.snapshot))

    async def test_qt_preview_clears_on_auth_outage_and_recovers_same_session_automatically(self):
        from PyQt5.QtCore import QCoreApplication, QEvent
        from PyQt5.QtWidgets import QApplication
        from config.local_read import LocalReadConfig
        from controllers.local_read_controller import LocalReadController
        from views.local_read_dialog import LocalReadDialog

        app = QApplication.instance() or QApplication([])
        controller = LocalReadController(LocalReadConfig(str(self.human._path), 0,
                                                       str(self.media_path), CAMERA_UID))
        dialog = LocalReadDialog(controller)

        async def until(predicate, timeout=4):
            async def wait():
                while not predicate():
                    app.processEvents()
                    await asyncio.sleep(.005)
            await asyncio.wait_for(wait(), timeout)

        try:
            dialog.show()
            dialog.password.setText(PASSWORD)
            dialog.submit.click()
            await until(lambda: controller.snapshot is not None and controller.camera.receiver is not None)
            await self.ready(1)
            await self.command('emit', index=0, sequence=0)
            await until(lambda: dialog._camera_pixmap is not None)
            first = controller.camera.receiver
            logins = self.hasher.calls
            await self.service.close()
            await until(lambda: dialog._camera_pixmap is None, timeout=1)
            self.assertEqual(controller.phase, 'active')
            self.service = self.auth_server()
            await self.service.start()
            self.addAsyncCleanup(self.service.close)
            await until(lambda: controller.camera.receiver is not None and controller.camera.receiver is not first)
            await self.ready(1)
            await self.command('emit', index=0, sequence=1)
            await until(lambda: dialog._camera_pixmap is not None)
            self.assertEqual(self.hasher.calls, logins)
            self.assertIsNone(self.process.returncode)
            self.assertIsNotNone(await asyncio.to_thread(self.desktop.snapshot))
            dialog.reject()
            self.assertIsNone(dialog._camera_pixmap)
            await until(lambda: not controller.busy)
            await self.ready(0)
            self.assertIsNone(self.process.returncode)
            self.assertEqual(list(self.store.pending_commands(10)), [])
            self.assertEqual(list(self.store.pending_outbox(10)), [])
        finally:
            dialog.reject()
            await until(lambda: not controller.busy)
            dialog.deleteLater()
            controller.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            app.processEvents()
