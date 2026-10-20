"""Worker-only manual intents on the shared Web API, never a Core gateway.

One POST per explicit intent and one automatic GET by its UUID. Confirmation
means registration in the API, not physical execution. No retry, local dosing
calibration, timers, persistence, Qt or Main wiring. System OFF/scheduler
authority is deliberately outside this human-session port.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from services.api_catalogs import ACTUATOR_KEYS, NUTRIENT_KEYS, _integer, _key, _record
from services.api_client import APIError, _expiry, _uuid
from services.api_monitoring import _limited_string, _timestamp


COMMAND_STATUSES = frozenset(('pending', 'sent', 'acknowledged', 'failed', 'expired'))
DOSING_STATUSES = frozenset(('pending', 'command_created', 'completed', 'failed', 'expired'))


@dataclass(frozen=True)
class APIPhysicalEvidence:
    accepted_at: str | None
    completed_at: str | None
    completion_basis: str | None
    reported_state: int | None


@dataclass(frozen=True)
class APICommand:
    command_uuid: str
    actuator_key: str
    command_key: str
    target_state: int | None
    duration_ms: int | None
    status_key: str
    requested_at: str
    sent_at: str | None
    acknowledged_at: str | None
    failed_at: str | None
    expires_at: str
    physical_evidence: APIPhysicalEvidence


@dataclass(frozen=True)
class APIDosingRequest:
    request_uuid: str
    nutrient_key: str
    actuator_key: str
    amount_ml: float
    status_key: str
    command_uuid: str | None
    application_uuid: str | None
    requested_at: str
    expires_at: str
    correlated_at: str | None
    completed_at: str | None
    failed_at: str | None
    updated_at: str


@dataclass(frozen=True)
class APIControlResult:
    intent_uuid: str
    idempotency_key: str
    write_status: str  # not_sent, confirmed (API registration), rejected, unconfirmed
    registered: APICommand | APIDosingRequest | None
    current: APICommand | APIDosingRequest | None
    reconciled: bool
    error_code: str | None
    reconcile_error_code: str | None


def _enum(value, allowed):
    if not isinstance(value, str) or value not in allowed:
        raise APIError('invalid_response')
    return value


def _nullable_uuid(value):
    return None if value is None else _uuid(value)


def _ml(value):
    # Core decimal(10,3): reject excess precision rather than silently rounding
    # a physical intent. The caller supplies ml, never pump duration.
    if type(value) not in (int, float):
        raise APIError('invalid_response')
    try:
        amount = Decimal(str(value))
        if (not amount.is_finite() or not Decimal('0') < amount <= Decimal('9999999.999')
                or amount * 1000 != (amount * 1000).to_integral_value()):
            raise APIError('invalid_response')
        return float(amount)
    except (InvalidOperation, ValueError, OverflowError):
        raise APIError('invalid_response') from None


def _command(row):
    _record(row, ('command_uuid', 'actuator_key', 'command_key', 'status_key',
                  'requested_at', 'expires_at', 'physical_evidence'),
            ('target_state', 'duration_ms', 'sent_at', 'acknowledged_at', 'failed_at',
             'error_code', 'error_message'))
    kind = _enum(row['command_key'], ('set_state', 'run_for'))
    target = _integer(row.get('target_state'), nullable=True, state=True)
    duration = _integer(row.get('duration_ms'), nullable=True)
    if ((kind == 'set_state' and (target is None or duration is not None))
            or (kind == 'run_for' and (target is not None or duration is None or duration > 4294967295))):
        raise APIError('invalid_response')
    evidence = _record(row['physical_evidence'],
                       ('accepted_at', 'completed_at', 'completion_basis', 'reported_state'))
    basis = evidence['completion_basis']
    if basis is not None:
        _enum(basis, ('output_applied', 'feedback_verified', 'safe_state_applied'))
    # Validate but do not retain arbitrary backend diagnostics for presentation/logs.
    _limited_string(row.get('error_message'), 500, True)
    _limited_string(row.get('error_code'), 500, True)
    return APICommand(
        _uuid(row['command_uuid']), _key(row['actuator_key'], ACTUATOR_KEYS), kind, target, duration,
        _enum(row['status_key'], COMMAND_STATUSES), _timestamp(row['requested_at']),
        _timestamp(row.get('sent_at'), True), _timestamp(row.get('acknowledged_at'), True),
        _timestamp(row.get('failed_at'), True), _timestamp(row['expires_at']),
        APIPhysicalEvidence(_timestamp(evidence['accepted_at'], True),
                            _timestamp(evidence['completed_at'], True), basis,
                            _integer(evidence['reported_state'], state=True, nullable=True)))


def _dosing(row):
    _record(row, ('request_uuid', 'nutrient_key', 'actuator_key', 'amount_ml', 'status_key',
                  'command_uuid', 'application_uuid', 'requested_at', 'expires_at',
                  'correlated_at', 'completed_at', 'failed_at', 'error_message', 'updated_at'))
    _limited_string(row['error_message'], 500, True)
    return APIDosingRequest(
        _uuid(row['request_uuid']), _key(row['nutrient_key'], NUTRIENT_KEYS),
        _key(row['actuator_key'], ACTUATOR_KEYS), _ml(row['amount_ml']),
        _enum(row['status_key'], DOSING_STATUSES), _nullable_uuid(row['command_uuid']),
        _nullable_uuid(row['application_uuid']), _timestamp(row['requested_at']),
        _timestamp(row['expires_at']), _timestamp(row['correlated_at'], True),
        _timestamp(row['completed_at'], True), _timestamp(row['failed_at'], True),
        _timestamp(row['updated_at']))


class APIControl:
    def __init__(self, session):
        self.session = session
        self.client, self.config = session.api, session.api.config

    def _current(self, generation):
        return (self.session.generation == generation and self.session.api is self.client
                and self.client.config == self.config)

    def _check(self, generation):
        if not self._current(generation):
            raise APIError('cancelled')

    def _future(self, expires_at):
        _timestamp(expires_at)
        if _expiry(expires_at) <= self.session.clock():
            raise APIError('invalid_response')
        return expires_at

    def _read(self, resource, key, scope, parser, generation):
        self._check(generation)
        def operation(access):
            self._check(generation)
            row = self.client._call('GET', 'sites/' + self.config.site_key + '/' + resource + '/' + key,
                                    bearer=access)
            self._check(generation)
            item = parser(row)
            if getattr(item, 'command_uuid' if resource == 'commands' else 'request_uuid') != key:
                raise APIError('invalid_response')
            return item
        return self.session.read(operation, scope=scope, expected_generation=generation)

    def command(self, command_uuid, *, expected_generation):
        return self._read('commands', _uuid(command_uuid), 'command:read', _command, expected_generation)

    def dosing_request(self, request_uuid, *, expected_generation):
        return self._read('dosing-requests', _uuid(request_uuid), 'dosing:read', _dosing, expected_generation)

    def set_state(self, actuator_key, target_state, *, expires_at, expected_generation):
        payload = {'command_uuid': str(uuid4()), 'actuator_key': _key(actuator_key, ACTUATOR_KEYS),
                   'command_key': 'set_state', 'target_state': _integer(target_state, state=True),
                   'expires_at': self._future(expires_at)}
        return self._submit('commands', 'command', payload, _command, expected_generation)

    def dose(self, nutrient_key, amount_ml, *, expires_at, expected_generation):
        payload = {'request_uuid': str(uuid4()), 'nutrient_key': _key(nutrient_key, NUTRIENT_KEYS),
                   'amount_ml': _ml(amount_ml), 'expires_at': self._future(expires_at)}
        return self._submit('dosing-requests', 'dosing', payload, _dosing, expected_generation)

    @staticmethod
    def _matches(item, payload):
        for field, value in payload.items():
            observed = getattr(item, field)
            if (_expiry(observed) != _expiry(value) if field == 'expires_at' else observed != value):
                raise APIError('invalid_response')
        return item

    def _submit(self, resource, scope, payload, parser, generation):
        intent = payload['command_uuid' if resource == 'commands' else 'request_uuid']
        idempotency = str(uuid4())
        dispatched = False
        registered = current = None
        status, error_code, read_error, reconciled = 'not_sent', None, None, False

        def operation(access):
            nonlocal dispatched, registered
            self._check(generation)
            self._future(payload['expires_at'])  # May expire while waiting for auth/serialization.
            dispatched = True  # Attempt only: not proof of transport or physical acceptance.
            row = self.client._call('POST', 'sites/' + self.config.site_key + '/' + resource,
                                    payload=payload, bearer=access, expected=202,
                                    headers={'Idempotency-Key': idempotency})
            registered = self._matches(parser(row), payload)
            return registered

        try:
            self._check(generation)
            self.session.write(operation, scope=scope + ':write', expected_generation=generation)
            status = 'confirmed'
        except APIError as error:
            error_code = error.code
            if registered is not None:
                status = 'confirmed'  # Validated response before local invalidation, not rollback.
            elif dispatched:
                status = 'rejected' if error.code in ('unauthorized', 'forbidden', 'conflict') else 'unconfirmed'

        if dispatched and self._current(generation):
            try:
                current = self._matches(self._read(resource, intent, scope + ':read', parser, generation), payload)
                reconciled = True
            except APIError as error:
                read_error = error.code
        if not self._current(generation):
            registered = current = None
            reconciled = False
        # A matching GET is useful evidence, but never reclassifies an uncertain
        # POST as confirmed or triggers another POST, even after timeout/404.
        return APIControlResult(intent, idempotency, status, registered, current,
                                reconciled, error_code, read_error)
