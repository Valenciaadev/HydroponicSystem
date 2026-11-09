"""Opt-in MEDIA producer in the existing camera process. No capture or Core DB.

Capture calls offer/active_sessions without I/O or waiting on a viewer. Each
viewer owns at most one pending AU, independent auth renewal and bounded drain.
Runtime/CLI do not construct this adapter yet; all paths/UIDs are explicit.
"""
import asyncio
from dataclasses import dataclass, field
from datetime import timezone
import math
import re
import time
from uuid import UUID

from ..adapters.unix_local_read import LocalIPCError, UnixLocalEndpoint, _peer_uid
from .domain import EncodedFrame
from .local_auth_client import LocalCameraAuthError, RPC_SECONDS
from .local_media_protocol import MAX_PAYLOAD, InvalidLocalFrame, decode_watch, encode_header


@dataclass
class _Viewer:
    lease: object = field(repr=False)
    frame: EncodedFrame | None = field(default=None, repr=False)
    changed: asyncio.Event = field(default_factory=asyncio.Event, repr=False)
    dropped: int = 0

    def offer(self, frame):
        if self.frame is not None:
            self.dropped += 1
        self.frame = frame
        self.changed.set()

    def clear(self):
        self.frame = None
        self.changed.set()


class UnixLocalMediaServer(UnixLocalEndpoint):
    """Owns its auth client/streams, never the capture or remote publisher."""
    def __init__(self, *, path, allowed_uids, auth_client, boot_id, site_key, device_key, monotonic=None):
        try:
            if (type(boot_id) is not str or str(UUID(boot_id)) != boot_id
                    or any(type(key) is not str or not re.fullmatch(r'[a-z][a-z0-9_-]{2,63}', key)
                           for key in (site_key, device_key))):
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError('invalid local media scope') from None
        super().__init__(path=path, allowed_uids=allowed_uids, io_timeout=RPC_SECONDS)
        self._auth, self._boot = auth_client, boot_id
        self._site, self._device = site_key, device_key
        self._monotonic = monotonic or time.monotonic
        self._auth_lock = asyncio.Lock()  # at most the four admitted stream owners
        self._viewers = {}
        self._used = False
        self._close_task = None

    async def start(self):
        if self._used:
            raise LocalIPCError()
        self._used = True
        await super().start()

    def _now(self):
        now = self._monotonic()
        if type(now) not in (float, int) or not math.isfinite(now) or now < 0:
            raise InvalidLocalFrame()
        return now

    @property
    def active_sessions(self):
        if self._closing:
            return 0
        return sum(self._auth.authorized(viewer.lease) for viewer in self._viewers.values())

    def offer(self, frame):
        if (type(frame) is not EncodedFrame or frame.content_type != 'video/h264'
                or type(frame.payload) is not bytes or not 1 <= len(frame.payload) <= MAX_PAYLOAD):
            raise InvalidLocalFrame()
        if self._closing:
            return
        for viewer in self._viewers.values():
            if self._auth.authorized(viewer.lease):
                viewer.offer(frame)
            else:
                viewer.clear()

    def clear(self):
        for viewer in self._viewers.values():
            viewer.clear()

    async def _authorize(self, operation, *args, **kwargs):
        async def call():
            async with self._auth_lock:
                if self._closing:
                    raise LocalCameraAuthError('cancelled')
                return await operation(*args, **kwargs)
        # Includes waiting for the shared auth stream. No unbounded permission queue.
        return await asyncio.wait_for(call(), RPC_SECONDS)

    def _renew_at(self, lease):
        now = self._now()
        # A short final absolute-session budget expires, never busy-renews in a loop.
        return lease.deadline - .5 if lease.deadline - now > .5 else lease.deadline

    async def _deliver(self, writer, viewer, frame):
        if not self._auth.authorized(viewer.lease):
            raise LocalCameraAuthError('denied')
        now = self._now()
        header = {'v': 1, 'codec': 'h264-annexb', 'sequence': frame.sequence,
                  'captured_at': frame.captured_at.astimezone(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z'),
                  'bytes': len(frame.payload), 'deadline_ms': math.floor(viewer.lease.deadline*1000),
                  'boot_id': self._boot, 'site_key': self._site, 'device_key': self._device}
        wire = encode_header(header, boot_id=self._boot, site_key=self._site,
                             device_key=self._device, now_ms=math.floor(now*1000))
        writer.write(wire)
        writer.write(frame.payload)
        await asyncio.wait_for(writer.drain(), min(RPC_SECONDS, viewer.lease.deadline-now))
        if not self._auth.authorized(viewer.lease):
            raise LocalCameraAuthError('denied')

    async def _serve(self, reader, writer):
        viewer = incoming = None
        try:
            ticket = decode_watch(await asyncio.wait_for(reader.readuntil(b'\n'), self._io_timeout))
            lease = await self._authorize(self._auth.consume, ticket, viewer_uid=_peer_uid(writer))
            ticket = None
            viewer = _Viewer(lease)
            self._viewers[writer] = viewer
            incoming = asyncio.create_task(reader.read(1), name='camera-local-viewer-eof')
            incoming.add_done_callback(lambda _: viewer.changed.set())
            renew_at = self._renew_at(lease)
            while not self._closing and self._auth.authorized(viewer.lease) and not incoming.done():
                if self._now() >= renew_at:
                    viewer.lease = await self._authorize(self._auth.renew, viewer.lease)
                    renew_at = self._renew_at(viewer.lease)
                frame, viewer.frame = viewer.frame, None
                viewer.changed.clear()
                if incoming.done() or self._closing:
                    break
                if frame is not None:
                    await self._deliver(writer, viewer, frame)
                    continue
                remaining = min(renew_at, viewer.lease.deadline)-self._now()
                if remaining > 0:
                    try:
                        await asyncio.wait_for(viewer.changed.wait(), remaining)
                    except asyncio.TimeoutError:
                        pass
        except asyncio.CancelledError:
            raise
        except (LocalCameraAuthError, InvalidLocalFrame, LocalIPCError, asyncio.TimeoutError,
                asyncio.LimitOverrunError, asyncio.IncompleteReadError, ConnectionError, OSError):
            pass  # this stream only; no payload/ticket/provider diagnostics echoed
        finally:
            self._viewers.pop(writer, None)
            if viewer is not None:
                viewer.clear()
            writer.close()
            if incoming is not None:
                incoming.cancel()
                await asyncio.gather(incoming, return_exceptions=True)
            if viewer is not None:
                try:
                    await self._authorize(self._auth.release, viewer.lease)
                except (LocalCameraAuthError, asyncio.TimeoutError, OSError):
                    pass
            try:
                await asyncio.wait_for(writer.wait_closed(), self._io_timeout)
            except (OSError, asyncio.TimeoutError):
                writer.transport.abort()  # do not leave an untracked slow-reader flush alive

    async def close(self):
        self._closing = True
        self.clear()
        if self._close_task is None:
            self._close_task = asyncio.create_task(self._close_owned(), name='camera-local-media-cleanup')
        cancelled = False
        while not self._close_task.done():
            try:
                await asyncio.shield(self._close_task)
            except asyncio.CancelledError:
                cancelled = True
        self._close_task.result()
        if cancelled:
            raise asyncio.CancelledError()

    async def _close_owned(self):
        try:
            await super().close()
        finally:
            await self._auth.close()
