USE `hydrobox`;
START TRANSACTION;
INSERT INTO `alerts`
    (`alert_uuid`, `alert_key`, `severity_key`, `subject_type`, `subject_key`,
     `dedupe_key`, `active_dedupe_key`, `status_key`, `summary`, `detail`,
     `first_occurred_at`, `last_occurred_at`, `last_evaluated_at`)
VALUES ('60000000-0000-4000-8000-000000000041', 'telemetry_stale', 'warning',
        'sensor', 'ph', 'telemetry_stale:sensor:ph', 'telemetry_stale:sensor:ph',
        'open', 'Telemetría antigua', 'La lectura superó freshness.',
        NOW(6), NOW(6), NOW(6));
SET @alert_id = LAST_INSERT_ID();
INSERT INTO `alert_events`
    (`event_uuid`, `alert_id`, `event_key`, `severity_key`, `reason_code`, `occurred_at`)
VALUES ('60000000-0000-4000-8000-000000000042', @alert_id, 'opened',
        'warning', 'CONDITION_DETECTED', NOW(6));
UPDATE `alert_events` SET `reason_code` = 'MUTATED'
WHERE `event_uuid` = '60000000-0000-4000-8000-000000000042';
ROLLBACK;
