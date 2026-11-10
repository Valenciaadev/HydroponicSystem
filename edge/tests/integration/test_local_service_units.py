"""Validate the actual unit/templates in a disposable systemd root, never PID1."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(sys.platform == 'linux' and getattr(os, 'geteuid', lambda: -1)() == 0
                     and shutil.which('systemd-analyze') and shutil.which('systemd-sysusers'),
                     'isolated root and systemd tools required')
class LocalServiceUnitTests(unittest.TestCase):
    def test_unit_and_runtime_permissions_in_disposable_root(self):
        candidate = Path(__file__).resolve().parents[2]/'deploy'/'local-recovery'
        with tempfile.TemporaryDirectory(prefix='hb-units-') as directory:
            root = Path(directory)
            root.chmod(0o755)
            units = root/'etc'/'systemd'/'system'
            units.mkdir(parents=True)
            (root/'etc'/'passwd').write_text('root:x:0:0:root:/root:/bin/sh\n')
            (root/'etc'/'group').write_text('root:x:0:\n')
            # Stub is only for executable-existence validation; never executed.
            executable = root/'opt'/'hydrobox-edge'/'venv'/'bin'/'python'
            executable.parent.mkdir(parents=True)
            executable.write_text('#!/bin/sh\nexit 99\n')
            executable.chmod(0o755)
            # systemd 249 cannot verify --root. Change ONLY the executable path
            # in a temporary unit, so the host-independent candidate can be
            # parsed against the real Ubuntu units. No daemon is started.
            (units/'hydrobox-edge.service').write_text(
                (candidate/'hydrobox-edge.service').read_text().replace(
                    '/opt/hydrobox-edge/venv/bin/python', str(executable)))
            dropins = units/'hydrobox-edge.service.d'
            dropins.mkdir()
            shutil.copyfile(candidate/'camera-auth.conf', dropins/'camera-auth.conf')
            for command in (
                ['systemd-sysusers', '--root='+str(root), str(candidate/'hydrobox-edge.sysusers.conf')],
                ['systemd-analyze', '--man=no', 'verify', str(units/'hydrobox-edge.service')],
            ):
                result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)
            uid = int(next(line.split(':')[2] for line in (root/'etc'/'passwd').read_text().splitlines()
                           if line.startswith('hydrobox-edge:')))
            gid = int(next(line.split(':')[2] for line in (root/'etc'/'group').read_text().splitlines()
                           if line.startswith('hydrobox-local:')))
            # Model systemd-owned RuntimeDirectory creation, then execute the
            # exact ExecStartPre chmod commands under the real service UID.
            admin_parent, reader = root/'hydrobox-edge-admin', root/'hydrobox-edge-read'
            admin = admin_parent/'private'
            auth = root/'hydrobox-edge-camera-auth'
            for path in (admin_parent, reader, auth):
                path.mkdir(mode=0o750)
                os.chown(path, uid, gid)
            content = (candidate/'hydrobox-edge.service').read_text() + (candidate/'camera-auth.conf').read_text()
            for command in content.splitlines():
                if command.startswith('ExecStartPre='):
                    arguments = command.split('=', 1)[1].split()
                    arguments[-1] = str(root/Path(arguments[-1]).relative_to('/run'))
                    subprocess.run(arguments, check=True, timeout=5, user=uid, group=gid, extra_groups=[])
            self.assertEqual(admin.stat().st_mode & 0o7777, 0o700)
            self.assertEqual(reader.stat().st_mode & 0o7777, 0o750)
            self.assertEqual(auth.stat().st_mode & 0o7777, 0o750)
            self.assertNotEqual(admin.stat().st_uid, 0)
            self.assertEqual(admin.stat().st_uid, reader.stat().st_uid)
            self.assertEqual(admin.stat().st_gid, reader.stat().st_gid)
