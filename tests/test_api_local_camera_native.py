"""Normal Main identity -> real Unix MEDIA2 -> H264/PyAV -> Qt, synthetic only."""
import asyncio
import base64
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from threading import Event
import time
import unittest
from unittest.mock import patch


AVAILABLE = (sys.platform == 'linux' and importlib.util.find_spec('av') is not None
             and importlib.util.find_spec('hydrobox_edge') is not None)


@unittest.skipUnless(AVAILABLE, 'isolated Linux with Edge and native PyAV required')
class NativeNormalPreviewTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    async def asyncSetUp(self):
        from config.api_local_camera import APILocalCameraConfig
        from config.local_read import LocalReadConfig
        from hydrobox_edge.camera.api_local_authority import APILocalAuthority
        from hydrobox_edge.camera.unix_local_media import UnixLocalMediaServer
        from tests import test_api_application as applications
        from tests.test_api_local_camera import NATIVE
        from services.api_client import APIError

        self.directory = tempfile.TemporaryDirectory(prefix='hb-normal-native-')
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        root.chmod(0o700)
        folder = root/'camera'
        folder.mkdir(mode=0o700)
        self.path = folder/'preview.sock'
        self.grants, self.deny, self.sequence = {}, False, 0
        owner = self
        class Verifier:
            async def verify(self, grant, challenge):
                if owner.deny or owner.grants.get(grant) != challenge:
                    from hydrobox_edge.camera.local_auth_client import LocalCameraAuthError
                    raise LocalCameraAuthError('denied')
                return 1000
            async def close(self):
                pass
        class RecoveryForbidden:
            async def close(self):
                pass
            async def consume(self, *args, **kwargs):
                raise AssertionError('normal login must not borrow recovery permission')
        self.boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.server = UnixLocalMediaServer(path=self.path, allowed_uids=frozenset({os.geteuid()}),
            auth_client=RecoveryForbidden(), api_authority=APILocalAuthority(Verifier()),
            boot_id=self.boot, site_key=NATIVE.site_key, device_key=NATIVE.device_key)
        await self.server.start()
        self.addAsyncCleanup(self.server.close)
        self.helper = applications.APIApplicationTests()
        self.helper.app = self.app
        self.helper.setUp()
        previous = self.helper.transport.request.side_effect
        self.proofs = 0
        def request(method, url, **kwargs):
            if url.endswith('/camera-local/grants'):
                if self.deny:
                    raise APIError('unavailable')
                self.proofs += 1
                payload = kwargs['payload']
                self.assertEqual(payload['device_key'], NATIVE.device_key)
                grant = 'api-lcam-grant-1.'+f'{self.proofs:064x}'
                self.grants[grant] = payload['challenge']
                return {'v': 1, 'transport': 'unix-local', 'site_key': NATIVE.site_key,
                    'device_key': NATIVE.device_key, 'challenge': payload['challenge'], 'grant': grant,
                    'expires_at': datetime.fromtimestamp(1300, timezone.utc).isoformat().replace('+00:00', 'Z')}
            return previous(method, url, **kwargs)
        self.helper.transport.request.side_effect = request
        config = APILocalCameraConfig(NATIVE.base_url, NATIVE.site_key, NATIVE.device_key,
                                     str(self.path), os.geteuid())
        # Core is deliberately absent, with a distinct configured UID. No Core
        # endpoint is opened by normal API camera admission.
        local = LocalReadConfig(str(root/'core'/'read.sock'), os.geteuid()+10001, str(self.path), os.geteuid())
        self.root = self.helper.root(local_config=local, local_camera_config=config)
        self.addAsyncCleanup(self.close_ui)
        self.helper.login(self.root)
        self.controller = self.root.home.summary_widget.camera_controller
        payload = json.loads((Path(__file__).parent/'fixtures'/'camera_local_h264.json').read_text())
        self.h264 = base64.b64decode(payload['frames'][0]['payload'])
        self.feeding = asyncio.create_task(self.feed())
        self.addAsyncCleanup(self.stop_feed)
        await self.until(lambda: self.controller._pixmap is not None)

    async def until(self, predicate, timeout=5):
        async def wait():
            while not predicate():
                self.app.processEvents()
                await asyncio.sleep(.005)
        await asyncio.wait_for(wait(), timeout)

    async def feed(self):
        from hydrobox_edge.camera.domain import EncodedFrame
        while True:
            self.sequence += 1
            self.server.offer(EncodedFrame(self.sequence, datetime.now(timezone.utc), self.h264))
            await asyncio.sleep(.04)

    async def stop_feed(self):
        self.feeding.cancel()
        await asyncio.gather(self.feeding, return_exceptions=True)

    async def close_ui(self):
        self.root.request_exit()
        await self.until(lambda: self.root.closed)
        self.helper.tearDown()

    async def test_native_home_reconnects_same_identity_and_does_not_request_recovery(self):
        first = self.controller.receiver
        self.assertEqual((self.controller._pixmap.width(), self.controller._pixmap.height()), (1280, 720))
        self.assertIs(self.controller.session.session, self.root.session)
        first.stop()
        await self.until(lambda: self.controller.receiver is not None and self.controller.receiver is not first
                         and self.controller._pixmap is not None)
        self.assertGreaterEqual(self.proofs, 2)
        self.assertIsNone(self.root.local_controller)
        calls = self.helper.transport.request.call_args_list
        self.assertEqual(sum(c.args[1].endswith('/auth/token') for c in calls), 1)

    async def test_independent_frame_gap_keeps_qt_image_until_its_original_deadline(self):
        from services.camera_local_decoder import _PyAVDecoder
        from hydrobox_edge.camera.domain import EncodedFrame

        receiver = self.controller.receiver
        mailbox = receiver.frames
        label = self.root.home.summary_widget.camera_label
        await self.until(lambda: mailbox._valid_until is not None
                         and mailbox._valid_until-time.monotonic() > .65)
        await self.stop_feed()
        entered, release, decoded = Event(), Event(), Event()
        original_decode = _PyAVDecoder.decode
        target = self.sequence+3  # Real bounded-channel loss; never synthesize a P-frame reference.

        def held_decode(backend, payload):
            if receiver._decoder._last_sequence >= target and not entered.is_set():
                entered.set()
                if not release.wait(3):
                    raise AssertionError('native decode test barrier was not released')
            try:
                return original_decode(backend, payload)
            finally:
                if entered.is_set():
                    decoded.set()

        try:
            with patch.object(_PyAVDecoder, 'decode', held_decode):
                self.sequence = target
                self.server.offer(EncodedFrame(target, datetime.now(timezone.utc), self.h264))
                await self.until(entered.is_set, 1)
                entered_at = time.monotonic()
                deadline = mailbox._valid_until
                # Observe the actual Qt label DURING native decode, not just the
                # counters recorded after it. This caught the visible blank in 368.
                for _ in range(3):
                    self.controller.poll()
                    self.app.processEvents()
                    self.assertIsNotNone(label.pixmap())
                    self.assertFalse(label.pixmap().isNull())
                    self.assertEqual(mailbox._valid_until, deadline)
                    await asyncio.sleep(.005)
                # Server permission can renew, but an old RGB cannot borrow the
                # new lease while decode is held and no replacement exists.
                await self.until(lambda: self.controller._pixmap is None, 1)
                self.assertGreaterEqual(time.monotonic(), deadline-mailbox._expiry_margin)
                self.assertIsNone(label.pixmap())
                self.assertEqual(self.root.phase, 'active')
                # The replacement may carry a slightly later lease than the
                # previous RGB. Hold past its maximum one-second lease too.
                await self.until(lambda: time.monotonic() >= entered_at+1.02, 1.2)
                release.set()
                await self.until(decoded.is_set)
                self.controller.poll()
                self.assertIsNone(label.pixmap())
        finally:
            release.set()
            self.feeding = asyncio.create_task(self.feed())
        await self.until(lambda: self.controller._pixmap is not None)
        self.assertIsNone(self.root.local_controller)
        self.helper.safe_off.assert_not_called()

    async def test_api_revocation_removes_rgb_within_one_second_and_renews_without_login(self):
        start = time.monotonic()
        self.deny = True
        await self.until(lambda: self.controller._pixmap is None and self.controller.recovery_available, 1)
        self.assertLess(time.monotonic()-start, 1)
        self.assertEqual(self.root.phase, 'active')
        self.assertIsNone(self.root.local_controller)
        self.deny = False
        await self.until(lambda: self.controller._pixmap is not None)
        self.assertEqual(self.root.phase, 'active')

    async def test_logout_clears_native_frame_and_channel_without_any_physical_off(self):
        self.root.request_logout()
        self.assertIsNone(self.controller._pixmap)
        await self.until(lambda: self.root.phase == 'login' and self.server.active_sessions == 0)
        self.helper.safe_off.assert_not_called()
