"""Explicit actual Laravel crypto/family -> Desktop proof -> Edge parser contract.

In-memory Web SQLite only. No Core DB, real keys, devices or external network.
TLS transport itself is separately exercised with a real loopback certificate.
"""
import asyncio
import base64
import json
import os
from pathlib import Path
import queue
import shutil
import ssl
import subprocess
import tempfile
from threading import Lock, Thread
import unittest

from config.api_local_camera import APILocalCameraConfig
from services.api_client import APIClient, APIError
from services.api_local_camera import APILocalCameraPlayback
from services.api_session import APIHumanSession


ENABLED = os.environ.get('HYDROBOX_NATIVE_CAMERA_WEB_INTEGRATION') == '1'
ROOT = Path(__file__).resolve().parents[1]
NONCE = 'a'*64


class LaravelFixture:
    def __init__(self):
        php = os.environ.get('HYDROBOX_TEST_PHP', 'php')
        if not (Path(php).is_file() or shutil.which(php)):
            raise RuntimeError('Explicit PHP executable required for the isolated Laravel fixture')
        self.directory = tempfile.TemporaryDirectory(prefix='hb-native-laravel-')
        root = Path(self.directory.name)
        environment = {key: value for key, value in os.environ.items()
            if not key.startswith(('APP_', 'DB_', 'HYDROBOX_'))}
        environment.update(APP_ENV='testing', DB_CONNECTION='sqlite', DB_DATABASE=':memory:',
            APP_KEY='base64:'+base64.b64encode(b'0123456789abcdef0123456789abcdef').decode(),
            HYDROBOX_NATIVE_CAMERA_WEB_INTEGRATION='1', APP_DEBUG='false')
        assert len(base64.b64decode(environment['APP_KEY'].split(':', 1)[1])) == 32
        for name in ('CONFIG', 'ROUTES', 'SERVICES', 'PACKAGES', 'EVENTS'):
            environment['APP_'+name+'_CACHE'] = str(root/(name.lower()+'.php'))
        storage = root/'storage'
        for child in ('framework/views', 'framework/cache', 'framework/sessions', 'logs'):
            (storage/child).mkdir(parents=True, exist_ok=True)
        environment['LARAVEL_STORAGE_PATH'] = str(storage)
        environment['VIEW_COMPILED_PATH'] = str(storage/'framework/views')
        web = Path(os.environ.get('HYDROBOX_TEST_WEB_ROOT', ROOT.parent/'Web')).resolve()
        self.lock, self.lines = Lock(), queue.Queue()
        self.process = subprocess.Popen([php, '-d',
            'display_errors=0', str(ROOT/'tests/support/api_local_camera_web_bridge.php'), str(web)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding='utf-8', cwd=root, env=environment,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        def read():
            for line in self.process.stdout:
                self.lines.put(line)
            self.lines.put(None)
        self.reader = Thread(target=read, daemon=True)
        self.reader.start()
        try:
            if self.receive() != {'ready': True}:
                raise AssertionError('isolated Laravel fixture did not start')
        except BaseException:
            self.close()
            raise

    def receive(self):
        line = self.lines.get(timeout=10)
        if line is None:
            raise AssertionError('isolated Laravel fixture ended')
        document = json.loads(line)
        if document.get('error_type'):
            raise AssertionError('Laravel fixture failed: '+document['error_type']+' '+document.get('source', ''))
        return document

    def call(self, op, **fields):
        with self.lock:
            self.process.stdin.write(json.dumps({'op': op, **fields})+'\n')
            self.process.stdin.flush()
            return self.receive()

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=3)
        self.reader.join(3)
        self.process.stdout.close()
        self.directory.cleanup()


@unittest.skipUnless(ENABLED, 'explicit isolated Laravel native-camera harness required')
class NativeLaravelContractTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from hydrobox_edge.camera.https_local_verifier import HttpsLocalCameraVerifier
        self.web = await asyncio.to_thread(LaravelFixture)
        self.addAsyncCleanup(asyncio.to_thread, self.web.close)
        self.login_index = -1
        self.logout_index = None
        fixture = self
        class Transport:
            def request(self, method, url, **kwargs):
                if url.endswith('/auth/token'):
                    fixture.login_index += 1
                    return fixture.web.call('login')['pair']
                if url.endswith('/me'):
                    return fixture.web.call('identity')['principal']
                if url.endswith('/camera-local/grants'):
                    result = fixture.web.call('issue', login=fixture.login_index,
                                              challenge=kwargs['payload']['challenge'])
                    if not result['ok']:
                        raise APIError('forbidden')
                    return result['proof']
                if url.endswith('/auth/logout'):
                    fixture.web.call('logout', login=fixture.logout_index)
                    return None
                raise AssertionError('unexpected isolated API operation')
        config = APILocalCameraConfig('https://api.example.invalid/api/v1', 'university-lab',
                                     'edge_main', '/run/hb-native/preview.sock', 10001)
        self.session = APIHumanSession(APIClient(config, Transport()))
        await asyncio.to_thread(self.session.sign_in, 'native@example.invalid', 'synthetic-test-password-only')
        self.playback = APILocalCameraPlayback(self.session, config)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        class Writer:
            def write(self, wire):
                self.wire = wire
            async def drain(self):
                pass
            def close(self):
                pass
            async def wait_closed(self):
                pass
        async def connector(*args, **kwargs):
            writer, reader = Writer(), asyncio.StreamReader()
            async def drain():
                request = json.loads(writer.wire.split(b'\r\n\r\n', 1)[1])
                result = await asyncio.to_thread(self.web.call, 'verify',
                    challenge=request['challenge'], grant=request['grant'])
                raw = json.dumps(result.get('envelope', {})).encode()
                status = b'200 OK' if result['ok'] else b'403 Forbidden'
                reader.feed_data(b'HTTP/1.1 '+status+b'\r\nContent-Type: application/json\r\n'+
                    f'Content-Length: {len(raw)}\r\n\r\n'.encode()+raw)
                reader.feed_eof()
            writer.drain = drain
            return reader, writer
        self.verifier = HttpsLocalCameraVerifier(config.base_url, config.site_key, config.device_key,
            connector=connector, context_loader=lambda **_: context)
        await self.verifier.start()
        self.addAsyncCleanup(self.verifier.close)

    async def proof(self):
        admission = self.playback.open_camera(expected_generation=self.playback.generation,
            expected_session_generation=self.session.generation)
        return await asyncio.to_thread(admission.issue, NONCE)

    async def test_actual_encrypted_laravel_proof_is_accepted_by_both_consumers_and_nonce_is_bound(self):
        from hydrobox_edge.camera.local_auth_client import LocalCameraAuthError
        proof = await self.proof()
        self.assertEqual(await self.verifier.verify(proof, NONCE), 1000)
        with self.assertRaises(LocalCameraAuthError):
            await self.verifier.verify(proof, 'b'*64)

    async def test_actual_family_logout_revokes_only_its_native_camera_proof(self):
        from hydrobox_edge.camera.local_auth_client import LocalCameraAuthError
        first = await self.proof()
        first_index = self.login_index
        # A second normal login is independent, not borrowed by the first view.
        self.session = APIHumanSession(self.session.api)
        await asyncio.to_thread(self.session.sign_in, 'native@example.invalid', 'synthetic-test-password-only')
        self.playback = APILocalCameraPlayback(self.session, self.playback.config)
        second = await self.proof()
        await asyncio.to_thread(self.web.call, 'logout', login=first_index)
        with self.assertRaises(LocalCameraAuthError):
            await self.verifier.verify(first, NONCE)
        self.assertEqual(await self.verifier.verify(second, NONCE), 1000)
