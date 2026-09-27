from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4

from models.repositories.base import RepositoryBase


class SmartRuleNotFoundError(LookupError):
    pass


class SmartRuleConflictError(RuntimeError):
    pass


class SmartRuleRepository(RepositoryBase):
    """Persistence boundary for versioned Smart Rule definitions."""

    _RULE_SELECT = """
        SELECT
            r.smart_rule_id,
            r.rule_uuid,
            r.version,
            r.name,
            r.sensor_id,
            s.sensor_key,
            s.name AS sensor_name,
            s.unit_symbol,
            r.direction_key,
            r.threshold_value,
            r.hysteresis,
            r.debounce_seconds,
            r.cooldown_seconds,
            r.freshness_seconds,
            r.priority,
            r.actuator_id,
            a.actuator_key,
            a.name AS actuator_name,
            r.actuator_type,
            r.active_state,
            r.inactive_state,
            r.created_by_user_id,
            r.is_enabled,
            r.deleted_at,
            r.created_at,
            r.updated_at
        FROM smart_rules AS r
        INNER JOIN sensors AS s ON s.sensor_id = r.sensor_id
        INNER JOIN actuators AS a ON a.actuator_id = r.actuator_id
    """

    @staticmethod
    def _utc_now_naive():
        return datetime.now(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _uuid(value, field_name="rule_uuid"):
        value = str(value or "").strip()
        try:
            normalized = str(UUID(value))
        except (ValueError, TypeError, AttributeError) as error:
            raise ValueError(f"{field_name} no es un UUID valido.") from error
        if normalized != value:
            raise ValueError(f"{field_name} debe usar su forma canonica.")
        return value

    @staticmethod
    def _expected_version(value):
        if isinstance(value, bool):
            raise ValueError("expected_version debe ser un entero positivo.")
        try:
            numeric = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as error:
            raise ValueError(
                "expected_version debe ser un entero positivo."
            ) from error
        if not numeric.is_finite() or numeric != numeric.to_integral_value():
            raise ValueError("expected_version debe ser un entero positivo.")
        normalized = int(numeric)
        if normalized <= 0:
            raise ValueError("expected_version debe ser un entero positivo.")
        return normalized

    @classmethod
    def _fetch(
        cls,
        cursor,
        rule_uuid,
        *,
        include_deleted=False,
        for_update=False,
    ):
        sql = cls._RULE_SELECT + " WHERE r.rule_uuid = %s"
        if not include_deleted:
            sql += " AND r.deleted_at IS NULL"
        sql += " LIMIT 1"
        if for_update:
            sql += " FOR UPDATE"
        cursor.execute(sql, (rule_uuid,))
        return cursor.fetchone()

    @staticmethod
    def _assert_version(rule, expected_version):
        if rule["version"] != expected_version:
            raise SmartRuleConflictError(
                "La Smart Rule cambio desde que fue leida."
            )

    def is_schema_ready(self):
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT 1 FROM schema_versions "
                "WHERE version_number=7 "
                "AND version_key='core-v7-smart-rules' LIMIT 1"
            )
            return cursor.fetchone() is not None
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def get_rule(self, rule_uuid, *, include_deleted=False):
        rule_uuid = self._uuid(rule_uuid)
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            return self._fetch(
                cursor,
                rule_uuid,
                include_deleted=include_deleted,
            )
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def list_rules(self, *, include_deleted=False, enabled_only=False):
        if include_deleted and enabled_only:
            raise ValueError(
                "enabled_only no puede combinarse con include_deleted."
            )
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            clauses = []
            if not include_deleted:
                clauses.append("r.deleted_at IS NULL")
            if enabled_only:
                clauses.append("r.is_enabled = 1")
            sql = self._RULE_SELECT
            if clauses:
                sql += " WHERE " + " AND ".join(clauses)
            sql += " ORDER BY r.name, r.rule_uuid"
            cursor.execute(sql)
            return cursor.fetchall()
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def create_rule(self, definition):
        rule_uuid = self._uuid(
            definition.get("rule_uuid") or str(uuid4())
        )
        connection = self._connect()
        cursor = None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                INSERT INTO smart_rules
                (
                    rule_uuid, name, sensor_id, direction_key,
                    threshold_value, hysteresis, debounce_seconds,
                    cooldown_seconds, freshness_seconds, priority,
                    actuator_id, actuator_type, active_state,
                    inactive_state, created_by_user_id, is_enabled
                )
                VALUES
                (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                 %s, %s, %s, %s, %s, %s)
                """,
                (
                    rule_uuid,
                    definition["name"],
                    definition["sensor_id"],
                    definition["direction_key"],
                    definition["threshold_value"],
                    definition["hysteresis"],
                    definition["debounce_seconds"],
                    definition["cooldown_seconds"],
                    definition["freshness_seconds"],
                    definition["priority"],
                    definition["actuator_id"],
                    definition["actuator_type"],
                    definition["active_state"],
                    definition["inactive_state"],
                    definition.get("created_by_user_id"),
                    int(definition.get("is_enabled", False)),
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

    def update_rule(self, rule_uuid, definition, *, expected_version):
        rule_uuid = self._uuid(rule_uuid)
        expected_version = self._expected_version(expected_version)
        connection = self._connect()
        cursor = None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            current = self._fetch(cursor, rule_uuid, for_update=True)
            if current is None:
                raise SmartRuleNotFoundError("La Smart Rule no existe.")
            self._assert_version(current, expected_version)
            cursor.execute(
                """
                UPDATE smart_rules
                SET version = version + 1,
                    name = %s,
                    sensor_id = %s,
                    direction_key = %s,
                    threshold_value = %s,
                    hysteresis = %s,
                    debounce_seconds = %s,
                    cooldown_seconds = %s,
                    freshness_seconds = %s,
                    priority = %s,
                    actuator_id = %s,
                    actuator_type = %s,
                    active_state = %s,
                    inactive_state = %s,
                    is_enabled = %s
                WHERE smart_rule_id = %s
                """,
                (
                    definition["name"],
                    definition["sensor_id"],
                    definition["direction_key"],
                    definition["threshold_value"],
                    definition["hysteresis"],
                    definition["debounce_seconds"],
                    definition["cooldown_seconds"],
                    definition["freshness_seconds"],
                    definition["priority"],
                    definition["actuator_id"],
                    definition["actuator_type"],
                    definition["active_state"],
                    definition["inactive_state"],
                    int(definition.get("is_enabled", False)),
                    current["smart_rule_id"],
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

    def set_enabled(self, rule_uuid, enabled, *, expected_version):
        rule_uuid = self._uuid(rule_uuid)
        expected_version = self._expected_version(expected_version)
        enabled = bool(enabled)
        connection = self._connect()
        cursor = None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            current = self._fetch(cursor, rule_uuid, for_update=True)
            if current is None:
                raise SmartRuleNotFoundError("La Smart Rule no existe.")
            self._assert_version(current, expected_version)
            if bool(current["is_enabled"]) != enabled:
                cursor.execute(
                    """
                    UPDATE smart_rules
                    SET is_enabled = %s, version = version + 1
                    WHERE smart_rule_id = %s
                    """,
                    (int(enabled), current["smart_rule_id"]),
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

    def soft_delete(self, rule_uuid, *, expected_version, deleted_at=None):
        rule_uuid = self._uuid(rule_uuid)
        expected_version = self._expected_version(expected_version)
        deleted_at = deleted_at or self._utc_now_naive()
        connection = self._connect()
        cursor = None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            current = self._fetch(cursor, rule_uuid, for_update=True)
            if current is None:
                raise SmartRuleNotFoundError("La Smart Rule no existe.")
            self._assert_version(current, expected_version)
            cursor.execute(
                """
                UPDATE smart_rules
                SET is_enabled = 0,
                    deleted_at = %s,
                    version = version + 1
                WHERE smart_rule_id = %s
                """,
                (deleted_at, current["smart_rule_id"]),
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
