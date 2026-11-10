"""API-only viewer leases in the camera process; recovery/Core are independent."""
import asyncio
from dataclasses import dataclass, field
import math
import time

from .local_auth_client import LocalCameraAuthError, RPC_SECONDS


@dataclass(frozen=True)
class APILocalLease:
    grant: str = field(repr=False)
    challenge: str = field(repr=False)
    channel: object = field(repr=False)
    deadline: float


class APILocalAuthority:
    def __init__(self, verifier, *, monotonic=time.monotonic):
        self._verifier, self._clock = verifier, monotonic
        self._leases = {}
        self._last = None
        self._closed = False

    def _now(self):
        now = self._clock()
        if (type(now) not in (int, float) or not math.isfinite(now) or now < 0
                or self._last is not None and now < self._last):
            self._leases.clear()
            raise LocalCameraAuthError('denied')
        self._last = now
        return now

    def authorized(self, lease):
        try:
            return (not self._closed and type(lease) is APILocalLease
                    and self._leases.get(lease.channel) is lease and self._now() < lease.deadline)
        except LocalCameraAuthError:
            return False

    async def consume(self, grant, challenge, *, channel):
        if self._closed or channel is None or channel in self._leases or len(self._leases) >= 4:
            raise LocalCameraAuthError('denied')
        self._leases[channel] = None
        return await self._verify(grant, challenge, channel, expected=None)

    async def _verify(self, grant, challenge, channel, *, expected):
        start = self._now()
        try:
            budget = await asyncio.wait_for(self._verifier.verify(grant, challenge), RPC_SECONDS)
            if (self._closed or channel not in self._leases or self._leases[channel] is not expected
                    or type(budget) is not int or not 1 <= budget <= 1000):
                raise LocalCameraAuthError('denied')
            deadline = start + budget/1000
            if self._now() >= deadline:
                raise LocalCameraAuthError('timeout')
            lease = APILocalLease(grant, challenge, channel, deadline)
            self._leases[channel] = lease
            return lease
        except BaseException:
            if channel in self._leases and self._leases[channel] is expected:
                self._leases.pop(channel)
            raise

    async def renew(self, lease):
        if not self.authorized(lease):
            raise LocalCameraAuthError('denied')
        # Existing budget remains valid during I/O, never beyond its deadline.
        return await self._verify(lease.grant, lease.challenge, lease.channel, expected=lease)

    async def release(self, lease):
        if self._leases.get(lease.channel) is lease:
            del self._leases[lease.channel]

    def retire_channel(self, channel):
        self._leases.pop(channel, None)

    async def close(self):
        self._closed = True
        self._leases.clear()
        await self._verifier.close()
