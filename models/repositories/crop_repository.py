from datetime import datetime, timezone
from uuid import uuid4

from models.db_connection import connect_v2_db


def _utc_now_naive():
    """
    Return the current UTC instant using the HydroBox DB v2
    naive-DATETIME UTC contract.
    """
    return datetime.now(
        timezone.utc
    ).replace(
        tzinfo=None
    )


class CropRepository:
    """
    Persistence boundary for HydroBox crops and crop cycles.

    HydroBox currently represents one physical growing system,
    so at most one crop cycle may be active globally.

    The database enforces that invariant through
    crop_cycles_uq_single_active. This repository also
    serializes crop-selection transactions by locking the
    enabled crop catalog before changing the active cycle.
    """

    def _connect(self):
        connection = connect_v2_db()

        if connection is None:
            raise RuntimeError(
                "No fue posible conectar "
                "a HydroBox DB v2."
            )

        return connection

    def list_crops(self):
        """
        Return enabled crops and whether each one owns the
        currently active crop cycle.
        """
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT
                    c.crop_id,
                    c.crop_key,
                    c.name,
                    c.default_cycle_days,
                    c.is_active AS catalog_active,
                    CASE
                        WHEN cc.crop_cycle_id IS NULL
                            THEN 0
                        ELSE 1
                    END AS selected,
                    cc.crop_cycle_id,
                    cc.cycle_uuid,
                    cc.started_at
                FROM crops AS c
                LEFT JOIN crop_cycles AS cc
                    ON cc.crop_id = c.crop_id
                    AND cc.is_active = 1
                WHERE c.is_active = 1
                ORDER BY c.crop_id
                """
            )

            return cursor.fetchall()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_active_cycle(self):
        """
        Return the single active crop cycle, or None.
        """
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT
                    cc.crop_cycle_id,
                    cc.cycle_uuid,
                    cc.crop_id,
                    c.crop_key,
                    c.name AS crop_name,
                    cc.started_at,
                    cc.ended_at,
                    cc.planned_duration_days,
                    cc.is_active,
                    cc.source,
                    cc.created_at,
                    cc.updated_at
                FROM crop_cycles AS cc
                INNER JOIN crops AS c
                    ON c.crop_id = cc.crop_id
                WHERE cc.is_active = 1
                ORDER BY cc.crop_cycle_id
                LIMIT 2
                """
            )

            rows = cursor.fetchall()

            if len(rows) > 1:
                raise RuntimeError(
                    "La DB contiene más de "
                    "un crop_cycle activo."
                )

            if not rows:
                return None

            return rows[0]

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def select_crop(
        self,
        crop_id,
        source="desktop",
    ):
        """
        Select one crop by closing the previous active cycle and
        starting a new one.

        Selecting the already-active crop is idempotent and does
        not create another cycle.
        """
        try:
            crop_id = int(crop_id)
        except (TypeError, ValueError) as error:
            raise ValueError(
                "crop_id debe ser un entero válido."
            ) from error

        if crop_id <= 0:
            raise ValueError(
                "crop_id debe ser mayor que cero."
            )

        source = str(source).strip()

        if not source:
            raise ValueError(
                "source no puede estar vacío."
            )

        if len(source) > 32:
            raise ValueError(
                "source excede 32 caracteres."
            )

        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()

            cursor = connection.cursor(
                dictionary=True
            )

            # Global serialization point for crop selection.
            #
            # Every selector locks the same enabled crop catalog
            # rows in the same order before inspecting/changing
            # crop_cycles.
            cursor.execute(
                """
                SELECT
                    crop_id,
                    crop_key,
                    name,
                    default_cycle_days
                FROM crops
                WHERE is_active = 1
                ORDER BY crop_id
                FOR UPDATE
                """
            )

            available_crops = cursor.fetchall()

            target_crop = next(
                (
                    row
                    for row in available_crops
                    if row["crop_id"] == crop_id
                ),
                None,
            )

            if target_crop is None:
                raise ValueError(
                    "El cultivo solicitado no existe "
                    "o está inactivo."
                )

            cursor.execute(
                """
                SELECT
                    crop_cycle_id,
                    cycle_uuid,
                    crop_id,
                    started_at,
                    ended_at,
                    planned_duration_days,
                    is_active,
                    source,
                    created_at,
                    updated_at
                FROM crop_cycles
                WHERE is_active = 1
                ORDER BY crop_cycle_id
                LIMIT 2
                FOR UPDATE
                """
            )

            active_rows = cursor.fetchall()

            if len(active_rows) > 1:
                raise RuntimeError(
                    "La DB contiene más de "
                    "un crop_cycle activo."
                )

            current_cycle = (
                active_rows[0]
                if active_rows
                else None
            )

            if (
                current_cycle is not None
                and current_cycle["crop_id"]
                == crop_id
            ):
                connection.commit()

                return current_cycle

            transition_at = _utc_now_naive()

            if current_cycle is not None:
                cursor.execute(
                    """
                    UPDATE crop_cycles
                    SET
                        is_active = 0,
                        ended_at = %s,
                        updated_at = %s
                    WHERE crop_cycle_id = %s
                      AND is_active = 1
                    """,
                    (
                        transition_at,
                        transition_at,
                        current_cycle[
                            "crop_cycle_id"
                        ],
                    ),
                )

                if cursor.rowcount != 1:
                    raise RuntimeError(
                        "No fue posible cerrar "
                        "el ciclo activo anterior."
                    )

            cycle_uuid = str(
                uuid4()
            )

            cursor.execute(
                """
                INSERT INTO crop_cycles
                (
                    cycle_uuid,
                    crop_id,
                    started_at,
                    planned_duration_days,
                    is_active,
                    source
                )
                VALUES
                (
                    %s,
                    %s,
                    %s,
                    %s,
                    1,
                    %s
                )
                """,
                (
                    cycle_uuid,
                    crop_id,
                    transition_at,
                    target_crop[
                        "default_cycle_days"
                    ],
                    source,
                ),
            )

            crop_cycle_id = (
                cursor.lastrowid
            )

            cursor.execute(
                """
                SELECT
                    crop_cycle_id,
                    cycle_uuid,
                    crop_id,
                    started_at,
                    ended_at,
                    planned_duration_days,
                    is_active,
                    source,
                    created_at,
                    updated_at
                FROM crop_cycles
                WHERE crop_cycle_id = %s
                """,
                (crop_cycle_id,),
            )

            new_cycle = cursor.fetchone()

            connection.commit()

            return new_cycle

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()
