"""Disposable composed camera process: synthetic H264 and counted remote viewer."""
import asyncio
import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
from threading import Event
from unittest.mock import patch


def main():
    uid, auth_path, media_path, fixture_path, *options = sys.argv[1:]
    if len(options) != len(set(options)) or any(option not in ('offline', 'gst', 'hold-gst', 'local-profile', 'nv12') for option in options):
        raise ValueError('invalid fixture mode')
    if 'nv12' in options and 'gst' not in options:
        raise ValueError('NV12 fixture requires synthetic native capture')
    capture_format = 'nv12' if 'nv12' in options else 'mjpeg'
    if 'hold-gst' in options and 'gst' not in options:
        raise ValueError('loader barrier requires synthetic native capture')
    if 'local-profile' in options and not {'offline', 'gst'}.issubset(options):
        raise ValueError('local profile fixture requires offline synthetic GStreamer')
    os.setgroups([])
    os.setgid(0)
    os.setuid(int(uid))
    from hydrobox_edge.adapters.simulation import SystemClock
    from hydrobox_edge.camera.composition import CameraAssembly
    from hydrobox_edge.camera.config import CameraConfig
    from hydrobox_edge.camera.domain import CameraDemand, EncodedFrame, TransientCameraError
    from hydrobox_edge.camera.simulation import FakeControlPlane

    class Capture:
        opened = closed = sequence = 0
        async def open(self):
            self.opened += 1
        async def read(self):
            await asyncio.sleep(1/30)
            self.sequence += 1
            return EncodedFrame(self.sequence, datetime.now(timezone.utc), payload)
        async def close(self):
            self.closed += 1

    class Publisher:
        published = opened = closed = 0
        async def open(self, _grant):
            self.opened += 1
        async def publish(self, _frame):
            self.published += 1  # no frame list, no network or device
        async def close(self):
            self.closed += 1

    class OfflineControlPlane:
        calls = 0
        async def current_demand(self):
            self.calls += 1
            raise TransientCameraError('synthetic remote API unavailable')

    payload = base64.b64decode(json.loads(Path(fixture_path).read_text())['frames'][0]['payload'])

    # Only the source is replaced: the production JPEG -> x264 -> parser ->
    # bounded appsink adapter remains real. A nonexistent path is never opened.
    native_pipelines = []
    native_loading, native_release = Event(), Event()
    if 'hold-gst' not in options:
        native_release.set()
    if 'gst' in options:
        from hydrobox_edge.camera import gstreamer_capture as native
        class Pipeline:
            def __init__(self, real):
                self.real = real
            def __getattr__(self, key):
                return getattr(self.real, key)
            def get_by_name(self, name):
                if name == 'capture_src':
                    class Source:
                        def set_property(self, key, value):
                            if (key, value) != ('device', synthetic_device):
                                raise RuntimeError('unexpected source property')
                    return Source()
                return self.real.get_by_name(name)
        class SyntheticBackend(native._GstCapture):
            def open(self):
                # Production loads GI in its serialized capture worker. READY
                # describes the listener, never a synchronous plugin import.
                native_loading.set()
                if not native_release.wait(10):
                    raise RuntimeError('synthetic loader barrier not released')
                gst = native._load_gst()
                if gst.version()[:2] != (1, 20):
                    raise RuntimeError('synthetic fixture requires GStreamer 1.20')
                parse = gst.parse_launch
                def synthetic_graph(text):
                    source = 'v4l2src name=capture_src do-timestamp=true ! '
                    if text != native.capture_pipeline(capture_format) or text.count(source) != 1:
                        raise RuntimeError('unexpected production graph')
                    substitute = 'videotestsrc name=capture_src is-live=true do-timestamp=true ! '
                    text = text.replace(source, substitute + ('jpegenc ! ' if capture_format == 'mjpeg' else ''), 1)
                    if 'v4l2src' in text:
                        raise RuntimeError('physical source forbidden in fixture')
                    real = parse(text)
                    native_pipelines.append(real)
                    return Pipeline(real)
                with patch.object(gst, 'parse_launch', side_effect=synthetic_graph):
                    super().open()
        synthetic_device = ('/dev/v4l/by-id/hydrobox-synthetic-must-not-exist'
                            if 'local-profile' in options else '/dev/hydrobox-synthetic-must-not-exist')
        class LiveCapture:
            opened = closed = 0
            def __init__(self, device_path=synthetic_device, *, clock=None, capture_format=capture_format):
                if device_path != synthetic_device:
                    raise ValueError('unexpected fixture capture selection')
                self.real = native.GStreamerCapture(device_path,
                    clock=clock or SystemClock(), capture_format=capture_format, backend_factory=SyntheticBackend)
            async def open(self):
                await self.real.open()
                self.opened += 1
            async def read(self):
                return await self.real.read()
            async def close(self):
                await self.real.close()
                self.closed += 1

    async def run():
        config = CameraConfig.from_environment({'HYDROBOX_CAMERA_ENABLED': 'true',
            'HYDROBOX_CAMERA_ENVIRONMENT': 'test', 'HYDROBOX_CAMERA_ADAPTER': 'fake',
            'HYDROBOX_CAMERA_SITE_ID': 'site_test', 'HYDROBOX_CAMERA_DEVICE_ID': 'edge_test',
            'HYDROBOX_CAMERA_POLL_SECONDS': '.1', 'HYDROBOX_CAMERA_LOCAL_PREVIEW_SOCKET': media_path,
            'HYDROBOX_CAMERA_LOCAL_VIEWER_UIDS': '0', 'HYDROBOX_CAMERA_LOCAL_AUTH_SOCKET': auth_path,
            'HYDROBOX_CAMERA_LOCAL_AUTH_SERVER_UID': '0'})
        demand = CameraDemand(1, 'https://relay.example.invalid/whip', 'synthetic-remote-grant-1234',
                              datetime.now(timezone.utc)+timedelta(minutes=5))
        capture, publisher = LiveCapture() if 'gst' in options else Capture(), Publisher()
        control = OfflineControlPlane() if 'offline' in options else FakeControlPlane([demand])
        assembly = CameraAssembly(config, control_plane=control,
                                  capture=capture, publisher=publisher, clock=SystemClock())
        if 'local-profile' in options:
            from dataclasses import replace
            from hydrobox_edge.camera import local_runtime
            config = replace(config, adapter='local', capture_device=synthetic_device, capture_format=capture_format)
            with patch.object(local_runtime, 'GStreamerCapture', LiveCapture):
                assembly = local_runtime.local_camera_assembly(config)
            capture, publisher, control = assembly._capture, assembly._publisher, assembly._control
        stop = asyncio.Event()
        running = asyncio.create_task(assembly.run(stop))
        reader = asyncio.StreamReader(limit=4096)
        transport, _ = await asyncio.get_running_loop().connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(reader), sys.stdin)
        try:
            while assembly.runtime is None:
                if running.done():
                    running.result()
                    raise RuntimeError('fixture camera did not start')
                await asyncio.sleep(.005)
            print('READY', flush=True)
            while True:
                line = await reader.readline()
                if not line:
                    break
                command = json.loads(line)
                if command == {'op': 'release-gst'} and 'hold-gst' in options:
                    native_release.set()
                elif command != {'op': 'status'}:
                    raise ValueError('invalid fixture command')
                print(json.dumps({'local': assembly.local_media.active_sessions, 'capture_format': capture_format,
                    'published': getattr(publisher, 'published', 0), 'capture_opens': capture.opened,
                    'publisher_opens': getattr(publisher, 'opened', 0),
                    'remote_polls': getattr(control, 'calls', 0),
                    'native_pipelines': len(native_pipelines),
                    'native_loading': native_loading.is_set(),
                    'capture_closes': capture.closed, 'publisher_closes': getattr(publisher, 'closed', 0)}), flush=True)
        finally:
            transport.close()
            native_release.set()
            stop.set()
            await running

    asyncio.run(run())


if __name__ == '__main__':
    main()
