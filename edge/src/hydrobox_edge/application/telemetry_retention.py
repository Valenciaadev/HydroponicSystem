"""Bounded, read-only inventory for the accepted 30-day telemetry policy.

An expired confirmation is necessary, but is NOT an authorization to purge:
active evidence and duplicate/recovery markers still require preservation.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from ..domain.local_recovery import parse_utc
from ..domain.sync_v1 import event_uuid_for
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
