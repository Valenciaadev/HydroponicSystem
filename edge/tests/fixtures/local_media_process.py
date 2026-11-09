"""Disposable subprocess for the Linux role fixture; never a deployed entrypoint."""
import asyncio
import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys


def main():
    # Fixture starts as container root, then runs media under a DIFFERENT UID.
    uid, auth_path, media_path, frame_path = sys.argv[1:]
    os.setgroups([])
    os.setgid(0)
    os.setuid(int(uid))
    from hydrobox_edge.camera.domain import EncodedFrame
    from hydrobox_edge.camera.local_auth_client import UnixLocalCameraAuthClient
    from hydrobox_edge.camera.unix_local_media import UnixLocalMediaServer

    async def run():
        boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        auth = UnixLocalCameraAuthClient(path=Path(auth_path), server_uid=0,
            site_key='university-lab', device_key='edge_main')
        server = UnixLocalMediaServer(path=Path(media_path), allowed_uids=frozenset({0}),
            auth_client=auth, boot_id=boot, site_key='university-lab', device_key='edge_main')
        frames = json.loads(Path(frame_path).read_text())['frames']
        reader = asyncio.StreamReader(limit=4096)
        transport, _ = await asyncio.get_running_loop().connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(reader), sys.stdin)
        try:
            await server.start()
            print('READY', flush=True)
            while True:
                line = await reader.readline()
                if not line:
                    break
                command = json.loads(line)
                if command['op'] == 'emit':
                    index = command['index']
                    server.offer(EncodedFrame(command['sequence'], datetime.now(timezone.utc),
                                              base64.b64decode(frames[index]['payload'])))
                elif command['op'] != 'status':
                    raise ValueError('invalid fixture operation')
                print(json.dumps({'active': server.active_sessions}), flush=True)
        finally:
            transport.close()
            await server.close()

    asyncio.run(run())


if __name__ == '__main__':
    main()
