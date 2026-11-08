"""Owner-local camera tickets/leases backed by the ORIGINAL recovery session.

No listener, password, media bytes, DB/table or central identity is created here.
Adapters must authenticate OS peers and supply their own channel objects.
"""

from dataclasses import dataclass, field
import hashlib
import re
import secrets

from ..domain.local_recovery import MAX_SESSIONS, RecoveryBusy, RecoveryDenied, RecoveryUnavailable
from ..domain.sync_v1 import event_uuid_for


CAMERA_SCOPE = 'camera.local.read'
TICKET_MS = 5000
LEASE_MS = 1000
RENEW_MS = 500


@dataclass(frozen=True)
class LocalCameraPermit:
    token: str = field(repr=False)
    kind: str
    site_key: str
    device_key: str
    valid_for_ms: int


@dataclass
class _Slot:
    reference: object = field(repr=False)
    owner_channel: object = field(repr=False)
    viewer_uid: int
    kind: str
    deadline_ms: int
    service_channel: object = field(default=None, repr=False)


class LocalCameraAuthority:
    """At most four in-memory slots; a camera lease never authorizes control."""
    def __init__(self, *, access, clock, site_key: str, device_key: str, token_factory=None):
        event_uuid_for(site_key, device_key, 'local-camera-scope-check')
        self._access, self._clock = access, clock
        self._site, self._device = site_key, device_key
        self._factory = token_factory or (lambda: secrets.token_hex(32))
        self._slots = {}
        self._epoch = clock.monotonic_epoch()
        self._last_ms = clock.monotonic_ms()
        self._closed = False

    def _now(self):
        now = self._clock.monotonic_ms()
        if (self._closed or type(now) is not int or now < 0 or now < self._last_ms
                or self._clock.monotonic_epoch() != self._epoch):
            self._slots.clear()
            raise RecoveryDenied()
        self._last_ms = now
        for key, slot in tuple(self._slots.items()):
            if now >= slot.deadline_ms:
                del self._slots[key]
        return now

    @staticmethod
    def _key(token, kind):
        if type(token) is not str or re.fullmatch(r'lcam-' + kind + r'-1\.[0-9a-f]{64}', token) is None:
            raise RecoveryDenied()
        return hashlib.sha256(token.encode('ascii')).hexdigest()

    @staticmethod
    def _uid(value):
        if type(value) is not int or not 0 <= value < 2**32:
            raise RecoveryDenied()

    def _fresh(self, kind):
        nonce = self._factory()
        if type(nonce) is not str or re.fullmatch(r'[0-9a-f]{64}', nonce) is None:
            raise RecoveryUnavailable()
        token = f'lcam-{kind}-1.{nonce}'
        key = self._key(token, kind)
        if key in self._slots:
            raise RecoveryUnavailable()
        return token, key

    def _permit(self, token, kind, duration):
        return LocalCameraPermit(token, kind, self._site, self._device, duration)

    def issue(self, token: str, *, channel: object, viewer_uid: int) -> LocalCameraPermit:
        self._now()
        self._uid(viewer_uid)
        if channel is None:
            raise RecoveryDenied()
        reference = self._access.camera_reference_for_owner(token, channel=channel)
        now = self._now()
        previous = [key for key, slot in self._slots.items() if slot.owner_channel is channel]
        if not previous and len(self._slots) >= MAX_SESSIONS:
            raise RecoveryBusy()
        fresh, key = self._fresh('ticket')
        for old in previous:
            del self._slots[old]
        self._slots[key] = _Slot(reference, channel, viewer_uid, 'ticket', now + TICKET_MS)
        return self._permit(fresh, 'ticket', TICKET_MS)

    def _budget(self, key, slot):
        try:
            return self._access.authorize_camera_reference_for_owner(slot.reference)
        except RecoveryDenied:
            self._slots.pop(key, None)
            raise

    def consume(self, ticket: str, *, viewer_uid: int, service_channel: object,
                site_key: str, device_key: str) -> LocalCameraPermit:
        self._now()
        self._uid(viewer_uid)
        key = self._key(ticket, 'ticket')
        slot = self._slots.get(key)
        if (slot is None or slot.kind != 'ticket' or slot.viewer_uid != viewer_uid
                or service_channel is None or (site_key, device_key) != (self._site, self._device)):
            raise RecoveryDenied()
        budget = self._budget(key, slot)
        token, new_key = self._fresh('lease')
        now = self._now()
        deadline = min(now + LEASE_MS, budget.expires_at_ms)
        if self._slots.get(key) is not slot or deadline <= now:
            self._slots.pop(key, None)
            raise RecoveryDenied()
        del self._slots[key]
        slot.kind, slot.deadline_ms, slot.service_channel = 'lease', deadline, service_channel
        self._slots[new_key] = slot
        return self._permit(token, 'lease', deadline - now)

    def renew(self, lease: str, *, service_channel: object) -> LocalCameraPermit:
        self._now()
        key = self._key(lease, 'lease')
        slot = self._slots.get(key)
        if slot is None or slot.kind != 'lease' or slot.service_channel is not service_channel:
            raise RecoveryDenied()
        budget = self._budget(key, slot)
        now = self._now()
        deadline = min(now + LEASE_MS, budget.expires_at_ms)
        if self._slots.get(key) is not slot or deadline <= now:
            self._slots.pop(key, None)
            raise RecoveryDenied()
        slot.deadline_ms = deadline
        return self._permit(lease, 'lease', deadline - now)

    def release(self, lease: str, *, service_channel: object) -> None:
        self._now()
        key = self._key(lease, 'lease')
        slot = self._slots.get(key)
        if slot is not None:
            if slot.kind != 'lease' or slot.service_channel is not service_channel:
                raise RecoveryDenied()
            del self._slots[key]

    def close_service_channel(self, channel: object) -> None:
        if channel is None:
            return
        for key, slot in tuple(self._slots.items()):
            if slot.service_channel is channel:
                del self._slots[key]

    def close_owner_channel(self, channel: object) -> None:
        if channel is None:
            return
        for key, slot in tuple(self._slots.items()):
            if slot.owner_channel is channel:
                del self._slots[key]

    def close(self):
        self._closed = True
        self._slots.clear()
