from datetime import datetime, time, timedelta, timezone

import pytz


class ScheduleCalculator:
    """Calculate durable UTC cursors from HydroBox schedule definitions."""

    @staticmethod
    def normalize_utc_naive(value, field_name="datetime"):
        if not isinstance(value, datetime):
            raise ValueError(f"{field_name} debe ser datetime.")

        if value.tzinfo is None:
            return value

        return value.astimezone(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def normalize_time_of_day(value):
        if isinstance(value, timedelta):
            total_seconds = int(value.total_seconds())

            if not 0 <= total_seconds < 86400:
                raise ValueError("time_of_day está fuera del día.")

            hours, remainder = divmod(total_seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            return time(hours, minutes, seconds)

        if isinstance(value, time):
            return value.replace(tzinfo=None, microsecond=0)

        if isinstance(value, str):
            parts = value.strip().split(":")

            if len(parts) not in (2, 3):
                raise ValueError("time_of_day debe usar HH:MM o HH:MM:SS.")

            try:
                numbers = [int(part) for part in parts]
                if len(numbers) == 2:
                    numbers.append(0)
                return time(*numbers)
            except (TypeError, ValueError) as error:
                raise ValueError("time_of_day no es una hora válida.") from error

        raise ValueError("time_of_day no es una hora válida.")

    @staticmethod
    def timezone(timezone_name):
        timezone_name = str(timezone_name or "").strip()

        if not timezone_name:
            raise ValueError("timezone_name es obligatorio.")

        if len(timezone_name) > 64:
            raise ValueError("timezone_name excede 64 caracteres.")

        try:
            return pytz.timezone(timezone_name)
        except pytz.UnknownTimeZoneError as error:
            raise ValueError(
                f"Timezone IANA desconocido: {timezone_name}"
            ) from error

    @staticmethod
    def _localize_deterministically(timezone_value, local_value):
        try:
            return timezone_value.localize(local_value, is_dst=None)
        except pytz.AmbiguousTimeError:
            return timezone_value.localize(local_value, is_dst=False)
        except pytz.NonExistentTimeError:
            candidate = local_value

            for _ in range(180):
                candidate += timedelta(minutes=1)
                try:
                    return timezone_value.localize(candidate, is_dst=None)
                except pytz.AmbiguousTimeError:
                    return timezone_value.localize(candidate, is_dst=False)
                except pytz.NonExistentTimeError:
                    continue

            raise ValueError(
                "No fue posible resolver una hora local inexistente."
            )

    def next_occurrence(
        self,
        *,
        schedule_type,
        after_utc,
        once_at_utc=None,
        time_of_day=None,
        timezone_name=None,
        weekdays=None,
    ):
        after_utc = self.normalize_utc_naive(after_utc, "after_utc")
        schedule_type = str(schedule_type or "").strip()

        if schedule_type == "once":
            once_at_utc = self.normalize_utc_naive(
                once_at_utc,
                "once_at_utc",
            )
            return once_at_utc if once_at_utc > after_utc else None

        if schedule_type not in ("daily", "weekdays"):
            raise ValueError("schedule_type no soportado.")

        local_time = self.normalize_time_of_day(time_of_day)
        timezone_value = self.timezone(timezone_name)
        utc_aware = pytz.utc.localize(after_utc)
        local_after = utc_aware.astimezone(timezone_value)

        weekday_set = set()
        if schedule_type == "weekdays":
            try:
                weekday_set = {int(day) for day in (weekdays or [])}
            except (TypeError, ValueError) as error:
                raise ValueError("Los weekdays deben ser enteros ISO.") from error

            if not weekday_set or any(
                day < 1 or day > 7 for day in weekday_set
            ):
                raise ValueError("weekdays requiere al menos un día ISO 1..7.")
        elif weekdays:
            raise ValueError("daily no admite weekdays.")

        for offset in range(15):
            local_date = local_after.date() + timedelta(days=offset)

            if weekday_set and local_date.isoweekday() not in weekday_set:
                continue

            local_candidate = datetime.combine(local_date, local_time)
            localized = self._localize_deterministically(
                timezone_value,
                local_candidate,
            )
            candidate_utc = localized.astimezone(pytz.utc).replace(tzinfo=None)

            if candidate_utc > after_utc:
                return candidate_utc

        raise RuntimeError("No fue posible calcular la próxima ocurrencia.")
