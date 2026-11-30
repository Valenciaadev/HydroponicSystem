import os
from datetime import datetime, timedelta, timezone

from dateutil.relativedelta import relativedelta
from dateutil import tz
import pytz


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


def _system_timezone():
    """Keep the OS-local policy, but retain rules rather than today's offset."""
    zone = tz.tzwinlocal() if os.name == "nt" else tz.gettz()
    if zone is None:
        raise ValueError("No se pudo determinar la zona horaria local.")
    return zone


def _local_now(now):
    value = datetime.now(_system_timezone()) if now is None else now
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("now debe incluir una zona horaria.")
    return value


def _civil_boundary(wall_value, zone):
    """Resolve each calendar endpoint; never guess an ambiguous/missing time."""
    localize = getattr(zone, "localize", None)
    if callable(localize):
        try:
            return localize(wall_value, is_dst=None)
        except pytz.InvalidTimeError as error:
            raise ValueError("El límite horario local es ambiguo o inexistente.") from error
    value = wall_value.replace(tzinfo=zone, fold=0)
    if not tz.datetime_exists(value) or tz.datetime_ambiguous(value):
        raise ValueError("El límite horario local es ambiguo o inexistente.")
    return value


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


def history_row_to_legacy_tuple(row, target_timezone=None):
    """Convert a compact seven-column Core row, retaining the display policy."""
    if not isinstance(row, (list, tuple)) or len(row) != 7:
        raise ValueError('Invalid compact history row')
    return (*row[:6], utc_naive_to_local(row[6], target_timezone))


def local_period_start_utc(months, now=None):
    """Return local-midnight rolling boundary in Core UTC form."""
    local_now = _local_now(now)
    local_midnight = local_now.replace(
        tzinfo=None,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    boundary = _civil_boundary(
        local_midnight - relativedelta(months=months), local_now.tzinfo
    )
    return to_utc_naive(boundary)


def recent_week_periods(weeks=4, now=None):
    """Build oldest-to-newest rolling seven-day local periods."""
    if weeks <= 0:
        return []
    end_local = _local_now(now)
    wall_end = end_local.replace(tzinfo=None)
    boundaries = [
        _civil_boundary(wall_end - timedelta(days=7 * offset), end_local.tzinfo)
        for offset in range(weeks, 0, -1)
    ] + [end_local]
    return list(zip(boundaries, boundaries[1:]))


def recent_month_periods(months, now=None):
    """Build oldest-to-newest rolling month-sized local periods."""
    if months <= 0:
        return []
    end_local = _local_now(now)
    wall_end = end_local.replace(tzinfo=None)
    # Anchor every boundary to the original end, not a clipped February date.
    boundaries = [
        _civil_boundary(wall_end - relativedelta(months=offset), end_local.tzinfo)
        for offset in range(months, 0, -1)
    ] + [end_local]
    return list(zip(boundaries, boundaries[1:]))


def date_range_labels(*, weeks=False, months=False, now=None):
    """Build labels aligned with the chronological aggregate periods."""
    if weeks:
        return [
            f"{start:%d/%m} - {end:%d/%m}"
            for start, end in recent_week_periods(4, now=now)
        ]
    if months:
        names = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
        return [
            f"{names[start.month - 1]} - {names[end.month - 1]}"
            for start, end in recent_month_periods(months, now=now)
        ]
    return []
