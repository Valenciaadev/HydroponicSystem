USE `hydrobox`;
START TRANSACTION;
INSERT INTO `alerts`
    (`alert_uuid`, `alert_key`, `severity_key`, `subject_type`, `subject_key`,
     `dedupe_key`, `active_dedupe_key`, `status_key`, `summary`, `detail`,
     `first_occurred_at`, `last_occurred_at`, `last_evaluated_at`)
VALUES ('60000000-0000-4000-8000-000000000051', 'telemetry_stale', 'warning',
        'sensor', 'ph', 'telemetry_stale:sensor:ph', 'telemetry_stale:sensor:ph',
        'open', 'Telemetría antigua', 'La lectura superó freshness.',
        NOW(6), NOW(6), NOW(6));
SET @alert_id = LAST_INSERT_ID();
INSERT INTO `alert_events`
    (`event_uuid`, `alert_id`, `event_key`, `severity_key`, `reason_code`, `occurred_at`)
VALUES ('60000000-0000-4000-8000-000000000052', @alert_id, 'opened',
        'warning', 'CONDITION_DETECTED', NOW(6));
SET @event_id = LAST_INSERT_ID();
INSERT INTO `alert_notification_attempts`
    (`notification_uuid`, `alert_event_id`, `channel_key`, `attempt_number`,
     `status_key`, `attempted_at`, `delivered_at`, `error_code`)
VALUES ('60000000-0000-4000-8000-000000000053', @event_id, 'in_app', 1,
        'delivered', NOW(6), NOW(6), 'SHOULD_BE_NULL');
ROLLBACK;
