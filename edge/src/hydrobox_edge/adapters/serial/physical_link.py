"""Compose one v1 receive stream and one serialized writer per connection."""

from __future__ import annotations

import asyncio
import math
from typing import Any, Callable, Mapping

from ...application.event_router import PhysicalEventRouter
from ...application.physical_session import PhysicalSession, SessionPhase
from ...domain.errors import PermanentAdapterError, ProtocolViolation, TransientAdapterError
from ...ports.event_store import EventStore
from ...ports.serial_transport import SerialTransport
from .frame_stream import FrameStream, StreamEvent
from .protocol_v1 import decode_frame, encode_frame


class PhysicalLink:
    """ManagedAdapter for AdapterSupervisor, plus a gated FrameSender.

    Transport.handshake() prepares the adapter only (a fake readiness flag in
    DEV). This class owns the actual HELLO/READY/capabilities/SESSION exchange.
    No command replay or physical outcome is synthesized by reconnect/close.
    """

    def __init__(
        self, *, transport: SerialTransport, session: PhysicalSession, store: EventStore,
        poll_seconds: float = 0.05, send_timeout_seconds: float = 1.0,
        pending_send_limit: int = 64,
    ):
        if any(not math.isfinite(value) or value <= 0 for value in (poll_seconds, send_timeout_seconds)):
            raise ValueError("link timeouts must be finite and positive")
        if pending_send_limit < 1:
            raise ValueError("link limits must be positive")
        self.transport = transport
        self.session = session
        self._store = store
        self._router = PhysicalEventRouter(store=store, session=session)
        self._stream = FrameStream()
        self._poll_seconds = poll_seconds
        self._send_timeout = send_timeout_seconds
        self._send_limit = pending_send_limit
        self._reader: asyncio.Task[None] | None = None
        self._ready: asyncio.Future[None] | None = None
        self._write_lock = asyncio.Lock()
        self._pending_sends = 0
        self._closing = True
        self._write_failed = False
        self._last_heartbeat_sent_ms = 0
        self._last_error_ms: int | None = None

    @property
    def ready(self) -> bool:
        return (
            not self._closing and not self._write_failed and self._reader is not None
            and not self._reader.done() and self._ready is not None and self._ready.done()
            and not self._ready.cancelled()
        )

    def telemetry_freshness(self) -> Mapping[str, Mapping[str, Any]]:
        return self._router.telemetry_freshness()

    def reported_state_freshness(self) -> Mapping[str, Mapping[str, Any]]:
        return self._router.reported_state_freshness()

    async def connect(self) -> None:
        if not self._closing:
            raise PermanentAdapterError("physical link already has an owner")
        self._closing = False
        self._write_failed = False
        self._stream.reset()
        self._ready = asyncio.get_running_loop().create_future()
        await self.transport.connect()

    async def handshake(self) -> None:
        await self.transport.handshake()
        hello = self.session.start()
        self._reader = asyncio.create_task(self._receive(), name="edge-physical-reader")
        await self._write(hello)
        assert self._ready is not None
        try:
            done, _ = await asyncio.wait({self._reader, self._ready}, return_when=asyncio.FIRST_COMPLETED)
        except asyncio.CancelledError:
            self._reader.cancel()
            raise
        if self._reader in done:
            self._reader.result()
            raise TransientAdapterError("physical stream ended during handshake")
        self._ready.result()

    async def wait_until_disconnected(self) -> None:
        if self._reader is None:
            raise TransientAdapterError("physical receive task is absent")
        # Supervisor cancels this waiter on stop; close() owns reader cleanup.
        await asyncio.shield(self._reader)

    async def send(self, wire: bytes) -> None:
        await self._send(wire)

    async def send_guarded(self, wire: bytes, *, before_write: Callable[[], bool]) -> bool:
        if not callable(before_write):
            raise TypeError("physical admission must be synchronous and callable")
        return await self._send(wire, before_write=before_write)

    async def run_store_maintenance(self, operation):
        """Skip busy/unready physical periods; never queue housekeeping writes.

        The internal callback is synchronous on the existing store owner thread.
        The lock excludes COMMAND/QUERY/heartbeat offers during its transaction.
        """
        if not self.ready or self._pending_sends or self._write_lock.locked():
            return None
        async with self._write_lock:
            return operation()

    async def _send(self, wire: bytes, *, before_write: Callable[[], bool] | None = None) -> bool:
        frame = decode_frame(wire)
        if frame.message_type not in {"COMMAND", "QUERY"}:
            raise ProtocolViolation("coordinators may only send COMMAND or QUERY")
        if before_write is not None and frame.message_type != "COMMAND":
            raise ProtocolViolation("guarded physical admission is only for COMMAND")
        if self._pending_sends >= self._send_limit:
            raise TransientAdapterError("physical send queue is full")
        self._pending_sends += 1
        try:
            async with self._write_lock:
                def require_current() -> None:
                    if not self.ready:
                        raise TransientAdapterError("physical link is not ready")
                    self.session.verify_active_frame(frame)
                    uptime = self.session.current_uptime_ms()
                    if frame.message_type == "COMMAND":
                        deadline = int(frame.fields["expires_uptime_ms"])
                        if ((uptime - deadline) & 0xFFFFFFFF) < 0x80000000:
                            raise TransientAdapterError("command deadline elapsed before physical write")

                def admit() -> bool:
                    # wait_for starts a child task. Check inside that task too:
                    # no await/scheduling gap between admission and transport.
                    require_current()
                    decision = True if before_write is None else before_write()
                    # A synchronous durable commit can itself take time.
                    if decision is True:
                        require_current()
                    return decision

                return await self._send_locked(wire, before_write=admit)
        finally:
            self._pending_sends -= 1

    async def close(self) -> None:
        self._closing = True
        self.session.disconnect()
        if self._ready is not None and not self._ready.done():
            self._ready.cancel()
        # Close the I/O boundary before draining its reader. Some real adapters
        # need close() to unblock a native read even after task cancellation.
        async with self._write_lock:
            await self.transport.close()
        if self._reader is not None:
            self._reader.cancel()
            await asyncio.gather(self._reader, return_exceptions=True)
            self._reader = None
        self._stream.reset()
        # Persist partial-batch evidence only after physical I/O is safe. A
        # storage failure can surface without delaying transport shutdown.
        self._router.close_telemetry_batches()

    async def _write(self, wire: bytes) -> None:
        async with self._write_lock:
            if self._closing:
                raise TransientAdapterError("physical link is closing")
            await self._send_locked(wire)

    async def _send_locked(self, wire: bytes, *, before_write: Callable[[], bool] | None = None) -> bool:
        started = False

        async def write() -> bool:
            nonlocal started
            if before_write is not None:
                admitted = before_write()
                if type(admitted) is not bool:
                    raise ProtocolViolation("physical admission must return a boolean")
                if not admitted:
                    return False
            started = True
            await self.transport.send(wire)
            return True

        try:
            return await asyncio.wait_for(write(), self._send_timeout)
        except BaseException:
            # Policy/storage rejection before I/O does not break the physical
            # connection. Once send began, failure/cancel remains ambiguous.
            if started:
                self._write_failed = True
            raise

    async def _receive(self) -> None:
        events = self.transport.events()
        reading = asyncio.create_task(anext(events), name="edge-serial-read")
        try:
            while not self._closing:
                done, _ = await asyncio.wait({reading}, timeout=self._poll_seconds)
                now = self.session.clock.monotonic_ms()
                if done:
                    try:
                        chunk = reading.result()
                    except StopAsyncIteration:
                        return
                    for event in self._stream.feed(chunk, now_ms=now):
                        await self._handle_event(event)
                    reading = asyncio.create_task(anext(events), name="edge-serial-read")
                else:
                    expired = self._stream.expire(now_ms=now)
                    if expired is not None:
                        await self._handle_event(expired)
                await self._tick(now)
        except ProtocolViolation as error:
            raise TransientAdapterError("physical session rejected") from error
        finally:
            reading.cancel()
            await asyncio.gather(reading, return_exceptions=True)

    async def _handle_event(self, event: StreamEvent) -> None:
        if event.error_code is not None:
            # Local, rate-limited evidence; never echo raw frames or answer noise.
            now = self.session.clock.monotonic_ms()
            if self._last_error_ms is None or now - self._last_error_ms >= 1000:
                self._store.append_journal("physical.frame_error", {"code": event.error_code})
                self._last_error_ms = now
            return
        frame = event.frame
        assert frame is not None
        if self.session.phase is not SessionPhase.ACTIVE:
            activation = self.session.receive_handshake(frame)
            if activation is not None:
                await self._write(activation)
                self.session.confirm_activation_sent()
                self._last_heartbeat_sent_ms = self.session.clock.monotonic_ms()
            return
        self._router.handle_frame(frame)
        if frame.message_type == "HEARTBEAT":
            self.session.current_uptime_ms()  # Safe or stale is not command-ready.
            if self._ready is not None and not self._ready.done():
                self._ready.set_result(None)

    async def _tick(self, now_ms: int) -> None:
        self._router.expire_telemetry_batches()
        if self._write_failed:
            raise TransientAdapterError("physical write failed; renegotiation required")
        if self.session.phase is not SessionPhase.ACTIVE:
            return
        if self._ready is not None and self._ready.done():
            self.session.current_uptime_ms()
        if now_ms - self._last_heartbeat_sent_ms >= self.session.heartbeat_ms:
            await self._write(encode_frame("HEARTBEAT", self.session.next_seq(), {
                "boot_id": self.session.boot_id or "", "edge_session": self.session.edge_session,
                "role": "edge", "safety": "armed", "uptime_ms": str(now_ms & 0xFFFFFFFF),
            }))
            self._last_heartbeat_sent_ms = now_ms
