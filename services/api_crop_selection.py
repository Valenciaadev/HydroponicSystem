"""One crop-selection POST followed by an automatic GET, on the same identity.

Worker-only prepared port: no Qt, DB, second login, retry loop or UI wiring.
A successful GET describes current state, not proof that a timed-out POST ran.
"""
from dataclasses import dataclass
from uuid import uuid4

from services.api_catalogs import CROP_KEYS, _key
from services.api_client import APIError
from services.api_monitoring import APICycle, APIMonitoring, _cycle


@dataclass(frozen=True)
class APICropSelectionResult:
    crop_key: str
    idempotency_key: str
    write_status: str  # not_sent, confirmed, rejected, unconfirmed
    selected_cycle: APICycle | None
    current_cycle: APICycle | None
    reconciled: bool
    error_code: str | None
    reconcile_error_code: str | None


class APICropSelection:
    def __init__(self, session):
        self.session = session
        self.client = session.api
        self.config = self.client.config
        self.monitoring = APIMonitoring(session)

    def _current(self, generation):
        return (self.session.generation == generation and self.session.api is self.client
                and self.client.config == self.config)

    def select(self, crop_key, *, expected_generation=None):
        """One explicit intent only; capture expected_generation BEFORE queuing."""
        key = _key(crop_key, CROP_KEYS)
        generation = self.session.generation if expected_generation is None else expected_generation
        intent = str(uuid4())
        dispatched = False
        selected = None
        status, error_code = "not_sent", None

        def operation(access):
            nonlocal dispatched, selected
            if not self._current(generation):
                raise APIError("cancelled")
            dispatched = True  # Attempted HTTP call, NOT transport/physical ACK.
            row = self.client._call(
                "POST", "sites/" + self.config.site_key + "/crop-selection",
                bearer=access, payload={"crop_key": key}, headers={"Idempotency-Key": intent},
            )
            try:
                cycle = _cycle(row)
                if cycle.crop_key != key or not cycle.is_active:
                    raise APIError("invalid_response")
                selected = cycle
                return cycle
            except (KeyError, TypeError, ValueError, OverflowError):
                raise APIError("invalid_response") from None

        try:
            if not self._current(generation):
                raise APIError("cancelled")
            self.session.write(operation, scope="cycle:write", expected_generation=generation)
            status = "confirmed"
        except APIError as error:
            error_code = error.code
            if selected is not None:
                # A validated response preceded local invalidation; never claim
                # the write was cancelled/rolled back. Presentation is guarded.
                status = "confirmed"
            elif dispatched:
                status = ("rejected" if error.code in ("unauthorized", "forbidden", "conflict")
                          else "unconfirmed")
                # invalid_response also covers a malformed HTTP200 (and 422);
                # conservatively do not assert that nothing changed.

        current, reconciled, read_error = None, False, None
        if dispatched and self._current(generation):
            try:
                current = self.monitoring.active_cycle(expected_generation=generation)
                reconciled = True
            except APIError as error:
                read_error = error.code
        if not self._current(generation):
            # Keep outcome metadata, not old-account/site payloads.
            selected = current = None
            reconciled = False
        return APICropSelectionResult(key, intent, status, selected, current,
                                       reconciled, error_code, read_error)
