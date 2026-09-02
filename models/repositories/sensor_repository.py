from models.db_connection import connect_v2_db


class SensorRepository:
    """
    Persistence boundary for logical HydroBox sensors and
    crop-specific acceptable ranges.

    sensors describes WHAT HydroBox measures.

    Physical information such as serial ports, GPIO, buses,
    addresses and protocols belongs to the Edge/Jetson layer
    and is deliberately excluded from this repository.
    """

    def _connect(self):
        connection = connect_v2_db()

        if connection is None:
            raise RuntimeError(
                "No fue posible conectar "
                "a HydroBox DB v2."
            )

        return connection

    def list_sensors(
        self,
        active_only=True,
    ):
        """
        Return the canonical logical sensor catalog.

        sensor_key is the stable application identity.
        sensor_id is only an internal database identifier.
        """
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            sql = """
                SELECT
                    sensor_id,
                    sensor_key,
                    name,
                    unit_symbol,
                    description,
                    display_order,
                    is_active,
                    created_at,
                    updated_at
                FROM sensors
            """

            params = ()

            if active_only:
                sql += """
                    WHERE is_active = 1
                """

            sql += """
                ORDER BY
                    display_order,
                    sensor_id
            """

            cursor.execute(
                sql,
                params,
            )

            return cursor.fetchall()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_sensor_by_key(
        self,
        sensor_key,
        active_only=False,
    ):
        """
        Return one sensor by its stable sensor_key.
        """
        sensor_key = str(
            sensor_key
        ).strip()

        if not sensor_key:
            raise ValueError(
                "sensor_key no puede estar vacío."
            )

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            sql = """
                SELECT
                    sensor_id,
                    sensor_key,
                    name,
                    unit_symbol,
                    description,
                    display_order,
                    is_active,
                    created_at,
                    updated_at
                FROM sensors
                WHERE sensor_key = %s
            """

            params = [sensor_key]

            if active_only:
                sql += """
                    AND is_active = 1
                """

            sql += """
                LIMIT 1
            """

            cursor.execute(
                sql,
                tuple(params),
            )

            return cursor.fetchone()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_crop_ranges(
        self,
        crop_id,
        active_only=True,
    ):
        """
        Return the logical sensor catalog together with the
        configured range for one crop.

        A missing crop_sensor_ranges row is represented by
        min_value/max_value = None.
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

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            sql = """
                SELECT
                    s.sensor_id,
                    s.sensor_key,
                    s.name,
                    s.unit_symbol,
                    s.description,
                    s.display_order,
                    s.is_active,
                    csr.min_value,
                    csr.max_value
                FROM sensors AS s
                LEFT JOIN crop_sensor_ranges AS csr
                    ON csr.sensor_id = s.sensor_id
                    AND csr.crop_id = %s
            """

            if active_only:
                sql += """
                    WHERE s.is_active = 1
                """

            sql += """
                ORDER BY
                    s.display_order,
                    s.sensor_id
            """

            cursor.execute(
                sql,
                (crop_id,),
            )

            return cursor.fetchall()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()
