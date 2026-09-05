from datetime import datetime, timedelta, timezone

from dateutil.relativedelta import relativedelta


MEASUREMENT_KEYS = (
    "ph",
    "orp",
    "water_temperature",
    "water_level",
    "air_temperature",
    "air_humidity",
)


def to_utc_naive(value):
    """Convert an aware datetime to the Core UTC DATETIME contract."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Se requiere un datetime con zona horaria.")
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def utc_naive_to_local(value, target_timezone=None):
    """Convert a Core UTC DATETIME to a naive Desktop display value."""
    if value is None:
        return None

    utc_value = value
    if value.tzinfo is None or value.utcoffset() is None:
        utc_value = value.replace(tzinfo=timezone.utc)
    else:
        utc_value = value.astimezone(timezone.utc)

    local_value = (
        utc_value.astimezone(target_timezone)
        if target_timezone is not None
        else utc_value.astimezone()
    )
    return local_value.replace(tzinfo=None)


def averages_to_legacy_tuple(row, empty_value=None):
    """Preserve the six-position tuple consumed by HistoryView."""
    if not row:
        return tuple(empty_value for _ in MEASUREMENT_KEYS)

    return tuple(
        row.get(key) if row.get(key) is not None else empty_value
        for key in MEASUREMENT_KEYS
    )


def snapshot_to_legacy_tuple(row, target_timezone=None):
    """Preserve values plus the local, naive captured-at position."""
    return (
        *(row[key] for key in MEASUREMENT_KEYS),
        utc_naive_to_local(row["captured_at"], target_timezone),
    )


def local_period_start_utc(months, now=None):
    """Return local-midnight rolling boundary in Core UTC form."""
    local_now = now or datetime.now().astimezone()
    if local_now.tzinfo is None or local_now.utcoffset() is None:
        raise ValueError("now debe incluir una zona horaria.")
    local_midnight = local_now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    return to_utc_naive(local_midnight - relativedelta(months=months))


def recent_week_periods(weeks=4, now=None):
    """Build oldest-to-newest rolling seven-day local periods."""
    if weeks <= 0:
        return []
    end_local = now or datetime.now().astimezone()
    start_local = end_local - timedelta(days=7 * weeks)
    return [
        (
            start_local + timedelta(days=7 * offset),
            start_local + timedelta(days=7 * (offset + 1)),
        )
        for offset in range(weeks)
    ]


def recent_month_periods(months, now=None):
    """Build oldest-to-newest rolling month-sized local periods."""
    if months <= 0:
        return []
    end_local = now or datetime.now().astimezone()
    start_local = end_local - relativedelta(months=months)
    return [
        (
            start_local + relativedelta(months=offset),
            start_local + relativedelta(months=offset + 1),
        )
        for offset in range(months)
    ]


def date_range_labels(*, weeks=False, months=False, now=None):
    """Build labels aligned with the chronological aggregate periods."""
    if weeks:
        return [
            f"{start:%b %d} - {end:%b %d}"
            for start, end in recent_week_periods(4, now=now)
        ]
    if months:
        return [
            f"{start:%b} - {end:%b}"
            for start, end in recent_month_periods(months, now=now)
        ]
    return []
