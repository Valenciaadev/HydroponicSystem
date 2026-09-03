from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from uuid import UUID, uuid4

from models.db_connection import connect_v2_db


_AMOUNT_QUANTUM = Decimal("0.001")
_MAX_AMOUNT_ML = Decimal("9999999.999")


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


class NutrientRepository:
    """
    Persistence boundary for HydroBox nutrients and confirmed
    nutrient applications.

    Important domain rule:

    nutrient_applications represents applications that actually
    occurred. Creating a dosing request or handing work to the
    hardware layer is NOT sufficient evidence to call
    record_application().
    """

    def _connect(self):
        connection = connect_v2_db()

        if connection is None:
            raise RuntimeError(
                "No fue posible conectar "
                "a HydroBox DB v2."
            )

        return connection

    @staticmethod
    def _normalize_key(
        value,
        field_name,
    ):
        value = str(
            value or ""
        ).strip()

        if not value:
            raise ValueError(
                f"{field_name} no puede "
                "estar vacío."
            )

        if len(value) > 50:
            raise ValueError(
                f"{field_name} excede "
                "50 caracteres."
            )

        return value

    @staticmethod
    def _normalize_amount_ml(
        amount_ml,
    ):
        try:
            amount = Decimal(
                str(amount_ml)
            )

        except (
            InvalidOperation,
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                "amount_ml debe ser "
                "un número válido."
            ) from error

        if not amount.is_finite():
            raise ValueError(
                "amount_ml debe ser "
                "un número finito."
            )

        amount = amount.quantize(
            _AMOUNT_QUANTUM,
            rounding=ROUND_HALF_UP,
        )

        if amount <= 0:
            raise ValueError(
                "amount_ml debe ser "
                "mayor a 0."
            )

        if amount > _MAX_AMOUNT_ML:
            raise ValueError(
                "amount_ml excede "
                "DECIMAL(10,3)."
            )

        return amount

    @staticmethod
    def _normalize_optional_id(
        value,
        field_name,
    ):
        if value is None:
            return None

        try:
            value = int(
                value
            )

        except (
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                f"{field_name} debe ser "
                "un entero válido."
            ) from error

        if value <= 0:
            raise ValueError(
                f"{field_name} debe ser "
                "mayor a 0."
            )

        return value

    @staticmethod
    def _normalize_uuid(
        application_uuid,
    ):
        if application_uuid is None:
            return str(
                uuid4()
            )

        try:
            return str(
                UUID(
                    str(
                        application_uuid
                    )
                )
            )

        except (
            ValueError,
            TypeError,
            AttributeError,
        ) as error:
            raise ValueError(
                "application_uuid no es "
                "un UUID válido."
            ) from error

    @staticmethod
    def _normalize_applied_at(
        applied_at,
    ):
        if applied_at is None:
            return _utc_now_naive()

        if not isinstance(
            applied_at,
            datetime,
        ):
            raise ValueError(
                "applied_at debe ser "
                "datetime o None."
            )

        if applied_at.tzinfo is not None:
            return (
                applied_at
                .astimezone(
                    timezone.utc
                )
                .replace(
                    tzinfo=None
                )
            )

        # Naive datetimes follow the existing DB v2 UTC contract.
        return applied_at

    @staticmethod
    def _normalize_notes(
        notes,
    ):
        if notes is None:
            return None

        notes = str(
            notes
        ).strip()

        if not notes:
            return None

        if len(notes) > 500:
            raise ValueError(
                "notes excede "
                "500 caracteres."
            )

        return notes

    @staticmethod
    def _nutrient_select():
        return """
            SELECT
                n.nutrient_id,
                n.nutrient_key,
                n.name,
                n.dosing_actuator_id,
                n.description,
                n.display_order,
                n.is_active,
                n.created_at,
                n.updated_at,

                a.actuator_key,
                a.name AS actuator_name,
                a.actuator_type,
                a.safe_state,
                a.is_active AS actuator_active

            FROM nutrients AS n

            INNER JOIN actuators AS a
                ON a.actuator_id =
                   n.dosing_actuator_id
        """

    def list_nutrients(
        self,
        active_only=True,
    ):
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            query = (
                self._nutrient_select()
            )

            if active_only:
                query += """
                    WHERE n.is_active = 1
                      AND a.is_active = 1
                """

            query += """
                ORDER BY n.display_order
            """

            cursor.execute(
                query
            )

            return cursor.fetchall()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_by_key(
        self,
        nutrient_key,
        *,
        active_only=True,
    ):
        nutrient_key = (
            self._normalize_key(
                nutrient_key,
                "nutrient_key",
            )
        )

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            query = (
                self._nutrient_select()
                + """
                    WHERE n.nutrient_key = %s
                """
            )

            if active_only:
                query += """
                    AND n.is_active = 1
                    AND a.is_active = 1
                """

            query += """
                LIMIT 1
            """

            cursor.execute(
                query,
                (
                    nutrient_key,
                ),
            )

            return cursor.fetchone()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_by_actuator_key(
        self,
        actuator_key,
        *,
        active_only=True,
    ):
        actuator_key = (
            self._normalize_key(
                actuator_key,
                "actuator_key",
            )
        )

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            query = (
                self._nutrient_select()
                + """
                    WHERE a.actuator_key = %s
                """
            )

            if active_only:
                query += """
                    AND n.is_active = 1
                    AND a.is_active = 1
                """

            query += """
                LIMIT 1
            """

            cursor.execute(
                query,
                (
                    actuator_key,
                ),
            )

            return cursor.fetchone()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_application_by_uuid(
        self,
        application_uuid,
    ):
        application_uuid = (
            self._normalize_uuid(
                application_uuid
            )
        )

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT
                    na.nutrient_application_id,
                    na.application_uuid,
                    na.nutrient_id,
                    n.nutrient_key,
                    n.name AS nutrient_name,

                    na.actuator_id,
                    a.actuator_key,
                    a.name AS actuator_name,

                    na.crop_cycle_id,
                    na.requested_by_user_id,
                    na.amount_ml,
                    na.applied_at,
                    na.recorded_at,
                    na.notes

                FROM nutrient_applications AS na

                INNER JOIN nutrients AS n
                    ON n.nutrient_id =
                       na.nutrient_id

                INNER JOIN actuators AS a
                    ON a.actuator_id =
                       na.actuator_id

                WHERE na.application_uuid = %s

                LIMIT 1
                """,
                (
                    application_uuid,
                ),
            )

            return cursor.fetchone()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def record_application(
        self,
        nutrient_key,
        amount_ml,
        *,
        applied_at=None,
        crop_cycle_id=None,
        requested_by_user_id=None,
        application_uuid=None,
        notes=None,
    ):
        """
        Persist one CONFIRMED nutrient application.

        Do not call this merely because a command was requested,
        queued or written to a serial channel.
        """
        nutrient_key = (
            self._normalize_key(
                nutrient_key,
                "nutrient_key",
            )
        )

        amount_ml = (
            self._normalize_amount_ml(
                amount_ml
            )
        )

        applied_at = (
            self._normalize_applied_at(
                applied_at
            )
        )

        crop_cycle_id = (
            self._normalize_optional_id(
                crop_cycle_id,
                "crop_cycle_id",
            )
        )

        requested_by_user_id = (
            self._normalize_optional_id(
                requested_by_user_id,
                "requested_by_user_id",
            )
        )

        application_uuid = (
            self._normalize_uuid(
                application_uuid
            )
        )

        notes = (
            self._normalize_notes(
                notes
            )
        )

        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()

            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT
                    n.nutrient_id,
                    n.nutrient_key,
                    n.dosing_actuator_id,

                    a.actuator_key,
                    a.actuator_type

                FROM nutrients AS n

                INNER JOIN actuators AS a
                    ON a.actuator_id =
                       n.dosing_actuator_id

                WHERE n.nutrient_key = %s
                  AND n.is_active = 1
                  AND a.is_active = 1

                LIMIT 1

                FOR UPDATE
                """,
                (
                    nutrient_key,
                ),
            )

            nutrient = cursor.fetchone()

            if nutrient is None:
                raise ValueError(
                    "El nutriente no existe "
                    "o está inactivo."
                )

            if (
                nutrient["actuator_type"]
                != "dosing_pump"
            ):
                raise RuntimeError(
                    "El nutriente no está "
                    "asociado a una bomba "
                    "dosificadora."
                )

            if crop_cycle_id is not None:
                cursor.execute(
                    """
                    SELECT crop_cycle_id
                    FROM crop_cycles
                    WHERE crop_cycle_id = %s
                    LIMIT 1
                    """,
                    (
                        crop_cycle_id,
                    ),
                )

                if cursor.fetchone() is None:
                    raise ValueError(
                        "crop_cycle_id "
                        "no existe."
                    )

            if (
                requested_by_user_id
                is not None
            ):
                cursor.execute(
                    """
                    SELECT id
                    FROM users
                    WHERE id = %s
                    LIMIT 1
                    """,
                    (
                        requested_by_user_id,
                    ),
                )

                if cursor.fetchone() is None:
                    raise ValueError(
                        "requested_by_user_id "
                        "no existe."
                    )

            cursor.execute(
                """
                INSERT INTO nutrient_applications
                (
                    application_uuid,
                    nutrient_id,
                    actuator_id,
                    crop_cycle_id,
                    requested_by_user_id,
                    amount_ml,
                    applied_at,
                    notes
                )
                VALUES
                (
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s
                )
                """,
                (
                    application_uuid,
                    nutrient[
                        "nutrient_id"
                    ],
                    nutrient[
                        "dosing_actuator_id"
                    ],
                    crop_cycle_id,
                    requested_by_user_id,
                    amount_ml,
                    applied_at,
                    notes,
                ),
            )

            application_id = (
                cursor.lastrowid
            )

            cursor.execute(
                """
                SELECT
                    na.nutrient_application_id,
                    na.application_uuid,
                    na.nutrient_id,
                    n.nutrient_key,
                    n.name AS nutrient_name,

                    na.actuator_id,
                    a.actuator_key,
                    a.name AS actuator_name,

                    na.crop_cycle_id,
                    na.requested_by_user_id,
                    na.amount_ml,
                    na.applied_at,
                    na.recorded_at,
                    na.notes

                FROM nutrient_applications AS na

                INNER JOIN nutrients AS n
                    ON n.nutrient_id =
                       na.nutrient_id

                INNER JOIN actuators AS a
                    ON a.actuator_id =
                       na.actuator_id

                WHERE na.nutrient_application_id = %s
                """,
                (
                    application_id,
                ),
            )

            application = (
                cursor.fetchone()
            )

            connection.commit()

            return application

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()
