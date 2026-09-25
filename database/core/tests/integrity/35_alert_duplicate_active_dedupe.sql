USE `hydrobox`;
START TRANSACTION;
INSERT INTO `alerts`
    (`alert_uuid`, `alert_key`, `severity_key`, `subject_type`, `subject_key`,
     `dedupe_key`, `active_dedupe_key`, `status_key`, `summary`, `detail`,
     `first_occurred_at`, `last_occurred_at`, `last_evaluated_at`)
VALUES
    ('60000000-0000-4000-8000-000000000011', 'telemetry_stale', 'warning',
     'sensor', 'ph', 'telemetry_stale:sensor:ph', 'telemetry_stale:sensor:ph',
     'open', 'Telemetría antigua', 'La lectura superó el umbral de freshness.',
     NOW(6), NOW(6), NOW(6)),
    ('60000000-0000-4000-8000-000000000012', 'telemetry_stale', 'warning',
     'sensor', 'ph', 'telemetry_stale:sensor:ph', 'telemetry_stale:sensor:ph',
     'open', 'Telemetría antigua', 'La lectura superó el umbral de freshness.',
     NOW(6), NOW(6), NOW(6));
ROLLBACK;
