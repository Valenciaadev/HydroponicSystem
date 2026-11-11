"""Opt-in MEDIA producer in the existing camera process. No capture or Core DB.

Capture calls offer/active_sessions without I/O or waiting on a viewer. Each
viewer owns at most one pending AU, independent auth renewal and bounded drain.
The camera assembly owns this adapter; all paths/UIDs and API opt-in are explicit.
"""
import asyncio
from dataclasses import dataclass, field
from datetime import timezone
import math
import re
import secrets
import time
from uuid import UUID

from ..adapters.unix_local_read import LocalIPCError, UnixLocalEndpoint, _peer_uid
from .domain import EncodedFrame
from .local_auth_client import LocalCameraAuthError, RPC_SECONDS
from .local_media_protocol import (MAX_PAYLOAD, API_HANDSHAKE_MS, InvalidLocalFrame,
    decode_initial, decode_api_watch, encode_api_challenge, encode_header)


@dataclass
class _Viewer:
    lease: object = field(repr=False)
    authority: object = field(default=None, repr=False)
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
    def __init__(self, *, path, allowed_uids, auth_client, boot_id, site_key, device_key, monotonic=None,
                 api_authority=None):
        try:
            if (type(boot_id) is not str or str(UUID(boot_id)) != boot_id
                    or any(type(key) is not str or not re.fullmatch(r'[a-z][a-z0-9_-]{2,63}', key)
                           for key in (site_key, device_key))):
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError('invalid local media scope') from None
        super().__init__(path=path, allowed_uids=allowed_uids, io_timeout=RPC_SECONDS)
        self._auth, self._boot = auth_client, boot_id
        self._api = api_authority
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
        return sum(self._authorized(viewer) for viewer in self._viewers.values())

    def _authorized(self, viewer):
        return (viewer.authority or self._auth).authorized(viewer.lease)

    def offer(self, frame):
        if (type(frame) is not EncodedFrame or frame.content_type != 'video/h264'
                or type(frame.payload) is not bytes or not 1 <= len(frame.payload) <= MAX_PAYLOAD):
            raise InvalidLocalFrame()
        if self._closing:
            return
        for viewer in self._viewers.values():
            if self._authorized(viewer):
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

    async def _call_auth(self, authority, operation, *args, **kwargs):
        if authority is self._auth:
            return await self._authorize(operation, *args, **kwargs)
        # API I/O has no lock/connection shared with recovery authorization.
        return await asyncio.wait_for(operation(*args, **kwargs), RPC_SECONDS)

    def _renew_at(self, lease):
        now = self._now()
        # A short final absolute-session budget expires, never busy-renews in a loop.
        return lease.deadline - .5 if lease.deadline - now > .5 else lease.deadline

    async def _renew_viewer(self, viewer, authority):
        async def renew_and_bind():
            # Publish the replacement to this viewer in the SAME task that
            # updates the authority's lease. wait_for completion otherwise
            # lets capture observe an obsolete lease and zero demand for a tick.
            # No old deadline is extended and revocation still fails closed.
            viewer.lease = await authority.renew(viewer.lease)
        await self._call_auth(authority, renew_and_bind)

    async def _deliver(self, writer, viewer, frame):
        if not self._authorized(viewer):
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
        if not self._authorized(viewer):
            raise LocalCameraAuthError('denied')

    async def _serve(self, reader, writer):
        viewer = incoming = None
        try:
            kind, ticket = decode_initial(await asyncio.wait_for(reader.readuntil(b'\n'), self._io_timeout))
            authority = self._auth
            if kind == 'api':
                if self._api is None:
                    raise LocalCameraAuthError('denied')
                authority = self._api
                challenge = secrets.token_hex(32)
                start = self._now()
                writer.write(encode_api_challenge(challenge, boot_id=self._boot,
                    site_key=self._site, device_key=self._device, now_ms=math.floor(start*1000)))
                await asyncio.wait_for(writer.drain(), RPC_SECONDS)
                incoming_proof = await asyncio.wait_for(reader.readuntil(b'\n'),
                    max(0, start+API_HANDSHAKE_MS/1000-self._now()))
                ticket = decode_api_watch(incoming_proof, challenge=challenge)
                incoming = asyncio.create_task(reader.read(1), name='camera-api-viewer-eof')
                lease = await self._call_auth(authority, authority.consume, ticket, challenge, channel=writer)
                if incoming.done() or reader.at_eof() or self._now() >= start+API_HANDSHAKE_MS/1000:
                    raise LocalCameraAuthError('cancelled')
                incoming_proof = challenge = None
            else:
                lease = await self._authorize(self._auth.consume, ticket, viewer_uid=_peer_uid(writer))
            ticket = None
            viewer = _Viewer(lease, authority=authority)
            self._viewers[writer] = viewer
            if incoming is None:
                incoming = asyncio.create_task(reader.read(1), name='camera-local-viewer-eof')
            incoming.add_done_callback(lambda _: viewer.changed.set())
            renew_at = self._renew_at(lease)
            while not self._closing and self._authorized(viewer) and not incoming.done():
                if self._now() >= renew_at:
                    await self._renew_viewer(viewer, authority)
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
            if self._api is not None:
                self._api.retire_channel(writer)
            if viewer is not None:
                viewer.clear()
            writer.close()
            if incoming is not None:
                incoming.cancel()
                await asyncio.gather(incoming, return_exceptions=True)
            if viewer is not None:
                try:
                    await self._call_auth(viewer.authority or self._auth,
                        (viewer.authority or self._auth).release, viewer.lease)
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
            try:
                await self._auth.close()
            finally:
                if self._api is not None:
                    await self._api.close()
