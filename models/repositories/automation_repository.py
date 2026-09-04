from datetime import datetime, timezone
from uuid import uuid4

from models.db_connection import connect_v2_db


class AutomationRepository:
    """Persistence boundary for Automation & Scheduling."""

    def __init__(self, connection_factory=None):
        self._connection_factory = (
            connection_factory or connect_v2_db
        )

    def _connect(self):
        connection = self._connection_factory()

        if connection is None:
            raise RuntimeError(
                "No fue posible conectar a HydroBox DB v2."
            )

        return connection

    @staticmethod
    def _utc_now_naive():
        return datetime.now(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _normalize_uuid(value, field_name):
        value = str(value or "").strip()

        if not value:
            raise ValueError(f"{field_name} es obligatorio.")

        return value

    @staticmethod
    def _normalize_limit(limit):
        try:
            limit = int(limit)
        except (TypeError, ValueError) as error:
            raise ValueError("limit debe ser un entero válido.") from error

        if not 1 <= limit <= 1000:
            raise ValueError("limit debe estar entre 1 y 1000.")

        return limit

    @staticmethod
    def _normalize_weekdays(weekdays):
        try:
            result = sorted({int(day) for day in (weekdays or [])})
        except (TypeError, ValueError) as error:
            raise ValueError("Los días deben ser enteros ISO 1..7.") from error

        if any(day < 1 or day > 7 for day in result):
            raise ValueError("Los días deben estar entre 1 y 7.")

        return result

    @staticmethod
    def _rule_select():
        return """
            SELECT
                r.automation_rule_id,
                r.rule_uuid,
                r.name,
                r.actuator_id,
                a.actuator_key,
                a.name AS actuator_name,
                a.actuator_type,
                r.nutrient_id,
                n.nutrient_key,
                n.name AS nutrient_name,
                r.action_key,
                r.target_state,
                r.duration_seconds,
                r.amount_ml,
                r.created_by_user_id,
                r.is_enabled,
                r.deleted_at,
                r.created_at,
                r.updated_at,
                s.automation_schedule_id,
                s.schedule_type,
                s.once_at_utc,
                s.time_of_day,
                s.timezone_name,
                s.next_run_at,
                s.misfire_grace_seconds,
                s.created_at AS schedule_created_at,
                s.updated_at AS schedule_updated_at
            FROM automation_rules AS r
            INNER JOIN actuators AS a
                ON a.actuator_id = r.actuator_id
            LEFT JOIN nutrients AS n
                ON n.nutrient_id = r.nutrient_id
            INNER JOIN automation_schedules AS s
                ON s.automation_rule_id = r.automation_rule_id
        """

    @staticmethod
    def _execution_select():
        return """
            SELECT
                e.automation_execution_id,
                e.execution_uuid,
                e.automation_rule_id,
                r.rule_uuid,
                r.name AS rule_name,
                e.scheduled_for,
                e.actuator_id,
                a.actuator_key,
                a.name AS actuator_name,
                e.nutrient_id,
                n.nutrient_key,
                n.name AS nutrient_name,
                e.action_key,
                e.target_state,
                e.duration_seconds,
                e.amount_ml,
                e.status_key,
                e.actuator_command_id,
                ac.command_uuid,
                ac.status_key AS command_status_key,
                e.error_message,
                e.started_at,
                e.finished_at,
                e.created_at
            FROM automation_executions AS e
            INNER JOIN automation_rules AS r
                ON r.automation_rule_id = e.automation_rule_id
            INNER JOIN actuators AS a
                ON a.actuator_id = e.actuator_id
            LEFT JOIN nutrients AS n
                ON n.nutrient_id = e.nutrient_id
            LEFT JOIN actuator_commands AS ac
                ON ac.actuator_command_id = e.actuator_command_id
        """

    @staticmethod
    def _attach_weekdays(cursor, rules):
        if not rules:
            return rules

        schedule_ids = [
            rule["automation_schedule_id"]
            for rule in rules
        ]
        placeholders = ", ".join(["%s"] * len(schedule_ids))

        cursor.execute(
            f"""
            SELECT automation_schedule_id, iso_weekday
            FROM automation_schedule_weekdays
            WHERE automation_schedule_id IN ({placeholders})
            ORDER BY automation_schedule_id, iso_weekday
            """,
            tuple(schedule_ids),
        )

        weekdays_by_schedule = {
            schedule_id: [] for schedule_id in schedule_ids
        }

        for row in cursor.fetchall():
            weekdays_by_schedule[
                row["automation_schedule_id"]
            ].append(row["iso_weekday"])

        for rule in rules:
            rule["weekdays"] = weekdays_by_schedule[
                rule["automation_schedule_id"]
            ]

        return rules

    def _fetch_rule_by_uuid(
        self,
        cursor,
        rule_uuid,
        *,
        include_deleted=False,
        for_update=False,
    ):
        sql = self._rule_select() + " WHERE r.rule_uuid = %s"

        if not include_deleted:
            sql += " AND r.deleted_at IS NULL"

        if for_update:
            sql += " FOR UPDATE"

        cursor.execute(sql, (rule_uuid,))
        row = cursor.fetchone()

        if row is not None:
            self._attach_weekdays(cursor, [row])

        return row

    def get_rule(self, rule_uuid, *, include_deleted=False):
        rule_uuid = self._normalize_uuid(rule_uuid, "rule_uuid")
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(dictionary=True)
            return self._fetch_rule_by_uuid(
                cursor,
                rule_uuid,
                include_deleted=include_deleted,
            )
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def list_rules(self, *, include_deleted=False):
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(dictionary=True)
            sql = self._rule_select()

            if not include_deleted:
                sql += " WHERE r.deleted_at IS NULL"

            sql += " ORDER BY r.name, r.automation_rule_id"
            cursor.execute(sql)
            return self._attach_weekdays(cursor, cursor.fetchall())
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    @staticmethod
    def _insert_rule(cursor, rule, rule_uuid):
        cursor.execute(
            """
            INSERT INTO automation_rules
            (
                rule_uuid, name, actuator_id, nutrient_id,
                action_key, target_state, duration_seconds, amount_ml,
                created_by_user_id, is_enabled
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                rule_uuid,
                rule["name"],
                rule["actuator_id"],
                rule.get("nutrient_id"),
                rule["action_key"],
                rule.get("target_state"),
                rule.get("duration_seconds"),
                rule.get("amount_ml"),
                rule.get("created_by_user_id"),
                int(bool(rule.get("is_enabled", False))),
            ),
        )
        return cursor.lastrowid

    @staticmethod
    def _insert_schedule(cursor, automation_rule_id, schedule):
        cursor.execute(
            """
            INSERT INTO automation_schedules
            (
                automation_rule_id, schedule_type, once_at_utc,
                time_of_day, timezone_name, next_run_at,
                misfire_grace_seconds
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                automation_rule_id,
                schedule["schedule_type"],
                schedule.get("once_at_utc"),
                schedule.get("time_of_day"),
                schedule.get("timezone_name"),
                schedule.get("next_run_at"),
                schedule["misfire_grace_seconds"],
            ),
        )
        return cursor.lastrowid

    @staticmethod
    def _insert_weekdays(cursor, schedule_id, weekdays):
        if not weekdays:
            return

        cursor.executemany(
            """
            INSERT INTO automation_schedule_weekdays
                (automation_schedule_id, iso_weekday)
            VALUES (%s, %s)
            """,
            [(schedule_id, day) for day in weekdays],
        )

    def create_rule(self, rule, schedule, weekdays=None):
        rule_uuid = str(rule.get("rule_uuid") or uuid4())
        weekdays = self._normalize_weekdays(weekdays)
        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            rule_id = self._insert_rule(cursor, rule, rule_uuid)
            schedule_id = self._insert_schedule(cursor, rule_id, schedule)
            self._insert_weekdays(cursor, schedule_id, weekdays)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

        return self.get_rule(rule_uuid)

    def update_rule(self, rule_uuid, rule, schedule, weekdays=None):
        rule_uuid = self._normalize_uuid(rule_uuid, "rule_uuid")
        weekdays = self._normalize_weekdays(weekdays)
        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            current = self._fetch_rule_by_uuid(
                cursor,
                rule_uuid,
                include_deleted=False,
                for_update=True,
            )

            if current is None:
                raise ValueError("La automatización no existe.")

            cursor.execute(
                """
                UPDATE automation_rules
                SET
                    name = %s,
                    actuator_id = %s,
                    nutrient_id = %s,
                    action_key = %s,
                    target_state = %s,
                    duration_seconds = %s,
                    amount_ml = %s,
                    is_enabled = %s
                WHERE automation_rule_id = %s
                """,
                (
                    rule["name"],
                    rule["actuator_id"],
                    rule.get("nutrient_id"),
                    rule["action_key"],
                    rule.get("target_state"),
                    rule.get("duration_seconds"),
                    rule.get("amount_ml"),
                    int(bool(rule.get("is_enabled", False))),
                    current["automation_rule_id"],
                ),
            )
            cursor.execute(
                """
                UPDATE automation_schedules
                SET
                    schedule_type = %s,
                    once_at_utc = %s,
                    time_of_day = %s,
                    timezone_name = %s,
                    next_run_at = %s,
                    misfire_grace_seconds = %s
                WHERE automation_schedule_id = %s
                """,
                (
                    schedule["schedule_type"],
                    schedule.get("once_at_utc"),
                    schedule.get("time_of_day"),
                    schedule.get("timezone_name"),
                    schedule.get("next_run_at"),
                    schedule["misfire_grace_seconds"],
                    current["automation_schedule_id"],
                ),
            )
            cursor.execute(
                """
                DELETE FROM automation_schedule_weekdays
                WHERE automation_schedule_id = %s
                """,
                (current["automation_schedule_id"],),
            )
            self._insert_weekdays(
                cursor,
                current["automation_schedule_id"],
                weekdays,
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

        return self.get_rule(rule_uuid)

    def set_enabled(self, rule_uuid, enabled, *, next_run_at=None):
        rule_uuid = self._normalize_uuid(rule_uuid, "rule_uuid")
        enabled = bool(enabled)

        if enabled and next_run_at is None:
            raise ValueError("next_run_at es obligatorio al habilitar.")

        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            current = self._fetch_rule_by_uuid(
                cursor,
                rule_uuid,
                for_update=True,
            )

            if current is None:
                raise ValueError("La automatización no existe.")

            cursor.execute(
                """
                UPDATE automation_rules
                SET is_enabled = %s
                WHERE automation_rule_id = %s
                """,
                (int(enabled), current["automation_rule_id"]),
            )
            cursor.execute(
                """
                UPDATE automation_schedules
                SET next_run_at = %s
                WHERE automation_schedule_id = %s
                """,
                (
                    next_run_at if enabled else None,
                    current["automation_schedule_id"],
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

        return self.get_rule(rule_uuid)

    def soft_delete(self, rule_uuid, *, deleted_at=None):
        rule_uuid = self._normalize_uuid(rule_uuid, "rule_uuid")
        deleted_at = deleted_at or self._utc_now_naive()
        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            current = self._fetch_rule_by_uuid(
                cursor,
                rule_uuid,
                for_update=True,
            )

            if current is None:
                raise ValueError("La automatización no existe.")

            cursor.execute(
                """
                UPDATE automation_schedules
                SET next_run_at = NULL
                WHERE automation_schedule_id = %s
                """,
                (current["automation_schedule_id"],),
            )
            cursor.execute(
                """
                UPDATE automation_rules
                SET is_enabled = 0, deleted_at = %s
                WHERE automation_rule_id = %s
                """,
                (deleted_at, current["automation_rule_id"]),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

        return self.get_rule(rule_uuid, include_deleted=True)

    def duplicate_rule(self, rule_uuid, new_name, *, new_rule_uuid=None):
        rule_uuid = self._normalize_uuid(rule_uuid, "rule_uuid")
        new_rule_uuid = str(new_rule_uuid or uuid4())
        new_name = str(new_name or "").strip()

        if not new_name:
            raise ValueError("El nombre de la copia es obligatorio.")

        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            source = self._fetch_rule_by_uuid(
                cursor,
                rule_uuid,
                for_update=True,
            )

            if source is None:
                raise ValueError("La automatización no existe.")

            rule = {
                "name": new_name,
                "actuator_id": source["actuator_id"],
                "nutrient_id": source["nutrient_id"],
                "action_key": source["action_key"],
                "target_state": source["target_state"],
                "duration_seconds": source["duration_seconds"],
                "amount_ml": source["amount_ml"],
                "created_by_user_id": source["created_by_user_id"],
                "is_enabled": False,
            }
            schedule = {
                "schedule_type": source["schedule_type"],
                "once_at_utc": source["once_at_utc"],
                "time_of_day": source["time_of_day"],
                "timezone_name": source["timezone_name"],
                "next_run_at": None,
                "misfire_grace_seconds": source[
                    "misfire_grace_seconds"
                ],
            }
            new_rule_id = self._insert_rule(cursor, rule, new_rule_uuid)
            new_schedule_id = self._insert_schedule(
                cursor,
                new_rule_id,
                schedule,
            )
            self._insert_weekdays(
                cursor,
                new_schedule_id,
                source["weekdays"],
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

        return self.get_rule(new_rule_uuid)

    def list_due(self, due_at, *, limit=100):
        limit = self._normalize_limit(limit)
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                self._rule_select()
                + """
                WHERE r.is_enabled = 1
                  AND r.deleted_at IS NULL
                  AND s.next_run_at IS NOT NULL
                  AND s.next_run_at <= %s
                ORDER BY s.next_run_at, r.automation_rule_id
                LIMIT %s
                """,
                (due_at, limit),
            )
            return self._attach_weekdays(cursor, cursor.fetchall())
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def claim_occurrence(
        self,
        automation_rule_id,
        scheduled_for,
        *,
        next_run_at,
        now=None,
        skipped_reason=None,
    ):
        now = now or self._utc_now_naive()
        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT
                    r.automation_rule_id,
                    r.actuator_id,
                    r.nutrient_id,
                    r.action_key,
                    r.target_state,
                    r.duration_seconds,
                    r.amount_ml,
                    s.automation_schedule_id,
                    s.schedule_type,
                    s.next_run_at
                FROM automation_rules AS r
                INNER JOIN automation_schedules AS s
                    ON s.automation_rule_id = r.automation_rule_id
                WHERE r.automation_rule_id = %s
                  AND r.is_enabled = 1
                  AND r.deleted_at IS NULL
                FOR UPDATE
                """,
                (automation_rule_id,),
            )
            rule = cursor.fetchone()

            if rule is None or rule["next_run_at"] != scheduled_for:
                connection.commit()
                return None

            cursor.execute(
                """
                SELECT automation_execution_id
                FROM automation_executions
                WHERE automation_rule_id = %s
                  AND scheduled_for = %s
                LIMIT 1
                """,
                (automation_rule_id, scheduled_for),
            )

            if cursor.fetchone() is not None:
                connection.commit()
                return None

            execution_uuid = str(uuid4())
            status_key = "skipped" if skipped_reason else "running"
            started_at = None if skipped_reason else now
            finished_at = now if skipped_reason else None

            cursor.execute(
                """
                INSERT INTO automation_executions
                (
                    execution_uuid, automation_rule_id, scheduled_for,
                    actuator_id, nutrient_id, action_key, target_state,
                    duration_seconds, amount_ml, status_key, error_message,
                    started_at, finished_at
                )
                VALUES
                (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    execution_uuid,
                    automation_rule_id,
                    scheduled_for,
                    rule["actuator_id"],
                    rule["nutrient_id"],
                    rule["action_key"],
                    rule["target_state"],
                    rule["duration_seconds"],
                    rule["amount_ml"],
                    status_key,
                    skipped_reason,
                    started_at,
                    finished_at,
                ),
            )
            execution_id = cursor.lastrowid
            effective_next_run = (
                None if rule["schedule_type"] == "once" else next_run_at
            )
            cursor.execute(
                """
                UPDATE automation_schedules
                SET next_run_at = %s
                WHERE automation_schedule_id = %s
                """,
                (effective_next_run, rule["automation_schedule_id"]),
            )

            if rule["schedule_type"] == "once":
                cursor.execute(
                    """
                    UPDATE automation_rules
                    SET is_enabled = 0
                    WHERE automation_rule_id = %s
                    """,
                    (automation_rule_id,),
                )

            connection.commit()

            return {
                "automation_execution_id": execution_id,
                "execution_uuid": execution_uuid,
                "automation_rule_id": automation_rule_id,
                "scheduled_for": scheduled_for,
                "actuator_id": rule["actuator_id"],
                "nutrient_id": rule["nutrient_id"],
                "action_key": rule["action_key"],
                "target_state": rule["target_state"],
                "duration_seconds": rule["duration_seconds"],
                "amount_ml": rule["amount_ml"],
                "status_key": status_key,
                "error_message": skipped_reason,
                "started_at": started_at,
                "finished_at": finished_at,
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def get_execution(self, execution_uuid):
        execution_uuid = self._normalize_uuid(
            execution_uuid,
            "execution_uuid",
        )
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                self._execution_select()
                + " WHERE e.execution_uuid = %s LIMIT 1",
                (execution_uuid,),
            )
            return cursor.fetchone()
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def list_executions(self, *, rule_uuid=None, limit=100):
        limit = self._normalize_limit(limit)
        connection = self._connect()
        cursor = None

        try:
            cursor = connection.cursor(dictionary=True)
            sql = self._execution_select()
            params = []

            if rule_uuid is not None:
                rule_uuid = self._normalize_uuid(rule_uuid, "rule_uuid")
                sql += " WHERE r.rule_uuid = %s"
                params.append(rule_uuid)

            sql += " ORDER BY e.scheduled_for DESC, e.automation_execution_id DESC LIMIT %s"
            params.append(limit)
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def mark_dispatched(
        self,
        execution_uuid,
        actuator_command_id,
        *,
        finished_at=None,
    ):
        execution_uuid = self._normalize_uuid(
            execution_uuid,
            "execution_uuid",
        )
        finished_at = finished_at or self._utc_now_naive()
        return self._finish_execution(
            execution_uuid,
            status_key="dispatched",
            actuator_command_id=actuator_command_id,
            error_message=None,
            finished_at=finished_at,
        )

    def mark_failed(
        self,
        execution_uuid,
        error_message,
        *,
        actuator_command_id=None,
        finished_at=None,
    ):
        execution_uuid = self._normalize_uuid(
            execution_uuid,
            "execution_uuid",
        )
        error_message = str(error_message or "").strip()

        if not error_message:
            raise ValueError("error_message es obligatorio.")

        finished_at = finished_at or self._utc_now_naive()
        return self._finish_execution(
            execution_uuid,
            status_key="failed",
            actuator_command_id=actuator_command_id,
            error_message=error_message[:500],
            finished_at=finished_at,
        )

    def _finish_execution(
        self,
        execution_uuid,
        *,
        status_key,
        actuator_command_id,
        error_message,
        finished_at,
    ):
        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                UPDATE automation_executions
                SET
                    status_key = %s,
                    actuator_command_id = %s,
                    error_message = %s,
                    finished_at = %s
                WHERE execution_uuid = %s
                  AND status_key = 'running'
                """,
                (
                    status_key,
                    actuator_command_id,
                    error_message,
                    finished_at,
                    execution_uuid,
                ),
            )

            if cursor.rowcount != 1:
                raise ValueError(
                    "La ejecución no existe o ya fue finalizada."
                )

            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

        return self.get_execution(execution_uuid)

    def fail_abandoned_running(
        self,
        started_before,
        *,
        failed_at=None,
    ):
        failed_at = failed_at or self._utc_now_naive()
        message = (
            "Ejecución recuperada tras reinicio; no se redispara "
            "porque su entrega física es incierta."
        )
        connection = self._connect()
        cursor = None

        try:
            connection.start_transaction()
            cursor = connection.cursor()
            cursor.execute(
                """
                UPDATE automation_executions
                SET
                    status_key = 'failed',
                    error_message = %s,
                    finished_at = %s
                WHERE status_key = 'running'
                  AND started_at < %s
                """,
                (message, failed_at, started_before),
            )
            affected = cursor.rowcount
            connection.commit()
            return affected
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()
