"""Blocking stdlib KDF adapter. Call only in a bounded background worker."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from uuid import uuid4

from ..domain.local_recovery import RecoveryCredential, RecoveryUnavailable, password_bytes


class ScryptRecoveryHasher:
    def _derive(self, password: bytes, salt: bytes) -> bytes:
        try:
            return hashlib.scrypt(
                password, salt=salt, n=2**16, r=8, p=2,
                maxmem=96 * 1024**2, dklen=32,
            )
        except (AttributeError, ValueError, MemoryError, OSError):
            raise RecoveryUnavailable() from None

    def create(self, password: str, *, principal_uuid: str | None = None) -> RecoveryCredential:
        encoded = password_bytes(password)
        salt = secrets.token_bytes(16)
        return RecoveryCredential(
            principal_uuid or str(uuid4()), str(uuid4()), salt, self._derive(encoded, salt),
        )

    def verify(self, password: str, credential: RecoveryCredential) -> bool:
        try:
            encoded = password_bytes(password)
        except ValueError:
            return False
        return hmac.compare_digest(self._derive(encoded, credential.salt), credential.verifier)
