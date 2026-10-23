"""Full-period History projection on existing paginated telemetry GETs.

Worker-only, O(N) time/storage for the requested period, not a server snapshot
transaction. A fixed capture cutoff excludes future/new live captures; late
backfills may be observed on a later refresh. No cache, DB or mutation.
"""
from datetime import datetime, timezone
import math

from models.telemetry_compatibility import (
    MEASUREMENT_KEYS, _local_now, date_range_labels, local_period_start_utc,
    recent_month_periods, recent_week_periods, utc_naive_to_local,
)
from services.api_client import APIError


FILTER_MONTHS = {"Todo": None, "Mes anterior": 1, "Último trimestre": 3,
                 "Último semestre": 6, "Último año": 12}


def read_api_history(monitoring, filter_name, *, expected_generation, now=None, cancelled=None):
    if filter_name not in FILTER_MONTHS:
        raise ValueError("Unsupported history filter")
    now = _local_now(now)  # One civil clock/zone for rows, filters and labels.
    months = FILTER_MONTHS[filter_name]
    start = local_period_start_utc(months, now).replace(tzinfo=timezone.utc) if months else None
    end = now.astimezone(timezone.utc)
    periods = ([] if months is None else recent_week_periods(now=now) if months == 1
               else recent_month_periods(months, now=now))
    periods = tuple((a.astimezone(timezone.utc), b.astimezone(timezone.utc)) for a, b in periods)
    samples = [[[] for _ in MEASUREMENT_KEYS] for _ in range(len(periods) or 1)]
    rows, seen_events, seen_cursors = [], set(), set()
    cursor, previous = None, None

    def check():
        if cancelled is not None and cancelled.is_set():
            raise APIError("cancelled")
        if monitoring.session.generation != expected_generation:
            raise APIError("cancelled")

    def stamp(value):
        return value.isoformat(timespec="microseconds").replace("+00:00", "Z")

    while True:
        check()
        page = monitoring.measurements(
            captured_from=stamp(start) if start else None, captured_before=stamp(end),
            limit=100, cursor=cursor, expected_generation=expected_generation)
        check()
        for item in page.items:
            check()
            captured = datetime.fromisoformat(item.captured_at.replace("Z", "+00:00"))
            order = captured, item.event_uuid
            if (item.event_uuid in seen_events or (previous is not None and order >= previous)
                    or captured >= end or (start is not None and captured < start)):
                raise APIError("invalid_response")
            previous = order
            seen_events.add(item.event_uuid)
            readings = {value.sensor_key: value.value for value in item.readings}
            values = tuple(readings.get(key) for key in MEASUREMENT_KEYS)
            rows.append((*values, utc_naive_to_local(captured, now.tzinfo)))
            bucket = (0 if not periods else next(
                (i for i, (a, b) in enumerate(periods) if a <= captured < b), None))
            if bucket is not None:
                for index, value in enumerate(values):
                    if value is not None:
                        samples[bucket][index].append(value)
        if not page.has_more:
            break
        if not page.items or not page.next_cursor or page.next_cursor in seen_cursors:
            raise APIError("invalid_response")
        cursor = page.next_cursor
        seen_cursors.add(cursor)

    check()
    # Preserve missing readings/empty buckets as None, never synthetic zeros.
    averages = tuple(tuple(math.fsum(value / len(series) for value in series) if series else None
                           for series in bucket) for bucket in samples)
    labels = tuple(date_range_labels(weeks=True, now=now) if months == 1 else
                   date_range_labels(months=months, now=now) if months else ())
    check()
    return {"filter": filter_name, "rows": tuple(rows),
            "values": (averages if periods else averages[0]) if rows else (),
            "labels": labels if rows else ()}
