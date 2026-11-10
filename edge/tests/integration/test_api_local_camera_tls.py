"""Real loopback TLS, disposable certificate only; no external API or devices."""
import asyncio
import json
import importlib.util
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile
import unittest

from hydrobox_edge.camera.https_local_verifier import HttpsLocalCameraVerifier
from hydrobox_edge.camera.local_auth_client import LocalCameraAuthError
from tests.unit.test_api_local_camera_auth import NONCE, GRANT, SITE, DEVICE, response


@unittest.skipUnless(sys.platform == 'linux' and (shutil.which('openssl') or importlib.util.find_spec('cryptography')),
                     'isolated Linux with disposable certificate generator required')
class LocalCameraTLSTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='hb-tls-test-')
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        self.cert, key = root/'cert.pem', root/'key.pem'
        if shutil.which('openssl'):
            subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                '-keyout', str(key), '-out', str(self.cert), '-days', '1', '-subj', '/CN=localhost',
                '-addext', 'subjectAltName=DNS:localhost'], check=True, capture_output=True)
        else:
            # Optional native SDK already supplies cryptography. Never install
            # a dependency, persist a real certificate or contact an issuer.
            from datetime import datetime, timedelta, timezone
            from cryptography import x509
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import rsa
            from cryptography.x509.oid import NameOID
            private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
            now = datetime.now(timezone.utc)
            certificate = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(private.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(days=1))
                .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]), critical=False)
                .sign(private, hashes.SHA256()))
            key.write_bytes(private.private_bytes(serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            self.cert.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(self.cert, key)
        self.requests, self.tasks, self.clients = [], set(), []
        self.gate = None
        self.slow = False
        self.nosniff = False
        self.server = await asyncio.start_server(self.handle, '127.0.0.1', 0, ssl=context)
        self.port = self.server.sockets[0].getsockname()[1]
        self.addAsyncCleanup(self.close)

    async def handle(self, reader, writer):
        task = asyncio.current_task()
        self.tasks.add(task)
        try:
            header = await reader.readuntil(b'\r\n\r\n')
            length = int(next(line.split(b':', 1)[1] for line in header.split(b'\r\n')
                              if line.lower().startswith(b'content-length:')))
            body = json.loads(await reader.readexactly(length))
            self.requests.append((header, body))
            if self.gate is not None:
                await self.gate.wait()
            if self.slow:
                for part in response():
                    writer.write(bytes([part]))
                    await writer.drain()
                    await asyncio.sleep(.03)
            else:
                wire = response()
                if self.nosniff:
                    wire = wire.replace(b'Content-Type:',
                        b'X-Content-Type-Options: nosniff\r\nX-Content-Type-Options: nosniff\r\nContent-Type:', 1)
                writer.write(wire)
                await writer.drain()
        except (OSError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
            self.tasks.discard(task)

    async def close(self):
        for client in self.clients:
            await client.close()
        self.server.close()
        await self.server.wait_closed()
        for task in tuple(self.tasks):
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)

    async def client(self, *, host='localhost', trusted=True):
        client = HttpsLocalCameraVerifier(f'https://{host}:{self.port}/api/v1', SITE, DEVICE,
            ca_file=str(self.cert) if trusted else None)
        self.clients.append(client)
        await client.start()
        return client

    async def test_verified_ca_hostname_fixed_post_and_no_bearer(self):
        client = await self.client()
        self.assertEqual(await client.verify(GRANT, NONCE), 1000)
        header, body = self.requests[0]
        self.assertTrue(header.startswith(f'POST /api/v1/sites/{SITE}/camera-local/verify HTTP/1.1\r\n'.encode()))
        self.assertNotIn(b'Authorization:', header)
        self.assertEqual(body, {'device_key': DEVICE, 'challenge': NONCE, 'grant': GRANT})

    async def test_laravel_proxy_nosniff_duplicates_over_verified_tls(self):
        self.nosniff = True
        client = await self.client()
        self.assertEqual(await client.verify(GRANT, NONCE), 1000)
        self.assertEqual(len(self.requests), 1)
        self.assertNotIn(b'Authorization:', self.requests[0][0])

    async def test_untrusted_ca_or_wrong_hostname_never_sends_proof(self):
        for options in ({'trusted': False}, {'host': '127.0.0.1'}):
            client = await self.client(**options)
            with self.subTest(options=options), self.assertRaises(LocalCameraAuthError):
                await client.verify(GRANT, NONCE)
        self.assertEqual(self.requests, [])

    async def test_trickling_http_does_not_extend_whole_exchange_budget(self):
        client = await self.client()
        self.slow = True
        start = asyncio.get_running_loop().time()
        with self.assertRaises(LocalCameraAuthError):
            await client.verify(GRANT, NONCE)
        self.assertLess(asyncio.get_running_loop().time()-start, .6)

    async def test_close_cancels_real_tls_inflight_without_late_result(self):
        client = await self.client()
        self.gate = asyncio.Event()
        task = asyncio.create_task(client.verify(GRANT, NONCE))
        while not self.requests:
            await asyncio.sleep(.001)
        await client.close()
        self.gate.set()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertFalse(client._writers)
