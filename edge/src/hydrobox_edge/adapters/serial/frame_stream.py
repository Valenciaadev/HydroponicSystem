"""Bounded incremental v1 receiver; no I/O, responses, or raw-frame logging."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from .protocol_v1 import EdgeProtocolError, MAX_FRAME_BYTES, ProtocolFrame, decode_frame


@dataclass(frozen=True)
class StreamEvent:
    frame: ProtocolFrame | None = None
    error_code: str | None = None


class FrameStream:
    """One owner consumes feed() fully before calling it again.

    Output is an iterator, not an accumulating queue. The partial-frame timeout
    uses an injected monotonic timestamp; callers must also poll expire() when
    no bytes arrive. A timed-out/oversized line is discarded through its LF.
    """

    def __init__(self, *, frame_timeout_ms: int = 1000):
        if type(frame_timeout_ms) is not int or frame_timeout_ms <= 0:
            raise ValueError("frame timeout must be a positive integer")
        self._timeout_ms = frame_timeout_ms
        self._buffer = bytearray()
        self._started_ms: int | None = None
        self._last_now_ms: int | None = None
        self._discarding = False

    @property
    def buffered_bytes(self) -> int:
        return len(self._buffer)

    def feed(self, data: bytes, *, now_ms: int) -> Iterator[StreamEvent]:
        expired = self.expire(now_ms=now_ms)
        if expired is not None:
            yield expired
        for byte in data:
            if self._discarding:
                if byte == 10:
                    self._discarding = False
                continue
            if len(self._buffer) == MAX_FRAME_BYTES:
                self._clear_partial()
                self._discarding = byte != 10
                yield StreamEvent(error_code="FRAME_TOO_LONG")
                continue
            if not self._buffer:
                self._started_ms = now_ms
            self._buffer.append(byte)
            if byte == 10:
                raw = bytes(self._buffer)
                self._clear_partial()
                try:
                    yield StreamEvent(frame=decode_frame(raw))
                except EdgeProtocolError as error:
                    yield StreamEvent(error_code=error.code)

    def expire(self, *, now_ms: int) -> StreamEvent | None:
        if type(now_ms) is not int or now_ms < 0:
            raise ValueError("monotonic timestamp must be a nonnegative integer")
        if self._last_now_ms is not None and now_ms < self._last_now_ms:
            raise ValueError("monotonic timestamp cannot go backwards")
        self._last_now_ms = now_ms
        if self._started_ms is not None and now_ms - self._started_ms >= self._timeout_ms:
            self._clear_partial()
            self._discarding = True
            return StreamEvent(error_code="TRUNCATED_FRAME")
        return None

    def reset(self) -> StreamEvent | None:
        """Reset at a transport/session boundary, never replay buffered bytes."""
        truncated = bool(self._buffer)
        self._clear_partial()
        self._discarding = False
        self._last_now_ms = None
        return StreamEvent(error_code="TRUNCATED_FRAME") if truncated else None

    def _clear_partial(self) -> None:
        self._buffer.clear()
        self._started_ms = None
