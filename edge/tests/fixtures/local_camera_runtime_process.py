"""Disposable composed camera process: synthetic H264 and counted remote viewer."""
import asyncio
import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys


def main():
    uid, auth_path, media_path, fixture_path, *options = sys.argv[1:]
    if options not in ([], ['offline']):
        raise ValueError('invalid fixture mode')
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

    async def run():
        config = CameraConfig.from_environment({'HYDROBOX_CAMERA_ENABLED': 'true',
            'HYDROBOX_CAMERA_ENVIRONMENT': 'test', 'HYDROBOX_CAMERA_ADAPTER': 'fake',
            'HYDROBOX_CAMERA_SITE_ID': 'site_test', 'HYDROBOX_CAMERA_DEVICE_ID': 'edge_test',
            'HYDROBOX_CAMERA_POLL_SECONDS': '.1', 'HYDROBOX_CAMERA_LOCAL_PREVIEW_SOCKET': media_path,
            'HYDROBOX_CAMERA_LOCAL_VIEWER_UIDS': '0', 'HYDROBOX_CAMERA_LOCAL_AUTH_SOCKET': auth_path,
            'HYDROBOX_CAMERA_LOCAL_AUTH_SERVER_UID': '0'})
        demand = CameraDemand(1, 'https://relay.example.invalid/whip', 'synthetic-remote-grant-1234',
                              datetime.now(timezone.utc)+timedelta(minutes=5))
        capture, publisher = Capture(), Publisher()
        control = OfflineControlPlane() if options else FakeControlPlane([demand])
        assembly = CameraAssembly(config, control_plane=control,
                                  capture=capture, publisher=publisher, clock=SystemClock())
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
                if json.loads(line) != {'op': 'status'}:
                    raise ValueError('invalid fixture command')
                print(json.dumps({'local': assembly.local_media.active_sessions,
                    'published': publisher.published, 'capture_opens': capture.opened,
                    'publisher_opens': publisher.opened,
                    'remote_polls': getattr(control, 'calls', 0),
                    'capture_closes': capture.closed, 'publisher_closes': publisher.closed}), flush=True)
        finally:
            transport.close()
            stop.set()
            await running

    asyncio.run(run())


if __name__ == '__main__':
    main()
