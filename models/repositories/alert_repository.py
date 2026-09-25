import json
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from models.repositories.base import RepositoryBase


class AlertNotFoundError(LookupError):
    pass


class AlertConflictError(RuntimeError):
    pass


class AlertRepository(RepositoryBase):
    _ALERT_SELECT = """
        SELECT alert_id, alert_uuid, alert_key, severity_key, subject_type,
               subject_key, dedupe_key, status_key, summary, detail,
               occurrence_count, first_occurred_at, last_occurred_at,
               last_evaluated_at, acknowledged_at, resolved_at,
               correlation_uuid, created_at, updated_at
        FROM alerts
    """

    @staticmethod
    def _utc_now_naive():
        return datetime.now(timezone.utc).replace(tzinfo=None)

    @classmethod
    def _time(cls, value):
        if value is None:
            return cls._utc_now_naive()
        if not isinstance(value, datetime):
            raise ValueError("El timestamp de alertas debe ser datetime.")
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    @staticmethod
    def _key(value, name, maximum=191):
        value = str(value or "").strip()
        if not 1 <= len(value) <= maximum:
            raise ValueError(f"{name} es obligatorio y no puede exceder {maximum} caracteres.")
        return value

    @staticmethod
    def _uuid(value, name):
        value = str(value or "").strip()
        try:
            normalized = str(UUID(value))
        except (ValueError, TypeError, AttributeError) as error:
            raise ValueError(f"{name} no es un UUID válido.") from error
        if normalized != value:
            raise ValueError(f"{name} debe usar su forma canónica.")
        return value

    @classmethod
    def _fetch_alert(cls, cursor, *, alert_uuid=None, alert_id=None, for_update=False):
        if (alert_uuid is None) == (alert_id is None):
            raise ValueError("Debe indicarse exactamente una identidad de alerta.")
        column = "alert_uuid" if alert_uuid is not None else "alert_id"
        value = alert_uuid if alert_uuid is not None else alert_id
        sql = cls._ALERT_SELECT + f" WHERE {column} = %s LIMIT 1"
        if for_update:
            sql += " FOR UPDATE"
        cursor.execute(sql, (value,))
        return cursor.fetchone()

    @staticmethod
    def _insert_event(cursor, alert, event_key, reason_code, occurred_at, *,
                      actor_type=None, actor_key=None, actor_user_id=None):
        event_uuid = str(uuid4())
        cursor.execute(
            """
            INSERT INTO alert_events
                (event_uuid, alert_id, event_key, severity_key, reason_code,
                 actor_type, actor_key, actor_user_id, correlation_uuid, occurred_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (event_uuid, alert["alert_id"], event_key, alert["severity_key"],
             reason_code, actor_type, actor_key, actor_user_id,
             alert.get("correlation_uuid"), occurred_at),
        )
        return {
            "alert_event_id": cursor.lastrowid,
            "event_uuid": event_uuid,
            "event_key": event_key,
            "severity_key": alert["severity_key"],
            "occurred_at": occurred_at,
        }

    def list_alerts(self, *, status_key=None, severity_key=None, limit=100):
        limit = int(limit)
        if not 1 <= limit <= 500:
            raise ValueError("limit debe estar entre 1 y 500.")
        if status_key is not None and status_key not in {"open", "acknowledged", "resolved"}:
            raise ValueError("status_key inválido.")
        if severity_key is not None and severity_key not in {"info", "warning", "critical"}:
            raise ValueError("severity_key inválido.")
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            clauses = []
            params = []
            if status_key:
                clauses.append("status_key = %s")
                params.append(status_key)
            if severity_key:
                clauses.append("severity_key = %s")
                params.append(severity_key)
            sql = self._ALERT_SELECT
            if clauses:
                sql += " WHERE " + " AND ".join(clauses)
            sql += " ORDER BY last_occurred_at DESC, alert_id DESC LIMIT %s"
            params.append(limit)
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def is_schema_ready(self):
        """Return whether Core v6 is explicitly recorded as installed."""
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT 1 FROM schema_versions "
                "WHERE version_number=6 "
                "AND version_key='core-v6-alerts-notifications' LIMIT 1"
            )
            return cursor.fetchone() is not None
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def get_by_uuid(self, alert_uuid):
        alert_uuid = self._uuid(alert_uuid, "alert_uuid")
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            return self._fetch_alert(cursor, alert_uuid=alert_uuid)
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def active_dedupe_keys(self):
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT dedupe_key FROM alerts WHERE status_key IN ('open','acknowledged')")
            return {row["dedupe_key"] for row in cursor.fetchall()}
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def open_or_repeat(self, condition, *, evaluated_at=None, cooldown_seconds=300):
        now = self._time(evaluated_at)
        occurred_at = self._time(condition.occurred_at)
        cooldown_seconds = int(cooldown_seconds)
        if cooldown_seconds < 1:
            raise ValueError("cooldown_seconds debe ser positivo.")
        dedupe_key = self._key(condition.dedupe_key, "dedupe_key")
        connection = self._connect()
        cursor = None
        event = None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(self._ALERT_SELECT + " WHERE active_dedupe_key = %s LIMIT 1 FOR UPDATE", (dedupe_key,))
            alert = cursor.fetchone()
            if alert is None:
                alert_uuid = str(uuid4())
                cursor.execute(
                    """
                    INSERT INTO alerts
                        (alert_uuid, alert_key, severity_key, subject_type,
                         subject_key, dedupe_key, active_dedupe_key, status_key,
                         summary, detail, first_occurred_at, last_occurred_at,
                         last_evaluated_at, correlation_uuid)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,'open',%s,%s,%s,%s,%s,%s)
                    """,
                    (alert_uuid, condition.alert_key, condition.severity_key,
                     condition.subject_type, condition.subject_key, dedupe_key,
                     dedupe_key, condition.summary, condition.detail,
                     occurred_at, occurred_at, now, condition.correlation_uuid),
                )
                alert = self._fetch_alert(cursor, alert_id=cursor.lastrowid)
                event = self._insert_event(cursor, alert, "opened", "CONDITION_DETECTED", occurred_at)
            else:
                repeated = now - alert["last_occurred_at"] >= timedelta(seconds=cooldown_seconds)
                if repeated:
                    cursor.execute(
                        """
                        UPDATE alerts
                        SET severity_key=%s, summary=%s, detail=%s,
                            occurrence_count=occurrence_count+1,
                            last_occurred_at=%s, last_evaluated_at=%s,
                            correlation_uuid=%s
                        WHERE alert_id=%s
                        """,
                        (condition.severity_key, condition.summary, condition.detail,
                         occurred_at, now, condition.correlation_uuid, alert["alert_id"]),
                    )
                    alert = self._fetch_alert(cursor, alert_id=alert["alert_id"])
                    event = self._insert_event(cursor, alert, "repeated", "CONDITION_PERSISTED", occurred_at)
                else:
                    cursor.execute(
                        "UPDATE alerts SET last_evaluated_at=%s WHERE alert_id=%s",
                        (now, alert["alert_id"]),
                    )
                    alert = self._fetch_alert(cursor, alert_id=alert["alert_id"])
            connection.commit()
            return {"alert": alert, "event": event}
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def resolve(self, dedupe_key, *, resolved_at=None):
        dedupe_key = self._key(dedupe_key, "dedupe_key")
        now = self._time(resolved_at)
        connection = self._connect()
        cursor = None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(self._ALERT_SELECT + " WHERE active_dedupe_key=%s LIMIT 1 FOR UPDATE", (dedupe_key,))
            alert = cursor.fetchone()
            if alert is None:
                connection.commit()
                return None
            cursor.execute(
                """
                UPDATE alerts SET status_key='resolved', active_dedupe_key=NULL,
                    resolved_at=%s, last_evaluated_at=%s
                WHERE alert_id=%s
                """,
                (now, now, alert["alert_id"]),
            )
            alert = self._fetch_alert(cursor, alert_id=alert["alert_id"])
            event = self._insert_event(cursor, alert, "resolved", "CONDITION_RECOVERED", now)
            connection.commit()
            return {"alert": alert, "event": event}
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def acknowledge(self, alert_uuid, user_id, idempotency_key, *, acknowledged_at=None):
        alert_uuid = self._uuid(alert_uuid, "alert_uuid")
        idempotency_key = self._key(idempotency_key, "idempotency_key", 128)
        if len(idempotency_key) < 8:
            raise ValueError("idempotency_key debe tener al menos 8 caracteres.")
        user_id = int(user_id)
        if user_id <= 0:
            raise ValueError("user_id debe ser positivo.")
        now = self._time(acknowledged_at)
        connection = self._connect()
        cursor = None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT a.alert_uuid
                FROM alert_acknowledgements aa
                INNER JOIN alerts a ON a.alert_id=aa.alert_id
                WHERE aa.actor_type='core_user' AND aa.actor_key=%s
                  AND aa.idempotency_key=%s
                LIMIT 1
                """,
                (str(user_id), idempotency_key),
            )
            replay = cursor.fetchone()
            if replay is not None:
                if replay["alert_uuid"] != alert_uuid:
                    raise AlertConflictError("La idempotency key pertenece a otra alerta.")
                alert = self._fetch_alert(cursor, alert_uuid=alert_uuid)
                connection.commit()
                return {"alert": alert, "event": None, "idempotent_replay": True}

            alert = self._fetch_alert(cursor, alert_uuid=alert_uuid, for_update=True)
            if alert is None:
                raise AlertNotFoundError("La alerta no existe.")
            if alert["status_key"] == "resolved":
                raise AlertConflictError("Una alerta resuelta no puede acusarse.")
            if alert["status_key"] == "acknowledged":
                raise AlertConflictError("La alerta ya fue acusada con otra identidad.")
            cursor.execute("SELECT id FROM users WHERE id=%s LIMIT 1", (user_id,))
            if cursor.fetchone() is None:
                raise ValueError("El usuario no existe.")

            cursor.execute(
                """
                INSERT INTO alert_acknowledgements
                    (acknowledgement_uuid, alert_id, idempotency_key,
                     actor_type, actor_key, acknowledged_by_user_id,
                     acknowledged_at)
                VALUES (%s,%s,%s,'core_user',%s,%s,%s)
                """,
                (str(uuid4()), alert["alert_id"], idempotency_key,
                 str(user_id), user_id, now),
            )
            cursor.execute(
                "UPDATE alerts SET status_key='acknowledged', acknowledged_at=%s WHERE alert_id=%s",
                (now, alert["alert_id"]),
            )
            alert = self._fetch_alert(cursor, alert_id=alert["alert_id"])
            event = self._insert_event(
                cursor, alert, "acknowledged", "USER_ACKNOWLEDGED", now,
                actor_type="core_user", actor_key=str(user_id),
                actor_user_id=user_id,
            )
            connection.commit()
            return {"alert": alert, "event": event, "idempotent_replay": False}
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def record_notification_attempt(self, alert_event_id, *, delivered, attempted_at=None,
                                    error_code=None, retry_after_seconds=1):
        alert_event_id = int(alert_event_id)
        now = self._time(attempted_at)
        connection = self._connect()
        cursor = None
        try:
            connection.start_transaction()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT COALESCE(MAX(attempt_number),0)+1 AS attempt_number FROM alert_notification_attempts WHERE alert_event_id=%s AND channel_key='in_app' FOR UPDATE",
                (alert_event_id,),
            )
            attempt_number = int(cursor.fetchone()["attempt_number"])
            if delivered:
                params = (str(uuid4()), alert_event_id, attempt_number, now, now, None, None)
            else:
                error_code = self._key(error_code, "error_code", 64).upper()
                next_at = now + timedelta(seconds=max(1, int(retry_after_seconds)))
                params = (str(uuid4()), alert_event_id, attempt_number, now, None, next_at, error_code)
            cursor.execute(
                """
                INSERT INTO alert_notification_attempts
                    (notification_uuid, alert_event_id, channel_key,
                     attempt_number, status_key, attempted_at, delivered_at,
                     next_attempt_at, error_code)
                VALUES (%s,%s,'in_app',%s,%s,%s,%s,%s,%s)
                """,
                (params[0], params[1], params[2], "delivered" if delivered else "failed",
                 params[3], params[4], params[5], params[6]),
            )
            connection.commit()
            return {"attempt_number": attempt_number, "delivered": delivered}
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def list_retryable_notifications(self, *, due_at=None, limit=100):
        due_at = self._time(due_at)
        limit = int(limit)
        if not 1 <= limit <= 500:
            raise ValueError("limit debe estar entre 1 y 500.")
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT n.alert_event_id,n.attempt_number,
                       e.event_uuid,e.event_key,e.occurred_at,
                       a.alert_id,a.alert_uuid,a.alert_key,a.severity_key,
                       a.subject_type,a.subject_key,a.status_key,a.summary,
                       a.detail,a.occurrence_count,a.first_occurred_at,
                       a.last_occurred_at,a.acknowledged_at,a.resolved_at
                FROM alert_notification_attempts n
                INNER JOIN alert_events e ON e.alert_event_id=n.alert_event_id
                INNER JOIN alerts a ON a.alert_id=e.alert_id
                LEFT JOIN alert_notification_attempts later
                  ON later.alert_event_id=n.alert_event_id
                 AND later.channel_key=n.channel_key
                 AND later.attempt_number>n.attempt_number
                WHERE n.status_key='failed' AND n.next_attempt_at<=%s
                  AND later.alert_notification_attempt_id IS NULL
                ORDER BY n.next_attempt_at,n.alert_notification_attempt_id
                LIMIT %s
                """,
                (due_at, limit),
            )
            return cursor.fetchall()
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def load_evaluation_snapshot(self):
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT s.sensor_key, mv.value, mb.captured_at, mb.event_uuid,
                       csr.min_value, csr.max_value
                FROM crop_cycles cc
                INNER JOIN crop_sensor_ranges csr ON csr.crop_id=cc.crop_id
                INNER JOIN sensors s ON s.sensor_id=csr.sensor_id AND s.is_active=1
                LEFT JOIN measurement_values mv ON mv.sensor_id=s.sensor_id
                  AND mv.measurement_batch_id=(
                    SELECT mv2.measurement_batch_id FROM measurement_values mv2
                    INNER JOIN measurement_batches mb2 ON mb2.measurement_batch_id=mv2.measurement_batch_id
                    WHERE mv2.sensor_id=s.sensor_id
                    ORDER BY mb2.captured_at DESC, mb2.measurement_batch_id DESC LIMIT 1)
                LEFT JOIN measurement_batches mb ON mb.measurement_batch_id=mv.measurement_batch_id
                WHERE cc.is_active=1
                ORDER BY s.display_order
                """
            )
            sensors = cursor.fetchall()
            cursor.execute(
                """
                SELECT a.actuator_key, st.availability_key, st.last_seen_at
                FROM actuators a INNER JOIN actuator_states st ON st.actuator_id=a.actuator_id
                WHERE a.is_active=1 ORDER BY a.display_order
                """
            )
            actuators = cursor.fetchall()
            cursor.execute(
                "SELECT command_uuid,status_key,expires_at FROM actuator_commands WHERE expires_at IS NOT NULL"
            )
            commands = cursor.fetchall()
            cursor.execute(
                """
                SELECT CONCAT(n.nutrient_key,':',a.actuator_key) AS subject_key,
                       dr.request_uuid, dr.status_key,
                       COALESCE(dr.failed_at,dr.completed_at,dr.requested_at) AS evidence_at
                FROM dosing_requests dr
                INNER JOIN nutrients n ON n.nutrient_id=dr.nutrient_id
                INNER JOIN actuators a ON a.actuator_id=dr.actuator_id
                LEFT JOIN dosing_requests newer ON newer.nutrient_id=dr.nutrient_id
                  AND newer.actuator_id=dr.actuator_id
                  AND (newer.requested_at>dr.requested_at OR
                       (newer.requested_at=dr.requested_at AND newer.dosing_request_id>dr.dosing_request_id))
                WHERE newer.dosing_request_id IS NULL
                """
            )
            dosing = cursor.fetchall()
            cursor.execute(
                """
                SELECT r.rule_uuid,e.execution_uuid,e.status_key,
                       COALESCE(e.finished_at,e.started_at,e.created_at) AS evidence_at
                FROM automation_rules r
                INNER JOIN automation_executions e ON e.automation_rule_id=r.automation_rule_id
                LEFT JOIN automation_executions newer ON newer.automation_rule_id=e.automation_rule_id
                  AND (newer.created_at>e.created_at OR
                       (newer.created_at=e.created_at AND newer.automation_execution_id>e.automation_execution_id))
                WHERE newer.automation_execution_id IS NULL
                """
            )
            automation = cursor.fetchall()
            cursor.execute(
                """
                SELECT e.device_key,e.event_uuid,e.event_payload
                FROM sync_ingest_events e
                LEFT JOIN sync_ingest_events newer ON newer.site_key=e.site_key
                  AND newer.device_key=e.device_key
                  AND newer.event_type='device.health_reported'
                  AND newer.source_sequence>e.source_sequence
                WHERE e.event_type='device.health_reported'
                  AND newer.sync_ingest_event_id IS NULL
                """
            )
            devices = []
            for row in cursor.fetchall():
                payload = row.pop("event_payload")
                try:
                    if isinstance(payload, bytes):
                        payload = payload.decode("utf-8")
                    payload = json.loads(payload) if isinstance(payload, str) else payload
                except (TypeError, ValueError):
                    continue
                if not isinstance(payload, dict):
                    continue
                devices.append({**row, "observed_at": payload.get("observed_at"),
                                "status": payload.get("status"),
                                "components": payload.get("components", [])})
            return {"sensors": sensors, "actuators": actuators, "commands": commands,
                    "dosing": dosing, "automation": automation, "devices": devices}
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()
