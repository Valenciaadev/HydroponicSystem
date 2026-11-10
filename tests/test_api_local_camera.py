"""Normal human API proof and native receiver admission, without network/devices."""
from dataclasses import replace
from datetime import datetime, timezone
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch

from config.api_local_camera import APILocalCameraConfig
from config.local_read import LocalReadConfig
from services.api_client import APIError
from services.api_local_camera import APILocalCameraPlayback, APILocalAdmission
from services.camera_local_receiver import UnixAPILocalMediaConnection
from services.camera_local_protocol import encode_api_challenge
from services.local_read_client import LocalReadError
from tests import test_api_monitoring_source as monitoring
from tests.test_api_monitoring_source import CONFIG, TOKEN_DATA
from tests.test_camera_local_receiver import WireSocket, BOOT, SCOPE, packet


NATIVE = APILocalCameraConfig(CONFIG.base_url, CONFIG.site_key, 'edge_main', '/run/hb-camera/preview.sock', 1001)
LOCAL = LocalReadConfig('/run/hb-core/read.sock', 1000, NATIVE.socket_path, NATIVE.server_uid)
NONCE, GRANT = 'a'*64, 'api-lcam-grant-1.'+'b'*64


class NativeProofTests(unittest.TestCase):
    def setUp(self):
        self.fixture = monitoring.MonitoringSourceTests()
        self.fixture.setUp()
        self.fixture.identity['scopes'].append('camera:read')
        self.fixture.session.refresh_identity()
        self.session = self.fixture.session
        self.playback = APILocalCameraPlayback(self.session, NATIVE)
        self.proof = {'v': 1, 'transport': 'unix-local', 'site_key': CONFIG.site_key,
            'device_key': 'edge_main', 'challenge': NONCE, 'grant': GRANT,
            'expires_at': datetime.fromtimestamp(1300, timezone.utc).isoformat().replace('+00:00', 'Z')}
        def reply(method, url, payload=None, **kwargs):
            if url.endswith('/camera-local/grants'):
                self.assertEqual(method, 'POST')
                self.assertEqual(payload, {'device_key': 'edge_main', 'challenge': NONCE})
                self.assertEqual(kwargs['bearer'], TOKEN_DATA['access_token'])
                return self.proof
            return self.fixture.reply(method, url, **kwargs)
        self.fixture.transport.request.side_effect = reply
        self.fixture.transport.request.reset_mock()

    def admission(self):
        return self.playback.open_camera(expected_generation=self.playback.generation,
            expected_session_generation=self.session.generation)

    def test_inert_construction_and_existing_login_issue_only_after_verified_challenge(self):
        admission = self.admission()
        self.assertFalse(self.fixture.transport.request.called)
        self.assertEqual(admission.issue(NONCE), GRANT)
        self.assertFalse(any(c.args[1].endswith('/auth/token') for c in self.fixture.transport.request.call_args_list))
        self.assertNotIn(GRANT, repr(admission))
        self.assertTrue(self.playback.active())

    def test_no_scope_or_wrong_site_or_client_has_no_local_fallback(self):
        for kind in ('scope', 'site', 'client'):
            with self.subTest(kind=kind):
                principal = self.session._principal
                client = self.session.api
                if kind == 'scope':
                    self.session._principal = replace(principal, scopes=tuple(s for s in principal.scopes if s != 'camera:read'))
                elif kind == 'site':
                    self.session._principal = replace(principal, site_keys=('other-site',))
                else:
                    self.session.api = Mock()
                try:
                    with self.assertRaises(APIError):
                        self.admission()
                finally:
                    self.session._principal, self.session.api = principal, client
        self.assertFalse(self.fixture.transport.request.called)

    def test_changed_local_epoch_or_human_login_rejects_old_admission(self):
        old = self.admission()
        self.playback.invalidate()
        with self.assertRaises(APIError):
            old.issue(NONCE)
        current = self.admission()
        self.session.invalidate()
        with self.assertRaises(APIError):
            current.issue(NONCE)
        self.assertFalse(self.playback.active())

    def test_changed_principal_identity_does_not_reuse_a_local_permission(self):
        self.admission()
        self.session._principal = replace(self.session.principal,
            principal_uuid='22222222-2222-4222-8222-222222222222')
        self.assertFalse(self.playback.active())

    def test_closed_response_shape_scope_challenge_and_expiry_are_required(self):
        original = dict(self.proof)
        for changes in ({'v': True}, {'site_key': 'other-site'}, {'device_key': 'other_device'},
                        {'challenge': 'c'*64}, {'grant': 'remote-token'}, {'extra': 'private'},
                        {'expires_at': datetime.fromtimestamp(999, timezone.utc).isoformat()}):
            self.proof = original | changes
            with self.subTest(changes=tuple(changes)), self.assertRaises(APIError):
                self.admission().issue(NONCE)

    def test_close_while_grant_is_pending_cannot_deliver_late_permission(self):
        admission = self.admission()
        entered, release = Event(), Event()
        previous = self.fixture.transport.request.side_effect
        def blocked(method, url, *args, **kwargs):
            if url.endswith('/camera-local/grants'):
                entered.set()
                if not release.wait(3):
                    raise AssertionError('test did not release proof gate')
            return previous(method, url, *args, **kwargs)
        self.fixture.transport.request.side_effect = blocked
        results = []
        def issue():
            try:
                results.append(admission.issue(NONCE))
            except APIError as error:
                results.append(error.code)
        thread = Thread(target=issue)
        thread.start()
        try:
            self.assertTrue(entered.wait(2))
            self.playback.invalidate()
        finally:
            release.set()
            thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(results, ['cancelled'])


class ConfigTests(unittest.TestCase):
    def test_explicit_device_selects_same_endpoint_default_stays_off(self):
        self.assertIsNone(APILocalCameraConfig.from_environment({}, CONFIG, LOCAL))
        self.assertEqual(APILocalCameraConfig.from_environment(
            {'HYDROBOX_API_LOCAL_CAMERA_DEVICE_KEY': 'edge_main'}, CONFIG, LOCAL), NATIVE)
        for api, local in ((None, LOCAL), (CONFIG, None), (CONFIG, LocalReadConfig('/run/hb/read', 1000))):
            with self.subTest(), self.assertRaises(ValueError):
                APILocalCameraConfig.from_environment({'HYDROBOX_API_LOCAL_CAMERA_DEVICE_KEY': 'edge_main'}, api, local)


class NativeConnectionTests(unittest.TestCase):
    def connection(self, *, wrong_boot=False, close_during_issue=False):
        self.now, self.calls = 10., []
        self.socket = WireSocket(encode_api_challenge(NONCE, **SCOPE, now_ms=10000))
        send = self.socket.sendall
        def sendall(wire):
            send(wire)
            if b'"op":"watch"' in wire:
                self.socket.wire.extend(packet())
        self.socket.sendall = sendall
        def issue(challenge):
            self.calls.append(challenge)
            if close_during_issue:
                self.conn.close()
            return GRANT
        admission = APILocalAdmission(CONFIG.site_key, 'edge_main', issue)
        def connect(owner, *_):
            owner._socket = self.socket
        with patch('services.camera_local_receiver.UnixReadConnection.__init__', new=connect):
            self.conn = UnixAPILocalMediaConnection(NATIVE.socket_path, NATIVE.server_uid, admission,
                boot_id='22222222-2222-4222-8222-222222222222' if wrong_boot else BOOT,
                monotonic=lambda: self.now)
        self.addCleanup(self.conn.close)
        return self.conn

    def test_existing_frame_reader_is_used_after_the_channel_proof(self):
        conn = self.connection()
        self.assertEqual(self.calls, [])
        sequence, _, payload, until = conn.read_frame()
        self.assertEqual((sequence, payload, until), (7, b'xyz', 11.))
        self.assertEqual(self.calls, [NONCE])
        self.assertEqual(len(self.socket.sent), 2)
        self.assertNotIn(TOKEN_DATA['access_token'].encode(), b''.join(self.socket.sent))

    def test_wrong_boot_cannot_request_a_proof_and_close_during_http_cannot_send_it(self):
        conn = self.connection(wrong_boot=True)
        with self.assertRaises(APIError):
            conn.read_frame()
        self.assertEqual(self.calls, [])
        conn = self.connection(close_during_issue=True)
        with self.assertRaises(APIError):
            conn.read_frame()
        self.assertEqual(len(self.socket.sent), 1)

    def test_untrusted_peer_rejected_before_any_api_proof_request(self):
        issue = Mock()
        with patch('services.camera_local_receiver.UnixReadConnection.__init__',
                   side_effect=LocalReadError('untrusted')):
            with self.assertRaises(LocalReadError):
                UnixAPILocalMediaConnection(NATIVE.socket_path, NATIVE.server_uid,
                    APILocalAdmission(CONFIG.site_key, 'edge_main', issue), boot_id=BOOT)
        issue.assert_not_called()
