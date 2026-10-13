from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4

from models.repositories.base import RepositoryBase


SENSOR_KEYS = (
    "ph",
    "orp",
    "water_temperature",
    "water_level",
    "air_temperature",
    "air_humidity",
)
HISTORY_FETCH_BATCH_ROWS = 512


def _to_utc_naive(value=None):
    """
    Return a naive datetime whose value represents UTC.

    MariaDB DATETIME does not store timezone information, so
    HydroBox stores UTC wall-clock values by contract.

    Externally supplied datetimes must be timezone-aware to
    prevent silently confusing local time with UTC.
    """
    if value is None:
        return datetime.now(timezone.utc).replace(
            tzinfo=None
        )

    if (
        value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise ValueError(
            "captured_at debe incluir información "
            "de zona horaria."
        )

    return value.astimezone(
        timezone.utc
    ).replace(
        tzinfo=None
    )


class MeasurementRepository(RepositoryBase):
    """
    Persistence layer for HydroBox DB v2 telemetry.

    Writes are normalized into:
        measurement_batches
        measurement_values

    Reads use:
        measurement_snapshots
    """

    @staticmethod
    def _resolve_active_cycle(cursor):
        cursor.execute(
            """
            SELECT
                crop_cycle_id,
                crop_id
            FROM crop_cycles
            WHERE is_active = 1
            ORDER BY
                COALESCE(started_at, created_at) DESC,
                crop_cycle_id DESC
            LIMIT 2
            """
        )

        rows = cursor.fetchall()

        if len(rows) > 1:
            raise RuntimeError(
                "Se detectó más de un ciclo de cultivo activo."
            )

        return rows[0] if rows else None

    @staticmethod
    def _resolve_cycle_crop(
        cursor,
        crop_cycle_id,
    ):
        cursor.execute(
            """
            SELECT crop_id
            FROM crop_cycles
            WHERE crop_cycle_id = %s
            LIMIT 1
            """,
            (crop_cycle_id,),
        )

        row = cursor.fetchone()

        if row is None:
            raise ValueError(
                "El crop_cycle_id indicado no existe."
            )

        return row["crop_id"]

    @staticmethod
    def _load_sensor_ids(
        cursor,
        sensor_keys,
    ):
        placeholders = ", ".join(
            ["%s"] * len(sensor_keys)
        )

        cursor.execute(
            f"""
            SELECT
                sensor_id,
                sensor_key
            FROM sensors
            WHERE
                is_active = 1
                AND sensor_key IN ({placeholders})
            """,
            tuple(sensor_keys),
        )

        sensor_ids = {
            row["sensor_key"]: row["sensor_id"]
            for row in cursor.fetchall()
        }

        missing = set(sensor_keys) - set(sensor_ids)

        if missing:
            raise RuntimeError(
                "Faltan sensores DB v2 requeridos: "
                + ", ".join(sorted(missing))
            )

        return sensor_ids

    def save_snapshot(
        self,
        *,
        ph=None,
        orp=None,
        water_temperature=None,
        water_level=None,
        air_temperature=None,
        air_humidity=None,
        captured_at=None,
        crop_id=None,
        crop_cycle_id=None,
        source_key="desktop",
        source_record_key=None,
        event_uuid=None,
        allow_empty=False,
    ):
        readings = {
            "ph": ph,
            "orp": orp,
            "water_temperature": water_temperature,
            "water_level": water_level,
            "air_temperature": air_temperature,
            "air_humidity": air_humidity,
        }

        present_readings = {
            key: value
            for key, value in readings.items()
            if value is not None
        }

        if not present_readings and not allow_empty:
            return None

        captured_at = _to_utc_naive(captured_at)
        event_uuid = event_uuid or str(uuid4())

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            if (
                crop_id is None
                and crop_cycle_id is None
            ):
                active_cycle = (
                    self._resolve_active_cycle(cursor)
                )

                if active_cycle is not None:
                    crop_cycle_id = (
                        active_cycle["crop_cycle_id"]
                    )
                    crop_id = active_cycle["crop_id"]

            elif (
                crop_cycle_id is not None
                and crop_id is None
            ):
                crop_id = self._resolve_cycle_crop(
                    cursor,
                    crop_cycle_id,
                )

            sensor_ids = (
                self._load_sensor_ids(
                    cursor,
                    tuple(present_readings.keys()),
                )
                if present_readings
                else {}
            )

            cursor.execute(
                """
                INSERT INTO measurement_batches
                (
                    event_uuid,
                    crop_id,
                    crop_cycle_id,
                    source_key,
                    source_record_key,
                    captured_at
                )
                VALUES
                (
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s
                )
                """,
                (
                    event_uuid,
                    crop_id,
                    crop_cycle_id,
                    source_key,
                    source_record_key,
                    captured_at,
                ),
            )

            measurement_batch_id = (
                cursor.lastrowid
            )

            values = [
                (
                    measurement_batch_id,
                    sensor_ids[sensor_key],
                    value,
                )
                for sensor_key, value
                in present_readings.items()
            ]

            if values:
                cursor.executemany(
                    """
                    INSERT INTO measurement_values
                    (
                        measurement_batch_id,
                        sensor_id,
                        value
                    )
                    VALUES (%s, %s, %s)
                    """,
                    values,
                )

            connection.commit()

            return {
                "measurement_batch_id":
                    measurement_batch_id,
                "event_uuid":
                    event_uuid,
            }

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_snapshot_by_event_uuid(
        self,
        event_uuid,
    ):
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT
                    measurement_batch_id,
                    event_uuid,
                    crop_id,
                    crop_key,
                    crop_name,
                    crop_cycle_id,
                    source_key,
                    source_record_key,
                    captured_at,
                    ingested_at,
                    ph,
                    orp,
                    water_temperature,
                    water_level,
                    air_temperature,
                    air_humidity
                FROM measurement_snapshots
                WHERE event_uuid = %s
                LIMIT 1
                """,
                (event_uuid,),
            )

            return cursor.fetchone()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_recent_snapshots(
        self,
        limit=10,
    ):
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT
                    measurement_batch_id,
                    event_uuid,
                    crop_id,
                    crop_key,
                    crop_name,
                    crop_cycle_id,
                    source_key,
                    source_record_key,
                    captured_at,
                    ingested_at,
                    ph,
                    orp,
                    water_temperature,
                    water_level,
                    air_temperature,
                    air_humidity
                FROM measurement_snapshots
                ORDER BY
                    captured_at DESC,
                    measurement_batch_id DESC
                LIMIT %s
                """,
                (int(limit),),
            )

            return cursor.fetchall()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_latest_readings(self):
        """Return the latest non-missing value for every canonical sensor."""
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            readings = {}
            for sensor_key in SENSOR_KEYS:
                # sensor_key comes only from the constant allow-list above and
                # is therefore safe to use as an identifier.
                cursor.execute(
                    f"""
                    SELECT
                        event_uuid,
                        captured_at,
                        `{sensor_key}` AS value
                    FROM measurement_snapshots
                    WHERE `{sensor_key}` IS NOT NULL
                    ORDER BY captured_at DESC, measurement_batch_id DESC
                    LIMIT 1
                    """
                )
                row = cursor.fetchone()
                if row is not None:
                    row["sensor_key"] = sensor_key
                    readings[sensor_key] = row
            return readings
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def get_history_rows(self, *, start_at=None, end_at=None):
        """Seven-column History projection; full snapshot API stays unchanged."""
        with self.stream_history_rows(start_at=start_at, end_at=end_at) as rows:
            return list(rows)

    @contextmanager
    def stream_history_rows(self, *, start_at=None, end_at=None):
        """Own an unbuffered read until EOF or context exit; never reuse it."""
        connection = self._connect()
        cursor = None
        rows = None
        try:
            cursor = connection.cursor(dictionary=False, buffered=False)
            conditions, params = [], []
            if start_at is not None:
                conditions.append('captured_at >= %s')
                params.append(start_at)
            if end_at is not None:
                conditions.append('captured_at < %s')
                params.append(end_at)
            where_clause = 'WHERE ' + ' AND '.join(conditions) if conditions else ''
            cursor.execute(f"""
                SELECT ph, orp, water_temperature, water_level,
                       air_temperature, air_humidity, captured_at
                FROM measurement_snapshots
                {where_clause}
                ORDER BY captured_at DESC, measurement_batch_id DESC
            """, tuple(params))
            def read_rows():
                while True:
                    batch = cursor.fetchmany(HISTORY_FETCH_BATCH_ROWS)
                    if not isinstance(batch, (list, tuple)) or len(batch) > HISTORY_FETCH_BATCH_ROWS:
                        raise ValueError('Invalid history read batch')
                    if not batch:
                        return
                    yield from batch
            rows = read_rows()
            yield rows
        finally:
            try:
                if rows is not None:
                    rows.close()
                # Pure Connector/Python rejects close() with unread results.
                # Discard this dedicated connection instead of draining/reusing it.
                if cursor is not None and getattr(connection, 'unread_result', False) is not True:
                    cursor.close()
            finally:
                connection.close()

    def get_snapshots(
        self,
        *,
        start_at=None,
        end_at=None,
    ):
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            conditions = []
            params = []

            if start_at is not None:
                conditions.append(
                    "captured_at >= %s"
                )
                params.append(start_at)

            if end_at is not None:
                conditions.append(
                    "captured_at < %s"
                )
                params.append(end_at)

            where_clause = ""

            if conditions:
                where_clause = (
                    "WHERE "
                    + " AND ".join(conditions)
                )

            cursor.execute(
                f"""
                SELECT
                    measurement_batch_id,
                    event_uuid,
                    crop_id,
                    crop_key,
                    crop_name,
                    crop_cycle_id,
                    source_key,
                    source_record_key,
                    captured_at,
                    ingested_at,
                    ph,
                    orp,
                    water_temperature,
                    water_level,
                    air_temperature,
                    air_humidity
                FROM measurement_snapshots
                {where_clause}
                ORDER BY
                    captured_at DESC,
                    measurement_batch_id DESC
                """,
                tuple(params),
            )

            return cursor.fetchall()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_averages(
        self,
        *,
        start_at=None,
        end_at=None,
    ):
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            conditions = []
            params = []

            if start_at is not None:
                conditions.append(
                    "captured_at >= %s"
                )
                params.append(start_at)

            if end_at is not None:
                conditions.append(
                    "captured_at < %s"
                )
                params.append(end_at)

            where_clause = ""

            if conditions:
                where_clause = (
                    "WHERE "
                    + " AND ".join(conditions)
                )

            cursor.execute(
                f"""
                SELECT
                    AVG(ph) AS ph,
                    AVG(orp) AS orp,
                    AVG(water_temperature)
                        AS water_temperature,
                    AVG(water_level)
                        AS water_level,
                    AVG(air_temperature)
                        AS air_temperature,
                    AVG(air_humidity)
                        AS air_humidity
                FROM measurement_snapshots
                {where_clause}
                """,
                tuple(params),
            )

            return cursor.fetchone()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()
