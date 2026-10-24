from datetime import datetime, timezone
from uuid import UUID, uuid4

from models.repositories.base import RepositoryBase


class ActuatorRepository(RepositoryBase):
    """
    Persistence boundary for HydroBox actuators.

    Logical identity:
        actuators

    Current operational state:
        actuator_states

    Durable command history:
        actuator_commands

    Important:
    Desktop code may update desired_state when requesting an
    action, but reported_state must only be updated after a real
    Edge/hardware acknowledgement.
    """

    VALID_COMMAND_STATUSES = {
        "pending",
        "sent",
        "acknowledged",
        "failed",
        "expired",
    }

    VALID_AVAILABILITY = {
        "unknown",
        "online",
        "offline",
    }

    @staticmethod
    def _utc_now_naive():
        return (
            datetime.now(timezone.utc)
            .replace(tzinfo=None)
        )

    @classmethod
    def _normalize_evidence_at(
        cls,
        value,
    ):
        if value is None:
            return cls._utc_now_naive()

        if not isinstance(value, datetime):
            raise ValueError(
                "evidence_at debe ser datetime o None."
            )

        if value.tzinfo is not None:
            return (
                value.astimezone(timezone.utc)
                .replace(tzinfo=None)
            )

        return value

    @staticmethod
    def _normalize_optional_command_uuid(value):
        if value is None:
            return None

        try:
            normalized = str(UUID(str(value)))
        except (ValueError, TypeError, AttributeError) as error:
            raise ValueError(
                "command_uuid no es un UUID válido."
            ) from error

        if normalized != str(value):
            raise ValueError(
                "command_uuid debe usar su forma canónica."
            )

        return normalized

    @staticmethod
    def _normalize_actuator_id(
        actuator_id,
    ):
        try:
            actuator_id = int(
                actuator_id
            )

        except (
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                "actuator_id debe ser "
                "un entero válido."
            ) from error

        if actuator_id <= 0:
            raise ValueError(
                "actuator_id debe ser "
                "mayor que cero."
            )

        return actuator_id

    @staticmethod
    def _normalize_actuator_key(
        actuator_key,
    ):
        actuator_key = str(
            actuator_key or ""
        ).strip()

        if not actuator_key:
            raise ValueError(
                "actuator_key es obligatorio."
            )

        return actuator_key

    @staticmethod
    def _normalize_state(
        state,
    ):
        if isinstance(
            state,
            bool,
        ):
            return int(state)

        try:
            state = int(state)

        except (
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                "El estado del actuador "
                "debe ser 0 o 1."
            ) from error

        if state not in (
            0,
            1,
        ):
            raise ValueError(
                "El estado del actuador "
                "debe ser 0 o 1."
            )

        return state

    @staticmethod
    def _normalize_duration_ms(
        duration_ms,
    ):
        try:
            duration_ms = int(
                duration_ms
            )

        except (
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                "duration_ms debe ser "
                "un entero válido."
            ) from error

        if duration_ms <= 0:
            raise ValueError(
                "duration_ms debe ser "
                "mayor que cero."
            )

        return duration_ms

    @staticmethod
    def _normalize_user_id(
        user_id,
    ):
        if user_id is None:
            return None

        try:
            user_id = int(user_id)

        except (
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                "requested_by_user_id "
                "debe ser un entero válido."
            ) from error

        if user_id <= 0:
            raise ValueError(
                "requested_by_user_id "
                "debe ser mayor que cero."
            )

        return user_id

    def _resolve_actuator(
        self,
        cursor,
        actuator_key,
        *,
        active_only=True,
        for_update=False,
    ):
        actuator_key = (
            self._normalize_actuator_key(
                actuator_key
            )
        )

        sql = """
            SELECT
                a.actuator_id,
                a.actuator_key,
                a.name,
                a.actuator_type,
                a.safe_state,
                a.display_order,
                a.is_active,

                s.desired_state,
                s.reported_state,
                s.availability_key,
                s.desired_changed_at,
                s.reported_at,
                s.last_seen_at

            FROM actuators AS a

            INNER JOIN actuator_states AS s
                ON s.actuator_id =
                   a.actuator_id

            WHERE a.actuator_key = %s
        """

        params = [
            actuator_key,
        ]

        if active_only:
            sql += """
                AND a.is_active = 1
            """

        if for_update:
            sql += """
                FOR UPDATE
            """

        cursor.execute(
            sql,
            tuple(params),
        )

        row = cursor.fetchone()

        if row is None:
            raise ValueError(
                "Actuador inexistente "
                f"o inactivo: {actuator_key}"
            )

        return row

    def _validate_user_exists(
        self,
        cursor,
        user_id,
    ):
        user_id = (
            self._normalize_user_id(
                user_id
            )
        )

        if user_id is None:
            return None

        cursor.execute(
            """
            SELECT id
            FROM users
            WHERE id = %s
            LIMIT 1
            """,
            (user_id,),
        )

        if cursor.fetchone() is None:
            raise ValueError(
                "El usuario solicitante "
                "no existe."
            )

        return user_id

    def list_actuators(
        self,
        active_only=True,
    ):
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            sql = """
                SELECT
                    a.actuator_id,
                    a.actuator_key,
                    a.name,
                    a.actuator_type,
                    a.safe_state,
                    a.display_order,
                    a.is_active,

                    s.desired_state,
                    s.reported_state,
                    s.availability_key,
                    s.desired_changed_at,
                    s.reported_at,
                    s.last_seen_at,
                    s.updated_at AS state_updated_at

                FROM actuators AS a

                INNER JOIN actuator_states AS s
                    ON s.actuator_id =
                       a.actuator_id
            """

            if active_only:
                sql += """
                    WHERE a.is_active = 1
                """

            sql += """
                ORDER BY
                    a.display_order,
                    a.actuator_id
            """

            cursor.execute(
                sql
            )

            return cursor.fetchall()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_by_key(
        self,
        actuator_key,
        *,
        active_only=True,
    ):
        actuator_key = (
            self._normalize_actuator_key(
                actuator_key
            )
        )

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            try:
                return self._resolve_actuator(
                    cursor,
                    actuator_key,
                    active_only=active_only,
                )

            except ValueError:
                return None

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def get_by_id(
        self,
        actuator_id,
        *,
        active_only=True,
    ):
        actuator_id = (
            self._normalize_actuator_id(
                actuator_id
            )
        )

        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(
                dictionary=True
            )

            sql = """
                SELECT
                    a.actuator_id,
                    a.actuator_key,
                    a.name,
                    a.actuator_type,
                    a.safe_state,
                    a.display_order,
                    a.is_active,

                    s.desired_state,
                    s.reported_state,
                    s.availability_key,
                    s.desired_changed_at,
                    s.reported_at,
                    s.last_seen_at

                FROM actuators AS a

                INNER JOIN actuator_states AS s
                    ON s.actuator_id =
                       a.actuator_id

                WHERE a.actuator_id = %s
            """

            params = [
                actuator_id,
            ]

            if active_only:
                sql += """
                    AND a.is_active = 1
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

    def get_command_by_uuid(
        self,
        command_uuid,
    ):
        command_uuid = str(
            command_uuid or ""
        ).strip()

        if not command_uuid:
            raise ValueError(
                "command_uuid es obligatorio."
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
                    ac.actuator_command_id,
                    ac.command_uuid,

                    ac.actuator_id,
                    a.actuator_key,
                    a.name AS actuator_name,

                    ac.requested_by_user_id,

                    ac.command_key,
                    ac.target_state,
                    ac.duration_ms,

                    ac.status_key,

                    ac.requested_at,
                    ac.sent_at,
                    ac.acknowledged_at,
                    ac.failed_at,
                    ac.expires_at,

                    ac.error_message

                FROM actuator_commands AS ac

                INNER JOIN actuators AS a
                    ON a.actuator_id =
                       ac.actuator_id

                WHERE ac.command_uuid = %s
                LIMIT 1
                """,
                (command_uuid,),
            )

            return cursor.fetchone()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def list_latest_commands_by_actuator(self):
        """Return at most one most-recent durable command per actuator key."""
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT
                    ac.actuator_command_id,
                    ac.command_uuid,
                    a.actuator_key,
                    ac.command_key,
                    ac.target_state,
                    ac.duration_ms,
                    ac.status_key,
                    ac.requested_at,
                    ac.sent_at,
                    ac.acknowledged_at,
                    ac.failed_at,
                    ac.expires_at,
                    ac.error_message
                FROM actuator_commands AS ac
                INNER JOIN actuators AS a
                    ON a.actuator_id = ac.actuator_id
                LEFT JOIN actuator_commands AS newer
                    ON newer.actuator_id = ac.actuator_id
                   AND (
                        newer.requested_at > ac.requested_at
                        OR (
                            newer.requested_at = ac.requested_at
                            AND newer.actuator_command_id > ac.actuator_command_id
                        )
                   )
                WHERE newer.actuator_command_id IS NULL
                ORDER BY a.display_order, a.actuator_id
                """
            )
            return {
                row["actuator_key"]: row
                for row in cursor.fetchall()
            }
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def list_pending_commands(
        self,
        limit=100,
    ):
        try:
            limit = int(limit)

        except (
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                "limit debe ser "
                "un entero válido."
            ) from error

        if not 1 <= limit <= 1000:
            raise ValueError(
                "limit debe estar "
                "entre 1 y 1000."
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
                    ac.actuator_command_id,
                    ac.command_uuid,
                    ac.actuator_id,

                    a.actuator_key,
                    a.name AS actuator_name,

                    ac.requested_by_user_id,
                    ac.command_key,
                    ac.target_state,
                    ac.duration_ms,
                    ac.status_key,

                    ac.requested_at,
                    ac.expires_at

                FROM actuator_commands AS ac

                INNER JOIN actuators AS a
                    ON a.actuator_id =
                       ac.actuator_id

                WHERE ac.status_key = 'pending'
                  AND ac.origin_key = 'central'

                ORDER BY
                    ac.requested_at,
                    ac.actuator_command_id

                LIMIT %s
                """,
                (limit,),
            )

            return cursor.fetchall()

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

    def create_set_state_command(
        self,
        actuator_key,
        target_state,
        *,
        requested_by_user_id=None,
        expires_at=None,
    ):
        """
        Register a permanent logical state request.

        Creating the command immediately updates desired_state.

        This DOES NOT update reported_state.
        """
        actuator_key = (
            self._normalize_actuator_key(
                actuator_key
            )
        )

        target_state = (
            self._normalize_state(
                target_state
            )
        )

        requested_by_user_id = (
            self._normalize_user_id(
                requested_by_user_id
            )
        )

        now = self._utc_now_naive()
        command_uuid = str(uuid4())

        if (
            expires_at is not None
            and expires_at < now
        ):
            raise ValueError(
                "expires_at no puede ser "
                "anterior a requested_at."
            )

        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()

            cursor = connection.cursor(
                dictionary=True
            )

            actuator = self._resolve_actuator(
                cursor,
                actuator_key,
                active_only=True,
                for_update=True,
            )

            requested_by_user_id = (
                self._validate_user_exists(
                    cursor,
                    requested_by_user_id,
                )
            )

            cursor.execute(
                """
                INSERT INTO actuator_commands
                (
                    command_uuid,
                    actuator_id,
                    requested_by_user_id,
                    command_key,
                    target_state,
                    duration_ms,
                    status_key,
                    requested_at,
                    expires_at
                )
                VALUES
                (
                    %s,
                    %s,
                    %s,
                    'set_state',
                    %s,
                    NULL,
                    'pending',
                    %s,
                    %s
                )
                """,
                (
                    command_uuid,
                    actuator[
                        "actuator_id"
                    ],
                    requested_by_user_id,
                    target_state,
                    now,
                    expires_at,
                ),
            )

            cursor.execute(
                """
                UPDATE actuator_states
                SET
                    desired_state = %s,
                    desired_changed_at = %s
                WHERE actuator_id = %s
                """,
                (
                    target_state,
                    now,
                    actuator[
                        "actuator_id"
                    ],
                ),
            )

            if cursor.rowcount != 1:
                raise RuntimeError(
                    "No fue posible actualizar "
                    "actuator_states."
                )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

        return self.get_command_by_uuid(
            command_uuid
        )

    def create_run_for_command(
        self,
        actuator_key,
        duration_ms,
        *,
        requested_by_user_id=None,
        expires_at=None,
    ):
        """
        Register a temporary actuator execution request.

        run_for intentionally DOES NOT modify actuator_states.
        """
        actuator_key = (
            self._normalize_actuator_key(
                actuator_key
            )
        )

        duration_ms = (
            self._normalize_duration_ms(
                duration_ms
            )
        )

        requested_by_user_id = (
            self._normalize_user_id(
                requested_by_user_id
            )
        )

        now = self._utc_now_naive()
        command_uuid = str(uuid4())

        if (
            expires_at is not None
            and expires_at < now
        ):
            raise ValueError(
                "expires_at no puede ser "
                "anterior a requested_at."
            )

        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()

            cursor = connection.cursor(
                dictionary=True
            )

            actuator = self._resolve_actuator(
                cursor,
                actuator_key,
                active_only=True,
            )

            requested_by_user_id = (
                self._validate_user_exists(
                    cursor,
                    requested_by_user_id,
                )
            )

            cursor.execute(
                """
                INSERT INTO actuator_commands
                (
                    command_uuid,
                    actuator_id,
                    requested_by_user_id,
                    command_key,
                    target_state,
                    duration_ms,
                    status_key,
                    requested_at,
                    expires_at
                )
                VALUES
                (
                    %s,
                    %s,
                    %s,
                    'run_for',
                    NULL,
                    %s,
                    'pending',
                    %s,
                    %s
                )
                """,
                (
                    command_uuid,
                    actuator[
                        "actuator_id"
                    ],
                    requested_by_user_id,
                    duration_ms,
                    now,
                    expires_at,
                ),
            )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

        return self.get_command_by_uuid(
            command_uuid
        )

    def mark_sent(
        self,
        command_uuid,
    ):
        """
        Mark a queued command as transmitted.

        sent means transmission was accepted by the output
        channel. It is NOT a physical acknowledgement.
        """
        command_uuid = str(
            command_uuid or ""
        ).strip()

        if not command_uuid:
            raise ValueError(
                "command_uuid es obligatorio."
            )

        now = self._utc_now_naive()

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
                    actuator_command_id,
                    status_key
                FROM actuator_commands
                WHERE command_uuid = %s
                FOR UPDATE
                """,
                (command_uuid,),
            )

            command = cursor.fetchone()

            if command is None:
                raise ValueError(
                    "El comando no existe."
                )

            status = command[
                "status_key"
            ]

            if status == "pending":
                cursor.execute(
                    """
                    UPDATE actuator_commands
                    SET
                        status_key = 'sent',
                        sent_at = %s
                    WHERE actuator_command_id = %s
                    """,
                    (
                        now,
                        command[
                            "actuator_command_id"
                        ],
                    ),
                )

            elif status in {
                "sent",
                "acknowledged",
            }:
                pass

            else:
                raise ValueError(
                    "No se puede marcar como sent "
                    f"un comando en estado {status}."
                )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

        return self.get_command_by_uuid(
            command_uuid
        )

    def mark_failed(
        self,
        command_uuid,
        error_message=None,
        *,
        restore_desired_state_to=None,
    ):
        """
        Mark a pending/sent command as failed.

        For a set_state request whose transport failed before
        acceptance, restore_desired_state_to can return the
        operational desired state to its previous value.

        The restore is conditional: it is only applied when the
        current desired_state still equals this failed command's
        target_state. Therefore a newer request is not overwritten.
        """
        command_uuid = str(
            command_uuid or ""
        ).strip()

        if not command_uuid:
            raise ValueError(
                "command_uuid es obligatorio."
            )

        error_message = (
            str(error_message).strip()
            if error_message is not None
            else None
        )

        if (
            error_message
            and len(error_message) > 500
        ):
            error_message = (
                error_message[:500]
            )

        if (
            restore_desired_state_to
            is not None
        ):
            restore_desired_state_to = (
                self._normalize_state(
                    restore_desired_state_to
                )
            )

        now = self._utc_now_naive()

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
                    actuator_command_id,
                    actuator_id,
                    command_key,
                    target_state,
                    requested_at,
                    status_key

                FROM actuator_commands

                WHERE command_uuid = %s
                FOR UPDATE
                """,
                (command_uuid,),
            )

            command = cursor.fetchone()

            if command is None:
                raise ValueError(
                    "El comando no existe."
                )

            status = command[
                "status_key"
            ]

            if status in {
                "pending",
                "sent",
            }:
                cursor.execute(
                    """
                    UPDATE actuator_commands
                    SET
                        status_key = 'failed',
                        failed_at = %s,
                        error_message = %s
                    WHERE actuator_command_id = %s
                    """,
                    (
                        now,
                        error_message,
                        command[
                            "actuator_command_id"
                        ],
                    ),
                )

                if (
                    restore_desired_state_to
                    is not None
                    and command["command_key"]
                    == "set_state"
                ):
                    cursor.execute(
                        """
                        UPDATE actuator_states
                        SET
                            desired_state = %s,
                            desired_changed_at = %s
                        WHERE actuator_id = %s
                          AND desired_state = %s
                          AND desired_changed_at = %s
                        """,
                        (
                            restore_desired_state_to,
                            now,
                            command[
                                "actuator_id"
                            ],
                            command[
                                "target_state"
                            ],
                            command[
                                "requested_at"
                            ],
                        ),
                    )

            elif status == "failed":
                pass

            else:
                raise ValueError(
                    "No se puede marcar como failed "
                    f"un comando en estado {status}."
                )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

        return self.get_command_by_uuid(
            command_uuid
        )

    def mark_acknowledged(
        self,
        command_uuid,
        *,
        acknowledged_at=None,
    ):
        """
        Mark a genuinely confirmed hardware command.

        IMPORTANT:
        Current Desktop UI must NOT call this method merely
        because tx_command.emit() succeeded.

        This transition never infers reported_state. Physical STATE
        evidence must be projected independently with
        record_reported_state().
        """
        command_uuid = str(
            command_uuid or ""
        ).strip()

        if not command_uuid:
            raise ValueError(
                "command_uuid es obligatorio."
            )

        now = self._normalize_evidence_at(
            acknowledged_at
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
                    actuator_command_id,
                    actuator_id,
                    command_key,
                    target_state,
                    status_key

                FROM actuator_commands

                WHERE command_uuid = %s
                FOR UPDATE
                """,
                (command_uuid,),
            )

            command = cursor.fetchone()

            if command is None:
                raise ValueError(
                    "El comando no existe."
                )

            status = command[
                "status_key"
            ]

            if status == "acknowledged":
                connection.commit()

                return self.get_command_by_uuid(
                    command_uuid
                )

            if status not in {
                "pending",
                "sent",
            }:
                raise ValueError(
                    "Solo un comando pending/sent "
                    "puede reconocerse."
                )

            cursor.execute(
                """
                UPDATE actuator_commands
                SET
                    status_key = 'acknowledged',
                    sent_at = COALESCE(sent_at, %s),
                    acknowledged_at = %s
                WHERE actuator_command_id = %s
                """,
                (
                    now,
                    now,
                    command[
                        "actuator_command_id"
                    ],
                ),
            )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

        return self.get_command_by_uuid(
            command_uuid
        )

    def mark_expired(
        self,
        command_uuid,
        error_message=None,
    ):
        """Apply durable Edge evidence that a command expired unexecuted."""
        command_uuid = str(command_uuid or "").strip()
        if not command_uuid:
            raise ValueError("command_uuid es obligatorio.")

        error_message = (
            str(error_message).strip()
            if error_message is not None
            else None
        )
        if error_message and len(error_message) > 500:
            error_message = error_message[:500]
        connection = self._connect()
        cursor = None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT actuator_command_id, status_key
                FROM actuator_commands
                WHERE command_uuid = %s
                FOR UPDATE
                """,
                (command_uuid,),
            )
            command = cursor.fetchone()
            if command is None:
                raise ValueError("El comando no existe.")
            status = command["status_key"]
            if status in {"pending", "sent"}:
                cursor.execute(
                    """
                    UPDATE actuator_commands
                    SET status_key = 'expired',
                        error_message = %s
                    WHERE actuator_command_id = %s
                    """,
                    (error_message, command["actuator_command_id"]),
                )
            elif status != "expired":
                raise ValueError(
                    f"No se puede marcar como expired un comando en estado {status}."
                )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

        return self.get_command_by_uuid(command_uuid)

    def record_reported_state(
        self,
        actuator_key,
        reported_state,
        *,
        evidence_at=None,
        command_uuid=None,
    ):
        """Project validated physical STATE evidence without changing command status."""
        reported_state = self._normalize_state(reported_state)
        evidence_at = self._normalize_evidence_at(evidence_at)
        command_uuid = self._normalize_optional_command_uuid(command_uuid)

        connection = self._connect()
        cursor = None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            actuator = self._resolve_actuator(
                cursor, actuator_key, active_only=False, for_update=True
            )

            if command_uuid is not None:
                cursor.execute(
                    """
                    SELECT actuator_id
                    FROM actuator_commands
                    WHERE command_uuid = %s
                    FOR UPDATE
                    """,
                    (command_uuid,),
                )
                command = cursor.fetchone()
                if command is None:
                    raise ValueError("El comando correlacionado no existe.")
                if command["actuator_id"] != actuator["actuator_id"]:
                    raise ValueError(
                        "El STATE físico no corresponde al actuador del comando."
                    )

            previous_at = actuator["reported_at"]
            if previous_at is not None and evidence_at < previous_at:
                connection.commit()
                return self.get_by_key(actuator["actuator_key"], active_only=False)
            if (
                previous_at is not None
                and evidence_at == previous_at
                and actuator["reported_state"] != reported_state
            ):
                raise ValueError(
                    "Existe evidencia física conflictiva para el mismo instante."
                )

            cursor.execute(
                """
                UPDATE actuator_states
                SET reported_state = %s,
                    availability_key = 'online',
                    reported_at = %s,
                    last_seen_at = CASE
                        WHEN last_seen_at IS NULL OR last_seen_at < %s
                        THEN %s
                        ELSE last_seen_at
                    END
                WHERE actuator_id = %s
                """,
                (
                    reported_state,
                    evidence_at,
                    evidence_at,
                    evidence_at,
                    actuator["actuator_id"],
                ),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

        return self.get_by_key(actuator_key, active_only=False)
