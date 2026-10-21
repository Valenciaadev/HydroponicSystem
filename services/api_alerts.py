"""Human alert projection/review on the existing Web API, for worker use.

No local alert evaluation, Core actor, resolution, physical ACK, persistence,
retry or UI/Main wiring. Reads return one explicit page, never a global count.
"""
from dataclasses import dataclass
from uuid import uuid4

from services.api_catalogs import _integer, _key, _record
from services.api_client import APIError, _page_parts, _uuid
from services.api_monitoring import APIPage, _query, _timestamp


_FIELDS = ('alert_uuid', 'alert_key', 'severity', 'subject_type', 'subject_key',
           'status_key', 'summary', 'detail', 'occurrence_count', 'occurred_at',
           'first_occurred_at', 'last_occurred_at', 'acknowledged_at', 'resolved_at',
           'correlation_uuid')
_STATUSES = ('open', 'acknowledged', 'resolved')
_SEVERITIES = ('info', 'warning', 'critical')


def _choice(value, allowed):
    if not isinstance(value, str) or value not in allowed:
        raise APIError('invalid_response')
    return value


def _content(value, maximum):
    # Contract text can contain line breaks/Unicode. Treat it as plain content
    # in the future view, never as HTML, a diagnostic or a path.
    if not isinstance(value, str) or not 1 <= len(value) <= maximum:
        raise APIError('invalid_response')
    return value


@dataclass(frozen=True)
class APIAlert:
    alert_uuid: str
    alert_key: str
    severity: str
    subject_type: str
    subject_key: str
    status_key: str
    summary: str
    detail: str
    occurrence_count: int
    occurred_at: str
    first_occurred_at: str
    last_occurred_at: str
    acknowledged_at: str | None
    resolved_at: str | None
    correlation_uuid: str | None


@dataclass(frozen=True)
class APIAlertReviewResult:
    alert_uuid: str
    idempotency_key: str
    write_status: str  # not_sent, confirmed (human review), rejected, unconfirmed
    registered: APIAlert | None  # Response-time projection, NOT current state.
    error_code: str | None


def _alert(row):
    _record(row, _FIELDS)
    return APIAlert(
        _uuid(row['alert_uuid']), _key(row['alert_key']),
        _choice(row['severity'], _SEVERITIES),
        _choice(row['subject_type'], ('sensor', 'device', 'actuator', 'command', 'dosing', 'automation')),
        _content(row['subject_key'], 100), _choice(row['status_key'], _STATUSES),
        _content(row['summary'], 160), _content(row['detail'], 500),
        _integer(row['occurrence_count']), _timestamp(row['occurred_at']),
        _timestamp(row['first_occurred_at']), _timestamp(row['last_occurred_at']),
        _timestamp(row['acknowledged_at'], True), _timestamp(row['resolved_at'], True),
        None if row['correlation_uuid'] is None else _uuid(row['correlation_uuid']))


class APIAlerts:
    def __init__(self, session):
        self.session, self.client, self.config = session, session.api, session.api.config

    def _current(self, generation):
        return (type(generation) is int and generation == self.session.generation
                and self.session.api is self.client and self.client.config == self.config)

    def _check(self, generation):
        if not self._current(generation):
            raise APIError('cancelled')

    def alerts(self, *, limit=25, cursor=None, status_key=None, severity=None, expected_generation):
        query = _query(limit, cursor)
        if status_key is not None:
            query['status_key'] = _choice(status_key, _STATUSES)
        if severity is not None:
            query['severity'] = _choice(severity, _SEVERITIES)
        self._check(expected_generation)

        def operation(access):
            self._check(expected_generation)
            envelope = self.client._call('GET', 'sites/' + self.config.site_key + '/alerts',
                                         bearer=access, query=query, page=True)
            self._check(expected_generation)
            rows, more, following = _page_parts(envelope)
            if len(rows) > limit or (more and following == cursor):
                raise APIError('invalid_response')
            items = tuple(_alert(row) for row in rows)
            if len({item.alert_uuid for item in items}) != len(items):
                raise APIError('invalid_response')
            return APIPage(items, more, following)

        return self.session.read(operation, scope='alert:read', expected_generation=expected_generation)

    def acknowledge(self, alert_uuid, *, expected_generation):
        key, idempotency = _uuid(alert_uuid), str(uuid4())
        dispatched, registered = False, None
        status, error_code = 'not_sent', None

        def operation(access):
            nonlocal dispatched, registered
            self._check(expected_generation)
            dispatched = True  # Attempt, not proof of receipt.
            row = self.client._call('POST', 'sites/' + self.config.site_key + '/alerts/'
                                    + key + '/acknowledgements', payload={}, bearer=access,
                                    expected=201, headers={'Idempotency-Key': idempotency})
            item = _alert(row)
            # Idempotent replay can return an incident resolved AFTER review.
            if (item.alert_uuid != key or item.acknowledged_at is None
                    or item.status_key not in ('acknowledged', 'resolved')):
                raise APIError('invalid_response')
            registered = item
            return item

        try:
            self._check(expected_generation)
            self.session.acknowledge_alert(operation, expected_generation=expected_generation)
            status = 'confirmed'
        except APIError as error:
            error_code = error.code
            if registered is not None:
                status = 'confirmed'  # Valid response before invalidation, not a rollback.
            elif dispatched:
                status = 'rejected' if error.code in ('unauthorized', 'forbidden', 'conflict') else 'unconfirmed'
        if not self._current(expected_generation):
            registered = None  # Never deliver previous-account data to a new context.
        # No GET-by-UUID exists for alerts. A later list is another observation,
        # not proof that this actor/key caused a review after a lost response.
        return APIAlertReviewResult(key, idempotency, status, registered, error_code)
