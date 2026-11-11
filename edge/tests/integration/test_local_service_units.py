"""Validate the actual unit/templates in a disposable systemd root, never PID1."""
import os
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


def _candidate_warnings(stderr, units):
    """systemd also checks host dependencies; retain diagnostics for OUR units."""
    names = ('hydrobox-camera.service', 'hydrobox-edge.service')
    prefixes = tuple(prefix for name in names for prefix in (str(units/name)+':', name+':'))
    return '\n'.join(line for line in stderr.splitlines() if line.startswith(prefixes))


@unittest.skipUnless(sys.platform == 'linux' and getattr(os, 'geteuid', lambda: -1)() == 0
                     and shutil.which('systemd-analyze') and shutil.which('systemd-sysusers'),
                     'isolated root and systemd tools required')
class LocalServiceUnitTests(unittest.TestCase):
    def test_camera_device_ready_dropin_orders_the_existing_by_id_without_new_permissions(self):
        candidate = Path(__file__).resolve().parents[2]/'deploy'/'local-recovery'
        with tempfile.TemporaryDirectory(prefix='hb-camera-device-unit-') as directory:
            units = Path(directory)
            device_path = '/dev/v4l/by-id/usb-HydroBox_TEST_ONLY-video-index0'
            escaped = subprocess.run(['systemd-escape', '--path', '--suffix=device', device_path],
                                     check=True, capture_output=True, text=True, timeout=10).stdout.strip()
            # Actual systemd escaping, not a hand-written approximation.
            self.assertIn('\\x2d', escaped)
            source = (candidate/'hydrobox-camera.service').read_text()
            (units/'hydrobox-camera.service').write_text(source)
            (units/'hydrobox-edge.service').write_text('[Service]\nExecStart=/bin/true\n')
            dropins = units/'hydrobox-camera.service.d'
            dropins.mkdir()
            binding = (candidate/'camera-device-ready.conf.example').read_text().replace(
                '<verified-escaped-camera-device-unit>', escaped)
            (dropins/'device-ready.conf').write_text(binding)
            checked = subprocess.run(['systemd-analyze', '--man=no', 'verify',
                                      str(units/'hydrobox-camera.service')],
                                     capture_output=True, text=True, timeout=15)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertNotIn('Unknown', _candidate_warnings(checked.stderr, units))
            self.assertNotIn('Invalid', _candidate_warnings(checked.stderr, units))
            # Prove that verify actually loaded THIS drop-in, not only the base.
            with (dropins/'device-ready.conf').open('a') as malformed:
                malformed.write('\nHydroBoxInvalidDeviceSetting=1\n')
            rejected = subprocess.run(['systemd-analyze', '--man=no', 'verify',
                                       str(units/'hydrobox-camera.service')],
                                      capture_output=True, text=True, timeout=15)
            self.assertIn('HydroBoxInvalidDeviceSetting', rejected.stderr)
            self.assertIn('Unknown', rejected.stderr)
            # The binding cannot widen or replace the separate device permission.
            self.assertNotIn('DeviceAllow=', binding)
            self.assertNotIn('ExecStart=', binding)
            rule = (candidate/'99-hydrobox-camera.rules.example').read_text()
            self.assertNotIn('RUN+=', rule)
            self.assertNotIn('MODE=', rule)
            self.assertNotIn('GROUP=', rule)
            self.assertIn('ENV{ID_SERIAL}=="<verified-camera-id-serial>"', rule)

    def test_camera_unit_and_allocated_role_keep_core_state_private(self):
        candidate = Path(__file__).resolve().parents[2]/'deploy'/'local-recovery'
        with tempfile.TemporaryDirectory(prefix='hb-camera-unit-') as directory:
            root = Path(directory)
            root.chmod(0o755)
            units = root/'etc'/'systemd'/'system'
            units.mkdir(parents=True)
            (root/'etc'/'passwd').write_text('root:x:0:0:root:/root:/bin/sh\n')
            (root/'etc'/'group').write_text('root:x:0:\nvideo:x:44:\n')
            executable = root/'opt'/'hydrobox-edge'/'venv'/'bin'/'python'
            executable.parent.mkdir(parents=True)
            executable.write_text('#!/bin/sh\nexit 99\n')
            executable.chmod(0o755)
            (units/'hydrobox-edge.service').write_text(
                (candidate/'hydrobox-edge.service').read_text().replace(
                    '/opt/hydrobox-edge/venv/bin/python', str(executable)))
            shutil.copyfile(candidate/'hydrobox-camera.service', units/'hydrobox-camera.service')
            for name in ('hydrobox-edge.sysusers.conf', 'hydrobox-camera.sysusers.conf'):
                subprocess.run(['systemd-sysusers', '--root='+str(root), str(candidate/name)],
                               check=True, capture_output=True, timeout=15)
            checked = subprocess.run(['systemd-analyze', '--man=no', 'verify',
                                      str(units/'hydrobox-camera.service')],
                                     capture_output=True, text=True, timeout=15)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            # Unknown unit directives can be warnings with exit=0; fail those too.
            self.assertNotIn('Unknown', _candidate_warnings(checked.stderr, units))
            # A real malformed candidate must still be caught even when unrelated
            # host warnings are present (e.g. snapd RestartMode on systemd249).
            with (units/'hydrobox-camera.service').open('a') as invalid:
                invalid.write('\n[Service]\nHydroBoxInvalidSetting=1\n')
            malformed = subprocess.run(['systemd-analyze', '--man=no', 'verify',
                                        str(units/'hydrobox-camera.service')],
                                       capture_output=True, text=True, timeout=15)
            combined = malformed.stderr + "/lib/systemd/system/snapd.service:23: Unknown key name 'RestartMode'\n"
            own = _candidate_warnings(combined, units)
            self.assertIn('HydroBoxInvalidSetting', own)
            self.assertIn('Unknown', own)
            self.assertNotIn('snapd.service', own)
            users = {line.split(':')[0]: int(line.split(':')[2])
                     for line in (root/'etc'/'passwd').read_text().splitlines()}
            group = int(next(line.split(':')[2] for line in (root/'etc'/'group').read_text().splitlines()
                             if line.startswith('hydrobox-local:')))
            edge_uid, camera_uid = users['hydrobox-edge'], users['hydrobox-camera']
            self.assertNotEqual(edge_uid, camera_uid)
            self.assertNotIn(0, (edge_uid, camera_uid))
            # CI's checkout ancestors may be runner-private. Give the dropped UID
            # a disposable readable copy instead of changing checkout/host modes.
            source = root/'src'
            source.mkdir()
            source.chmod(0o755)
            shutil.copytree(candidate.parents[1]/'src'/'hydrobox_edge', source/'hydrobox_edge',
                            ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            media, state, admin = root/'preview', root/'state', root/'admin'
            media.mkdir(mode=0o750)
            media.chmod(0o750)
            os.chown(media, camera_uid, group)
            for private in (state, admin):
                private.mkdir(mode=0o700)
                os.chown(private, edge_uid, group)
            # Exercise kernel permissions and the actual endpoint under the new UID.
            # This does NOT execute a unit, access GI/V4L2 or model PID1 sandboxing.
            code = '''
import asyncio, json, os, pathlib, stat, sys
from hydrobox_edge.adapters.unix_local_read import UnixLocalEndpoint
async def run():
    media, state, admin = map(pathlib.Path, sys.argv[1:])
    for private in (state, admin):
        try:
            list(private.iterdir())
        except PermissionError:
            pass
        else:
            raise AssertionError('camera can inspect private Core state')
    path = media/'preview.sock'
    server = UnixLocalEndpoint(path=path, allowed_uids=frozenset({os.geteuid()}))
    await server.start()
    try:
        details = path.stat()
        assert details.st_uid == os.geteuid()
        assert details.st_gid == media.stat().st_gid
        assert stat.S_IMODE(details.st_mode) == 0o660
    finally:
        await server.close()
    assert not path.exists()
    print(json.dumps({'role': 'camera', 'core_state': 'denied', 'ipc': 'created-and-cleaned'}))
asyncio.run(run())
'''
            result = subprocess.run([sys.executable, '-B', '-c', code, str(media), str(state), str(admin)],
                                    user=camera_uid, group=group, extra_groups=[],
                                    cwd=root, env={**os.environ, 'PYTHONPATH': str(source)},
                                    capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['core_state'], 'denied')
            self.assertFalse((media/'preview.sock').exists())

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
