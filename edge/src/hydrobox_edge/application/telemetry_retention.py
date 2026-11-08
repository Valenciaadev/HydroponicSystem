"""Bounded, read-only inventory for the accepted 30-day telemetry policy.

An expired confirmation is necessary, but is NOT an authorization to purge:
active evidence and duplicate/recovery markers still require preservation.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Any
import hashlib

from ..domain.local_recovery import parse_utc
from ..domain.sync_v1 import canonical_json, event_uuid_for
from ..domain.telemetry import SENSOR_UNITS
from ..ports.event_store import EventStore


@dataclass(frozen=True)
class TelemetryRetentionAssessment:
    boot_id: str
    batch_seq: int
    reason: str
    sample_count: int


@dataclass(frozen=True)
class TelemetryRetentionPage:
    assessments: tuple[TelemetryRetentionAssessment, ...]
    next_after: tuple[str, int] | None


def audit_telemetry_retention(
    store: EventStore, *, site_key: str, device_key: str, now: datetime,
    limit: int = 32, after: tuple[str, int] | None = None,
) -> TelemetryRetentionPage:
    """Classify at most one page without changing store or cursor metadata.

    Caller supplies trusted time; this function never derives it from receipts,
    cache age, a monotonic counter or an unverified remote clock.
    """
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("retention requires explicit timezone-aware time")
    # Also validates the scope before any query, even for an empty inventory.
    event_uuid_for(site_key, device_key, 'retention-scope-validation')
    cutoff = now.astimezone(timezone.utc) - timedelta(days=30)
    rows = store.telemetry_retention_page(limit=limit, after=after)
    assessments = tuple(TelemetryRetentionAssessment(
        row['boot_id'], row['batch_seq'],
        _classify(store, row, site_key=site_key, device_key=device_key, cutoff=cutoff),
        len(row['readings']),
    ) for row in rows)
    cursor = None if not rows else (rows[-1]['boot_id'], rows[-1]['batch_seq'])
    return TelemetryRetentionPage(assessments, cursor)


def _classify(store, row, *, site_key, device_key, cutoff):
    if row['status'] not in {'complete', 'partial'}:
        return 'open'
    readings = row['readings']
    if not readings:
        return 'no_payload'
    try:
        first, last, closed = (parse_utc(row[key]) for key in
                               ('first_observed_at', 'last_observed_at', 'closed_at'))
    except ValueError:
        return 'invalid_time'
    if not first <= last <= closed:
        return 'invalid_time'
    if closed >= cutoff:
        return 'within_retention'
    if len(row['sample_facts']) != len(readings):
        return 'inconsistent_payload'
    for reading, fact in zip(readings, row['sample_facts']):
        semantic = {key: value for key, value in reading.items() if key != 'edge_session'}
        if (fact['sample_index'] != reading.get('index')
                or SENSOR_UNITS.get(reading.get('sensor_key')) != reading.get('unit')
                or hashlib.sha256(canonical_json(semantic).encode('ascii')).hexdigest() != fact['payload_hash']):
            return 'inconsistent_payload'
        try:
            observed = parse_utc(fact['observed_at'])
        except ValueError:
            return 'invalid_time'
        if not first <= observed <= last:
            return 'invalid_time'
    prefix = f"{row['boot_id']}:{row['batch_seq']}"
    key = f'telemetry-batch:{prefix}'
    summary = store.outbox_record_by_key(key)
    if summary is None or summary['topic'] != 'telemetry_batch':
        return 'missing_confirmation'
    payload = summary['payload']
    indices = [reading.get('index') for reading in readings]
    if (len(readings) > 6 or any(type(index) is not int or not 0 <= index <= 5 for index in indices)
            or len(set(indices)) != len(indices) or (row['status'] == 'complete' and len(readings) != 6)
            or payload.get('boot_id') != row['boot_id'] or payload.get('batch_seq') != row['batch_seq']
            or payload.get('status') != row['status'] or payload.get('closed_at') != row['closed_at']
            or payload.get('received_indices') != indices):
        return 'inconsistent_payload'
    expected = event_uuid_for(site_key, device_key, key)
    reason = _confirmation_reason(summary, expected, closed, cutoff)
    if reason:
        return reason
    for reading in readings:
        if reading.get('boot_id') != row['boot_id'] or reading.get('batch_seq') != row['batch_seq']:
            return 'inconsistent_payload'
        item = store.outbox_record_by_key(f"telemetry:{prefix}:{reading['index']}")
        if item is None or item['topic'] != 'telemetry':
            return 'missing_confirmation'
        if item['payload'] != reading:
            return 'inconsistent_payload'
        reason = _confirmation_reason(item, expected, closed, cutoff)
        if reason:
            return reason
        if item['receipt'] != summary['receipt']:
            return 'inconsistent_confirmation'
    return 'expired_confirmed_requires_pin_review'


def plan_telemetry_retention(
    store: EventStore, *, site_key: str, device_key: str, now: datetime,
    limit: int = 32, after: tuple[str, int] | None = None,
) -> TelemetryRetentionPage:
    """Protect latest readings and all surviving rule references; still read-only.

    A later writer MUST recalculate this plan inside its own transaction.
    Neither a returned page nor a prior audit is a reusable deletion permit.
    """
    page = audit_telemetry_retention(store, site_key=site_key, device_key=device_key,
                                    now=now, limit=limit, after=after)
    latest = {record['evidence_key'] for key in SENSOR_UNITS
              if (record := store.latest_telemetry(key)) is not None}
    assessments = []
    for item in page.assessments:
        if item.reason != 'expired_confirmed_requires_pin_review':
            assessments.append(item)
            continue
        record = store.telemetry_batch_record(item.boot_id, item.batch_seq)
        keys = tuple(f"telemetry:{item.boot_id}:{item.batch_seq}:{reading['index']}"
                     for reading in record['readings'])
        reason = 'ready_for_transactional_review'
        if latest.intersection(keys):
            reason = 'protected_latest_reading'
        elif store.telemetry_evidence_pins(keys):
            reason = 'protected_rule_evidence'
        assessments.append(replace(item, reason=reason))
    return TelemetryRetentionPage(tuple(assessments), page.next_after)


def _confirmation_reason(item: Mapping[str, Any], expected: str, closed: datetime, cutoff: datetime):
    if item['status'] != 'sent' or item['receipt_status'] not in {'accepted', 'duplicate'}:
        return 'not_confirmed'
    receipt = item['receipt']
    if (not isinstance(receipt, Mapping)
            or frozenset(receipt) != {'event_uuid', 'status', 'received_at', 'error'}
            or receipt['event_uuid'] != expected or receipt['status'] != item['receipt_status']
            or receipt['error'] is not None or item['terminal_at'] != receipt['received_at']):
        return 'inconsistent_confirmation'
    try:
        received = parse_utc(receipt['received_at'])
    except ValueError:
        return 'invalid_time'
    if received < closed:
        return 'invalid_time'
    return 'within_retention' if received >= cutoff else None
