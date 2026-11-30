"""Disposable loopback HTTPS -> real Laravel -> Core 12, never a user's DB.

Explicit integration harness, not an application server or fallback transport.
Auth is process-memory SQLite. Core uses a labelled, tmpfs MariaDB container
installed from canonical SQL. Only the owned container is removed on cleanup.
"""
import base64
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import queue
import re
import ssl
import subprocess
import tempfile
from threading import Event, Lock, Thread
import time
from uuid import uuid4

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


ROOT = Path(__file__).resolve().parents[2]


def run(*args, data=None):
    result = subprocess.run(args, input=data, capture_output=True, text=True, encoding='utf-8',
                            timeout=60, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        codes = re.findall(r'ERROR [0-9]+[^\r\n]{0,180}', result.stderr)
        raise RuntimeError('Disposable fixture command failed: ' + args[0] + ' ' + repr(codes))
    return result.stdout.strip()


class WebFixture:
    def __init__(self):
        self.marker = str(uuid4())
        self.name = 'hydrobox-desktop-api-test-' + self.marker
        self.created = False
        self.process = self.server = self.server_thread = self.directory = None
        self.requests, self.errors = [], []
        self._exchange_lock = Lock()
        self._lines = queue.Queue()
        self.drop_command_response = False
        self.command_started, self.command_release = Event(), Event()
        self.command_release.set()

    def start(self):
        web = Path(os.environ.get('HYDROBOX_TEST_WEB_ROOT', ROOT.parent / 'Web')).resolve()
        if not (web / 'vendor/autoload.php').is_file():
            raise RuntimeError('The Web checkout and installed vendor lock are required.')
        run('docker', 'run', '-d', '--rm', '--name', self.name, '--label',
            'hydrobox.test-marker=' + self.marker, '--tmpfs', '/var/lib/mysql:rw,size=512m',
            '-e', 'MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1', '-p', '127.0.0.1::3306', 'mariadb:10.6.23')
        self.created = True
        deadline = time.monotonic() + 45
        while True:
            try:
                if run('docker', 'exec', self.name, 'mariadb', '-uroot', '-NB', '-e',
                       'SELECT @@skip_networking;') == '0':
                    break
            except RuntimeError:
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError('Disposable MariaDB startup timed out.')
            time.sleep(.25)
        binding = run('docker', 'port', self.name, '3306/tcp')
        if not binding.startswith('127.0.0.1:') or '\n' in binding:
            raise RuntimeError('An isolated random loopback binding is required.')
        port = int(binding.rsplit(':', 1)[1])
        if not 1024 <= port <= 65535 or port == 3306:
            raise RuntimeError('Default DB ports are forbidden for this fixture.')
        files = [ROOT / 'database/scripts/init/00_create_database.sql']
        for stage in ('ddl/tables', 'ddl/functions', 'ddl/procedures', 'ddl/triggers',
                      'ddl/views', 'dml/catalogs', 'dml/seeds'):
            files.extend(sorted((ROOT / 'database/core' / stage).glob('*.sql')))
        sql = '\n'.join(file.read_text(encoding='utf-8-sig') for file in files)
        sql += ("\nCREATE TABLE hydrobox.desktop_fixture_guard (marker CHAR(36) NOT NULL);"
                "INSERT INTO hydrobox.desktop_fixture_guard VALUES ('" + self.marker + "');\n")
        run('docker', 'exec', '-i', self.name, 'mariadb', '-uroot', data=sql)
        self.directory = tempfile.TemporaryDirectory(prefix='hydrobox-desktop-https-')
        path = Path(self.directory.name)
        self.ca = self._certificate(path)
        fixture = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass  # No Authorization, passwords, cookies or reset tokens in logs.

            def do_GET(self):
                self.handle_request()

            do_POST = do_PATCH = do_PUT = do_DELETE = do_GET

            def handle_request(self):
                try:
                    body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
                    response = fixture.exchange({'method': self.command, 'path': self.path,
                        'host': self.headers['Host'], 'headers': dict(self.headers),
                        'body': base64.b64encode(body).decode('ascii')})
                    fixture.requests.append((self.command, self.path, response['status']))
                    if self.command == 'POST' and self.path.endswith('/commands'):
                        fixture.command_started.set()
                        if not fixture.command_release.wait(6):
                            raise RuntimeError('Synthetic command hold timed out.')
                        if fixture.drop_command_response:
                            fixture.drop_command_response = False
                            self.close_connection = True
                            return  # Backend committed; lose only this response, not the WRITE.
                    data = base64.b64decode(response['body'], validate=True)
                    self.send_response(response['status'])
                    for key, values in response['headers'].items():
                        if key.lower() not in ('content-length', 'connection', 'transfer-encoding'):
                            for value in values:
                                self.send_header(key, value)
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except Exception as error:
                    fixture.errors.append(type(error).__name__)
                    self.close_connection = True
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        # Bind and connect the same IPv4 loopback address. On Windows localhost
        # may try an unavailable IPv6 listener before every separate HTTPS call.
        self.origin = 'https://127.0.0.1:' + str(self.server.server_port)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(path / 'cert.pem'), str(path / 'key.pem'))
        self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        env = dict(os.environ, APP_ENV='testing', APP_DEBUG='false',
                   APP_KEY='base64:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=', APP_URL=self.origin,
                   DB_URL='', DB_CONNECTION='sqlite', DB_DATABASE=':memory:',
                   CACHE_STORE='array', SESSION_DRIVER='array', MAIL_MAILER='array', LOG_CHANNEL='null',
                   HYDROBOX_TEST_WEB_ROOT=str(web), HYDROBOX_TEST_DB_PORT=str(port),
                   HYDROBOX_TEST_MARKER=self.marker, HYDROBOX_TEST_ORIGIN=self.origin,
                   HYDROBOX_TEST_SESSIONS=str(path / 'sessions'),
                   # Laravel normalizes these as relative unless the prefix is
                   # slash-based; drive-letter paths would target Web/C:/... .
                   APP_CONFIG_CACHE=os.path.relpath(path / 'unused-config.php', web),
                   APP_PACKAGES_CACHE=os.path.relpath(path / 'packages.php', web),
                   APP_SERVICES_CACHE=os.path.relpath(path / 'services.php', web),
                   APP_ROUTES_CACHE=os.path.relpath(path / 'unused-routes.php', web),
                   APP_EVENTS_CACHE=os.path.relpath(path / 'unused-events.php', web),
                   VIEW_COMPILED_PATH=str(path / 'views'))
        (path / 'views').mkdir()
        (path / 'sessions').mkdir()
        php = os.environ.get('HYDROBOX_TEST_PHP', 'php')
        self.process = subprocess.Popen([php, str(ROOT / 'tests/support/api_web_bridge.php')],
            cwd=web, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding='utf-8', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        def read_lines():
            for line in self.process.stdout:
                self._lines.put(line)
            self._lines.put(None)
        self._line_thread = Thread(target=read_lines, daemon=True)
        self._line_thread.start()
        self._read_reply()
        self.server_thread = Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        return self

    @staticmethod
    def _certificate(path):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'HydroBox disposable test CA')])
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(datetime.utcnow() - timedelta(days=1))
                .not_valid_after(datetime.utcnow() + timedelta(days=1))
                .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
                .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),
                    x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), critical=False)
                .sign(key, hashes.SHA256()))
        (path / 'cert.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        (path / 'key.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        return str(path / 'cert.pem')  # Test-process trust only; no system CA store changes.

    def _read_reply(self):
        line = self._lines.get(timeout=15)
        if line is None:
            raise RuntimeError('Disposable Laravel bridge stopped.')
        response = json.loads(line)
        if response.get('ok') is not True:
            raise RuntimeError('Disposable bridge failure: ' + repr({key: response.get(key)
                for key in ('error_type', 'stage', 'source')}))
        return response

    def exchange(self, message):
        with self._exchange_lock:
            self.process.stdin.write(json.dumps(message) + '\n')
            self.process.stdin.flush()
            return self._read_reply()

    def close(self):
        self.command_release.set()
        if self.server_thread is not None:
            self.server.shutdown()
            self.server_thread.join(timeout=3)
        if self.server is not None:
            self.server.server_close()
        if self.process is not None:
            try:
                if self.process.poll() is None:
                    self.exchange({'operation': 'shutdown'})
                    self.process.wait(timeout=3)
            except (RuntimeError, OSError, queue.Empty, subprocess.TimeoutExpired):
                pass  # A failed startup/bridge still requires owner cleanup below.
            finally:
                if self.process.poll() is None:
                    self.process.kill()
                    self.process.wait(timeout=3)
                self.process.stdin.close()
                self.process.stdout.close()
                self._line_thread.join(timeout=3)
        if self.created:
            owned = run('docker', 'inspect', '-f', '{{ index .Config.Labels "hydrobox.test-marker" }}', self.name)
            if owned != self.marker or self.name != 'hydrobox-desktop-api-test-' + self.marker:
                raise RuntimeError('Ownership check failed; disposable container was preserved.')
            run('docker', 'rm', '-f', self.name)
            self.created = False
        if self.directory is not None:
            self.directory.cleanup()
