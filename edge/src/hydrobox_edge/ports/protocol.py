"""Version-neutral physical frame contract used by application services."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Protocol


@dataclass(frozen=True)
class ProtocolFrame:
    message_type: str
    seq: int
    fields: dict[str, str]


class ProtocolCodec(Protocol):
    def encode(self, message_type: str, seq: int, fields: Mapping[str, str]) -> bytes: ...

    def decode(self, wire: bytes | str) -> ProtocolFrame: ...
