-- ============================================================
-- HydroBox DB v2
-- Test de esquema: Fresh Install
-- ============================================================
--
-- Devuelve:
--   metric   = elemento comprobado
--   actual   = valor existente
--   expected = valor esperado
--
-- Esta prueba es únicamente de lectura.
-- No crea, modifica ni elimina datos.
-- ============================================================

SELECT
    'base_tables' AS metric,
    COUNT(*) AS actual,
    34 AS expected
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'hydrobox'
  AND TABLE_TYPE = 'BASE TABLE'

UNION ALL

SELECT
    'views',
    COUNT(*),
    1
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'hydrobox'
  AND TABLE_TYPE = 'VIEW'

UNION ALL

SELECT 'roles', COUNT(*), 2
FROM hydrobox.roles

UNION ALL

SELECT 'user_statuses', COUNT(*), 3
FROM hydrobox.user_statuses

UNION ALL

SELECT 'users', COUNT(*), 0
FROM hydrobox.users

UNION ALL

SELECT 'user_profiles', COUNT(*), 0
FROM hydrobox.user_profiles

UNION ALL

SELECT 'crops', COUNT(*), 6
FROM hydrobox.crops

UNION ALL

SELECT 'crop_cycles', COUNT(*), 0
FROM hydrobox.crop_cycles

UNION ALL

SELECT 'sensors', COUNT(*), 6
FROM hydrobox.sensors

UNION ALL

SELECT 'crop_sensor_ranges', COUNT(*), 36
FROM hydrobox.crop_sensor_ranges

UNION ALL

SELECT 'measurement_batches', COUNT(*), 0
FROM hydrobox.measurement_batches

UNION ALL

SELECT 'measurement_values', COUNT(*), 0
FROM hydrobox.measurement_values

UNION ALL

SELECT 'actuators', COUNT(*), 6
FROM hydrobox.actuators

UNION ALL

SELECT 'actuator_states', COUNT(*), 6
FROM hydrobox.actuator_states

UNION ALL

SELECT 'actuator_commands', COUNT(*), 0
FROM hydrobox.actuator_commands

UNION ALL

SELECT 'nutrients', COUNT(*), 3
FROM hydrobox.nutrients

UNION ALL

SELECT 'nutrient_applications', COUNT(*), 0
FROM hydrobox.nutrient_applications

UNION ALL

SELECT 'sync_outbox', COUNT(*), 0
FROM hydrobox.sync_outbox

UNION ALL

SELECT 'schema_versions', COUNT(*), 12
FROM hydrobox.schema_versions

UNION ALL

SELECT 'automation_rules', COUNT(*), 0
FROM hydrobox.automation_rules

UNION ALL

SELECT 'automation_schedules', COUNT(*), 0
FROM hydrobox.automation_schedules

UNION ALL

SELECT 'automation_schedule_weekdays', COUNT(*), 0
FROM hydrobox.automation_schedule_weekdays

UNION ALL

SELECT 'automation_executions', COUNT(*), 0
FROM hydrobox.automation_executions

UNION ALL

SELECT 'dosing_requests', COUNT(*), 0
FROM hydrobox.dosing_requests

UNION ALL

SELECT 'sync_ingest_batches', COUNT(*), 0
FROM hydrobox.sync_ingest_batches

UNION ALL

SELECT 'sync_ingest_events', COUNT(*), 0
FROM hydrobox.sync_ingest_events

UNION ALL

SELECT 'sync_event_receipts', COUNT(*), 0
FROM hydrobox.sync_event_receipts

UNION ALL

SELECT 'alerts', COUNT(*), 0
FROM hydrobox.alerts

UNION ALL

SELECT 'alert_events', COUNT(*), 0
FROM hydrobox.alert_events

UNION ALL

SELECT 'alert_acknowledgements', COUNT(*), 0
FROM hydrobox.alert_acknowledgements

UNION ALL

SELECT 'alert_notification_attempts', COUNT(*), 0
FROM hydrobox.alert_notification_attempts

UNION ALL

SELECT 'smart_rules', COUNT(*), 0
FROM hydrobox.smart_rules

UNION ALL

SELECT 'local_command_registrations', COUNT(*), 0
FROM hydrobox.local_command_registrations

UNION ALL
SELECT 'control_authority_changes', COUNT(*), 0 FROM hydrobox.control_authority_changes
UNION ALL
SELECT 'control_authority_heads', COUNT(*), 0 FROM hydrobox.control_authority_heads
UNION ALL
SELECT 'command_authority_preconditions', COUNT(*), 0 FROM hydrobox.command_authority_preconditions

UNION ALL

SELECT
    'current_schema_version',
    COALESCE(MAX(version_number), 0),
    12
FROM hydrobox.schema_versions;
