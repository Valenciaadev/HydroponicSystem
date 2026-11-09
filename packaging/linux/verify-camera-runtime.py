#!/usr/bin/env python3
"""Explicit installed recvonly check. No capture, sockets, credentials or state DB."""
import base64
from datetime import datetime, timezone
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import sys


APP = Path('/usr/lib/hydrobox-desktop/app')
DOC = Path(__file__).resolve().parent


def verify():
    if sys.platform != 'linux' or sys.version_info[:2] != (3, 10):
        return {'status': 'unsupported_python'}, 2
    libc = os.confstr('CS_GNU_LIBC_VERSION') or ''
    match = re.fullmatch(r'glibc ([0-9]+)\.([0-9]+)', libc)
    if (match is None or tuple(map(int, match.groups())) < (2, 34)
            or platform.machine() not in ('aarch64', 'x86_64')):
        return {'status': 'unsupported_platform'}, 2
    pins = {}
    for line in (DOC / 'camera-receiver.txt').read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        match = re.fullmatch(r'([A-Za-z0-9_-]+)==([0-9A-Za-z.]+)', line)
        if match is None or match[1] in pins:
            return {'status': 'invalid_manifest'}, 2
        pins[match[1]] = match[2]
    if not pins:
        return {'status': 'invalid_manifest'}, 2
    missing, mismatched = [], []
    for name, expected in pins.items():
        try:
            version = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            missing.append(name)
        else:
            if version != expected:
                mismatched.append(name)
    if missing or mismatched:
        return {'status': 'dependency_mismatch', 'missing': missing, 'mismatched': mismatched}, 2

    # Exercise the installed modules, never a checkout accidentally on sys.path.
    sys.path.insert(0, str(APP))
    from services import camera_local_decoder
    if Path(camera_local_decoder.__file__).resolve() != APP / 'services/camera_local_decoder.py':
        return {'status': 'unexpected_decoder_origin'}, 2
    import aiortc  # Loads the optional receiver; no peer, media track or network.
    import av
    from PyQt5.QtCore import QT_VERSION_STR
    if aiortc.__version__ != pins['aiortc'] or av.__version__ != pins['av']:
        return {'status': 'unexpected_dependency_origin'}, 2
    fixture = json.loads((DOC / 'camera-synthetic-h264.json').read_text(encoding='ascii'))
    if fixture['schema'] != 'hydrobox.test.h264/1':
        return {'status': 'invalid_fixture'}, 2
    sample = fixture['frames'][0]
    now = datetime.now(timezone.utc)
    decoder = camera_local_decoder.LocalH264Decoder(now_utc=lambda: now)
    try:
        decoder.feed(sample['sequence'], now, base64.b64decode(sample['payload'], validate=True))
        frame, state = decoder.frames.take()
        if frame is None or state != 'live' or (frame.width, frame.height) != (1280, 720):
            return {'status': 'synthetic_decode_failed'}, 2
    finally:
        decoder.close()
    if decoder.frames.take() != (None, 'closed'):
        return {'status': 'decoder_cleanup_failed'}, 2
    if any(name == 'hydrobox_edge' or name.startswith('hydrobox_edge.') for name in sys.modules):
        return {'status': 'unexpected_edge_import'}, 2
    return {'status': 'ok', 'check': 'installed-recvonly-synthetic',
            'python': platform.python_version(), 'libc': libc, 'architecture': platform.machine(),
            'qt': QT_VERSION_STR, 'pinned_dependencies': len(pins),
            'synthetic_frame': {'width': 1280, 'height': 720}}, 0


if __name__ == '__main__':
    try:
        document, result = verify()
    except Exception:
        # Import/loader diagnostics may contain private paths; fixed code only.
        document, result = {'status': 'runtime_check_failed'}, 2
    print(json.dumps(document, sort_keys=True))
    raise SystemExit(result)
