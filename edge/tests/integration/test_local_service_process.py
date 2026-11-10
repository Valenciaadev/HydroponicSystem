"""Actual CLI, distinct Linux UIDs, real scrypt/SQLite/IPC; no hardware/network."""
import json
import os
from pathlib import Path
import select
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

from hydrobox_edge.adapters.local_admin_client import LocalAdminClient
from tests.unit.test_local_service_profile import values
from tests.unit.test_local_recovery import PASSWORD


SERVICE_UID, VIEWER_UID, SHARED_GID = 10001, 10002, 10003


@unittest.skipUnless(sys.platform == 'linux' and getattr(os, 'geteuid', lambda: -1)() == 0,
                     'disposable Linux root required only to assign distinct kernel UIDs')
class LocalServiceProcessTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='hb-svc-')
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.root.chmod(0o755)
        self.config = values(self.root)
        self.service = None
        self.viewers = []
        self.addCleanup(self.close_processes)
        edge = Path(__file__).resolve().parents[2]
        public = self.root/'source'
        shutil.copytree(edge/'src', public, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        shutil.copyfile(edge.parent/'services'/'local_read_client.py', public/'local_client.py')
        shutil.copyfile(edge/'tests'/'fixtures'/'local_recovery_viewer.py', public/'viewer.py')
        self.public = public
        for name, mode in [('state', 0o700), ('admin', 0o700), ('read', 0o2750)]:
            path = self.root/name
            path.mkdir()
            os.chown(path, SERVICE_UID, SHARED_GID)
            path.chmod(mode)
        self.admin_path = self.root/'admin'/'admin.sock'
        self.read_path = self.root/'read'/'read.sock'

    def start_service(self):
        environment = {key: value for key, value in os.environ.items() if not key.startswith('HYDROBOX_')}
        environment.update(self.config, PYTHONPATH=os.pathsep.join(
            (str(self.public), os.environ.get('PYTHONPATH', ''))), PYTHONDONTWRITEBYTECODE='1')
        self.service_environment = environment
        self.service = subprocess.Popen([sys.executable, '-B', '-m', 'hydrobox_edge', '--run-local-recovery'],
            env=environment, cwd=self.public, user=SERVICE_UID, group=SHARED_GID, extra_groups=[],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.wait_for(self.admin_path.exists)

    def wait_for(self, predicate):
        deadline = time.monotonic()+8
        while not predicate():
            if self.service.poll() is not None:
                self.fail('preparation CLI exited before its IPC was ready')
            if time.monotonic() >= deadline:
                self.fail('preparation CLI did not expose its IPC in time')
            time.sleep(.01)

    def stop_service(self):
        self.service.send_signal(signal.SIGTERM)
        stdout, stderr = self.service.communicate(timeout=8)
        self.assertEqual(self.service.returncode, 0, 'CLI failed to drain on SIGTERM')
        self.assertNotIn(PASSWORD, stdout+stderr)
        self.assertFalse(self.admin_path.exists())
        self.assertFalse(self.read_path.exists())

    def viewer(self):
        process = subprocess.Popen([sys.executable, '-B', str(self.public/'viewer.py'),
            str(self.public/'local_client.py'), str(self.read_path), str(SERVICE_UID)],
            cwd=self.public, user=VIEWER_UID, group=SHARED_GID, extra_groups=[],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.viewers.append(process)
        return process

    def exchange(self, viewer, request):
        viewer.stdin.write(json.dumps(request)+'\n')
        viewer.stdin.flush()
        self.assertTrue(select.select([viewer.stdout], [], [], 8)[0], 'viewer response deadline exceeded')
        return json.loads(viewer.stdout.readline())

    def close_processes(self):
        for process in self.viewers + ([self.service] if self.service is not None else []):
            if process.poll() is None:
                process.terminate()
            try:
                process.communicate(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate(timeout=3)

    def test_cli_provision_readonly_restart_and_no_fabricated_telemetry(self):
        self.start_service()
        self.assertFalse(self.read_path.exists(), 'no credential must expose no reader')
        admin = LocalAdminClient(self.admin_path, SERVICE_UID)
        try:
            self.assertIsNone(admin.status())
            receipt = admin.provision(PASSWORD, expected_generation=None)
        finally:
            admin.close()
        self.wait_for(self.read_path.exists)
        viewer = self.viewer()
        principal = self.exchange(viewer, {'op': 'login', 'password': PASSWORD})
        self.assertNotIn('actuators.local.control', principal['scopes'])
        self.assertEqual(self.exchange(viewer, {'op': 'snapshot'}), {'sensors': 6, 'live': False})
        duplicate = subprocess.run([sys.executable, '-B', '-m', 'hydrobox_edge', '--run-local-recovery'],
            env=self.service_environment, cwd=self.public, user=SERVICE_UID, group=SHARED_GID, extra_groups=[],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=8)
        self.assertEqual(duplicate.returncode, 2, 'same SQLite must retain one owner')
        self.assertNotIn(PASSWORD, duplicate.stdout+duplicate.stderr)
        self.assertFalse(self.exchange(viewer, {'op': 'snapshot'})['live'])
        self.stop_service()
        self.start_service()
        self.wait_for(self.read_path.exists)
        admin = LocalAdminClient(self.admin_path, SERVICE_UID)
        try:
            self.assertEqual(admin.status(), receipt.generation)
        finally:
            admin.close()
        self.assertIn('error', self.exchange(viewer, {'op': 'snapshot'}), 'old session cannot revive')
        fresh = self.viewer()
        self.assertIn('scopes', self.exchange(fresh, {'op': 'login', 'password': PASSWORD}))
        self.assertFalse(self.exchange(fresh, {'op': 'snapshot'})['live'])
        self.stop_service()
        with sqlite3.connect(self.root/'state'/'edge.sqlite3') as database:
            tables = {row[0] for row in database.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertIn('journal', tables)
            self.assertEqual(database.execute('SELECT COUNT(*) FROM journal WHERE event_type LIKE ?',
                                             ('command.%',)).fetchone()[0], 0)
        self.assertEqual((self.root/'state'/'edge.sqlite3').stat().st_mode & 0o777, 0o600)

    def test_idle_camera_cli_stops_independently_without_loading_gstreamer(self):
        camera_uid = 10004
        auth_path, media_path = self.root/'auth'/'auth.sock', self.root/'media'/'preview.sock'
        for path, uid in ((auth_path.parent, SERVICE_UID), (media_path.parent, camera_uid)):
            path.mkdir()
            os.chown(path, uid, SHARED_GID)
            path.chmod(0o2750)
        self.config.update(HYDROBOX_EDGE_LOCAL_CAMERA_AUTH_SOCKET=str(auth_path),
                           HYDROBOX_EDGE_LOCAL_CAMERA_SERVICE_UID=str(camera_uid))
        self.start_service()
        admin = LocalAdminClient(self.admin_path, SERVICE_UID)
        try:
            self.assertIsNone(admin.status())
            admin.provision(PASSWORD, expected_generation=None)
        finally:
            admin.close()
        self.wait_for(auth_path.exists)
        environment = {key: value for key, value in self.service_environment.items()
                       if not key.startswith('HYDROBOX_')}
        environment.update(HYDROBOX_CAMERA_ENABLED='true', HYDROBOX_CAMERA_ENVIRONMENT='test',
            HYDROBOX_CAMERA_ADAPTER='local', HYDROBOX_CAMERA_SITE_ID='site_test',
            HYDROBOX_CAMERA_DEVICE_ID='edge_test',
            HYDROBOX_CAMERA_CAPTURE_DEVICE='/dev/v4l/by-id/hydrobox-test-must-not-exist',
            HYDROBOX_CAMERA_LOCAL_PREVIEW_SOCKET=str(media_path),
            HYDROBOX_CAMERA_LOCAL_VIEWER_UIDS=str(VIEWER_UID),
            HYDROBOX_CAMERA_LOCAL_AUTH_SOCKET=str(auth_path),
            HYDROBOX_CAMERA_LOCAL_AUTH_SERVER_UID=str(SERVICE_UID))
        # Real CLI/event loop/signals. Deny GI so idle capture would fail the
        # process if it tried to load GStreamer without an authenticated viewer.
        command = "import sys; sys.modules['gi']=None; from hydrobox_edge.camera_main import main; sys.exit(main(['--run-local-preview']))"
        camera = subprocess.Popen([sys.executable, '-B', '-c', command], env=environment,
            cwd=self.public, user=camera_uid, group=SHARED_GID, extra_groups=[],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.viewers.append(camera)
        self.wait_for(media_path.exists)
        self.assertIsNone(camera.poll())
        camera.send_signal(signal.SIGTERM)
        stdout, stderr = camera.communicate(timeout=8)
        self.assertEqual(camera.returncode, 0, stderr)
        self.assertNotIn(PASSWORD, stdout+stderr)
        self.assertFalse(media_path.exists())
        self.assertTrue(auth_path.exists())
        self.assertIsNone(self.service.poll())
        self.stop_service()
        self.assertFalse(auth_path.exists())
