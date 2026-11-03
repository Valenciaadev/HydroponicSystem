import asyncio
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError

from hydrobox_edge.camera.config import CameraConfig
from hydrobox_edge.camera.domain import PermanentCameraError, TransientCameraError
from hydrobox_edge.camera.https_control_plane import HttpsCameraControlPlane


REQUEST_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


class FakeResponse:
    def __init__(self, body, *, content_type="application/json"):
        self.body = json.dumps(body).encode("utf-8")
        self.headers = {"Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def getcode(self):
        return 200

    def read(self, amount):
        return self.body[:amount]


class FakeOpener:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, *, timeout):
        self.requests.append((request, timeout))
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return response


class HttpsCameraControlPlaneTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.ca_file = root / "ca.pem"
        self.credential_file = root / "credential"
        self.ca_file.write_text("test-ca", encoding="ascii")
        self.credential_file.write_text("edge-camera-bearer\n", encoding="ascii")
        self.values = {
            "HYDROBOX_CAMERA_ENABLED": "true",
            "HYDROBOX_CAMERA_ADAPTER": "whip",
            "HYDROBOX_CAMERA_ENVIRONMENT": "test",
            "HYDROBOX_CAMERA_SITE_ID": "university-lab",
            "HYDROBOX_CAMERA_DEVICE_ID": "edge_main",
            "HYDROBOX_CAMERA_API_BASE_URL": "https://api.example.invalid/base",
            "HYDROBOX_CAMERA_API_CA_FILE": str(self.ca_file),
            "HYDROBOX_CAMERA_API_CREDENTIAL_FILE": str(self.credential_file),
            "HYDROBOX_CAMERA_API_REQUEST_TIMEOUT_SECONDS": "7",
        }

    def tearDown(self):
        self.directory.cleanup()

    async def test_cancelled_demand_drains_started_http_without_delivering_late_grant(self):
        started, release, finished = threading.Event(), threading.Event(), threading.Event()

        class SlowOpener:
            def open(self, request, *, timeout):
                started.set()
                try:
                    if not release.wait(5):
                        raise AssertionError('test HTTP gate not released')
                    return FakeResponse({'data': {'active_sessions': 0, 'transport': 'webrtc-whip'},
                                         'meta': {'api_version': '1', 'request_id': REQUEST_ID}})
                finally:
                    finished.set()

        adapter = HttpsCameraControlPlane(CameraConfig.from_environment(self.values), opener=SlowOpener())
        await adapter.connect()
        operation = asyncio.create_task(adapter.current_demand())
        try:
            async def wait_started():
                while not started.is_set():
                    await asyncio.sleep(0)
            await asyncio.wait_for(wait_started(), 2)
            operation.cancel()
            await asyncio.sleep(0)
            self.assertFalse(operation.done())
        finally:
            release.set()
            with self.assertRaises(asyncio.CancelledError):
                await operation
            await adapter.close()
        self.assertTrue(finished.is_set())

    async def test_fetches_idle_and_active_demand_with_memory_only_bearers(self):
        opener = FakeOpener(
            FakeResponse(_success({
                "active_sessions": 0,
                "transport": "webrtc-whip",
            })),
            FakeResponse(_success({
                "active_sessions": 2,
                "transport": "webrtc-whip",
                "publish_url": "https://media.example.invalid/whip/sites/university-lab/edge_main",
                "access_token": "short-lived-publish-bearer",
                "expires_at": "2026-09-26T12:01:00Z",
            })),
        )
        adapter = HttpsCameraControlPlane(
            CameraConfig.from_environment(self.values), opener=opener
        )
        await adapter.connect()

        idle = await adapter.current_demand()
        active = await adapter.current_demand()

        self.assertEqual(idle.active_sessions, 0)
        self.assertEqual(active.active_sessions, 2)
        self.assertEqual(active.access_token, "short-lived-publish-bearer")
        request, timeout = opener.requests[0]
        self.assertEqual(
            request.full_url,
            "https://api.example.invalid/base/api/v1/sites/university-lab/camera/demand",
        )
        self.assertEqual(request.method, "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer edge-camera-bearer")
        self.assertEqual(timeout, 7)
        await adapter.close()
        self.assertIsNone(adapter._credential)

    async def test_classifies_remote_failures_without_exposing_the_response(self):
        for status, expected in ((401, PermanentCameraError), (429, TransientCameraError), (503, TransientCameraError)):
            with self.subTest(status=status):
                error = HTTPError(
                    "https://api.example.invalid",
                    status,
                    "unsafe remote detail",
                    {},
                    None,
                )
                adapter = HttpsCameraControlPlane(
                    CameraConfig.from_environment(self.values), opener=FakeOpener(error)
                )
                await adapter.connect()
                with self.assertRaises(expected) as raised:
                    await adapter.current_demand()
                self.assertNotIn("unsafe", str(raised.exception))

    async def test_rejects_extra_fields_and_invalid_credentials(self):
        opener = FakeOpener(FakeResponse(_success({
            "active_sessions": 0,
            "transport": "webrtc-whip",
            "access_token": "must-not-be-accepted",
        })))
        adapter = HttpsCameraControlPlane(
            CameraConfig.from_environment(self.values), opener=opener
        )
        await adapter.connect()
        with self.assertRaisesRegex(PermanentCameraError, "invalid_idle_demand"):
            await adapter.current_demand()

        self.credential_file.write_text("credential with spaces", encoding="ascii")
        invalid = HttpsCameraControlPlane(
            CameraConfig.from_environment(self.values), opener=FakeOpener()
        )
        with self.assertRaisesRegex(PermanentCameraError, "credential_invalid"):
            await invalid.connect()


def _success(data):
    return {
        "data": data,
        "meta": {"api_version": "1", "request_id": REQUEST_ID},
    }


if __name__ == "__main__":
    unittest.main()
