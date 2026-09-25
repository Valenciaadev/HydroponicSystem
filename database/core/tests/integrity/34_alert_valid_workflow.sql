-- Integrity Test: open -> acknowledged -> resolved with immutable evidence.
USE `hydrobox`;
START TRANSACTION;

INSERT INTO `users` (`role_id`, `user_status_id`, `name`, `email`, `password`)
VALUES (1, 1, 'Alert Tester', 'alerts@example.invalid', 'not-a-real-secret');
SET @user_id = LAST_INSERT_ID();

INSERT INTO `alerts`
    (`alert_uuid`, `alert_key`, `severity_key`, `subject_type`, `subject_key`,
     `dedupe_key`, `active_dedupe_key`, `status_key`, `summary`, `detail`,
     `first_occurred_at`, `last_occurred_at`, `last_evaluated_at`)
VALUES
    ('60000000-0000-4000-8000-000000000001', 'sensor_out_of_range',
     'warning', 'sensor', 'ph', 'sensor_out_of_range:sensor:ph',
     'sensor_out_of_range:sensor:ph', 'open', 'pH fuera de rango',
     'La última lectura válida está fuera del rango configurado.',
     '2026-09-24 10:00:00.000000', '2026-09-24 10:00:00.000000',
     '2026-09-24 10:00:00.000000');
SET @alert_id = LAST_INSERT_ID();

INSERT INTO `alert_events`
    (`event_uuid`, `alert_id`, `event_key`, `severity_key`, `reason_code`,
     `occurred_at`)
VALUES ('60000000-0000-4000-8000-000000000002', @alert_id, 'opened',
        'warning', 'CONDITION_DETECTED', '2026-09-24 10:00:00.000000');
SET @opened_event_id = LAST_INSERT_ID();

INSERT INTO `alert_notification_attempts`
    (`notification_uuid`, `alert_event_id`, `channel_key`, `attempt_number`,
     `status_key`, `attempted_at`, `delivered_at`)
VALUES ('60000000-0000-4000-8000-000000000003', @opened_event_id, 'in_app', 1,
        'delivered', '2026-09-24 10:00:01.000000',
        '2026-09-24 10:00:01.000000');

UPDATE `alerts`
SET `status_key` = 'acknowledged',
    `acknowledged_at` = '2026-09-24 10:01:00.000000'
WHERE `alert_id` = @alert_id;

INSERT INTO `alert_acknowledgements`
    (`acknowledgement_uuid`, `alert_id`, `idempotency_key`,
     `actor_type`, `actor_key`, `acknowledged_by_user_id`, `acknowledged_at`)
VALUES ('60000000-0000-4000-8000-000000000004', @alert_id,
        'alert-ack-test-0001', 'core_user', CAST(@user_id AS CHAR), @user_id,
        '2026-09-24 10:01:00.000000');

INSERT INTO `alert_events`
    (`event_uuid`, `alert_id`, `event_key`, `severity_key`, `reason_code`,
     `actor_type`, `actor_key`, `actor_user_id`, `occurred_at`)
VALUES ('60000000-0000-4000-8000-000000000005', @alert_id, 'acknowledged',
        'warning', 'USER_ACKNOWLEDGED', 'core_user', CAST(@user_id AS CHAR), @user_id,
        '2026-09-24 10:01:00.000000');

UPDATE `alerts`
SET `status_key` = 'resolved', `active_dedupe_key` = NULL,
    `resolved_at` = '2026-09-24 10:02:00.000000',
    `last_evaluated_at` = '2026-09-24 10:02:00.000000'
WHERE `alert_id` = @alert_id;

INSERT INTO `alert_events`
    (`event_uuid`, `alert_id`, `event_key`, `severity_key`, `reason_code`,
     `occurred_at`)
VALUES ('60000000-0000-4000-8000-000000000006', @alert_id, 'resolved',
        'warning', 'CONDITION_RECOVERED', '2026-09-24 10:02:00.000000');

SELECT CASE WHEN (SELECT `status_key` FROM `alerts`
                  WHERE `alert_id` = @alert_id) = 'resolved'
            THEN 'PASS' ELSE 'FAIL' END;
SELECT CASE WHEN (SELECT COUNT(*) FROM `alert_events`
                  WHERE `alert_id` = @alert_id) = 3
            THEN 'PASS' ELSE 'FAIL' END;
SELECT CASE WHEN (SELECT COUNT(*) FROM `alert_acknowledgements`
                  WHERE `alert_id` = @alert_id) = 1
            THEN 'PASS' ELSE 'FAIL' END;
SELECT CASE WHEN (SELECT `status_key` FROM `alert_notification_attempts`
                  WHERE `alert_event_id` = @opened_event_id) = 'delivered'
            THEN 'PASS' ELSE 'FAIL' END;

INSERT INTO `alerts`
    (`alert_uuid`, `alert_key`, `severity_key`, `subject_type`, `subject_key`,
     `dedupe_key`, `active_dedupe_key`, `status_key`, `summary`, `detail`,
     `first_occurred_at`, `last_occurred_at`, `last_evaluated_at`, `acknowledged_at`)
VALUES
    ('60000000-0000-4000-8000-000000000007', 'edge_offline', 'critical',
     'device', 'edge_main', 'edge_offline:device:edge_main',
     'edge_offline:device:edge_main', 'acknowledged', 'Edge offline',
     'El health observado superó el umbral configurado.',
     '2026-09-24 10:03:00.000000', '2026-09-24 10:03:00.000000',
     '2026-09-24 10:03:00.000000', '2026-09-24 10:04:00.000000');
SET @api_alert_id = LAST_INSERT_ID();

INSERT INTO `alert_acknowledgements`
    (`acknowledgement_uuid`, `alert_id`, `idempotency_key`, `actor_type`,
     `actor_key`, `acknowledged_by_user_id`, `acknowledged_at`)
VALUES
    ('60000000-0000-4000-8000-000000000008', @api_alert_id,
     'alert-ack-api-0001', 'api_user',
     '70000000-0000-4000-8000-000000000001', NULL,
     '2026-09-24 10:04:00.000000');

INSERT INTO `alert_events`
    (`event_uuid`, `alert_id`, `event_key`, `severity_key`, `reason_code`,
     `actor_type`, `actor_key`, `actor_user_id`, `occurred_at`)
VALUES
    ('60000000-0000-4000-8000-000000000009', @api_alert_id,
     'acknowledged', 'critical', 'USER_ACKNOWLEDGED', 'api_user',
     '70000000-0000-4000-8000-000000000001', NULL,
     '2026-09-24 10:04:00.000000');

SELECT CASE WHEN (SELECT `actor_type` FROM `alert_acknowledgements`
                  WHERE `alert_id` = @api_alert_id) = 'api_user'
            THEN 'PASS' ELSE 'FAIL' END;
SELECT CASE WHEN (SELECT `acknowledged_by_user_id`
                  FROM `alert_acknowledgements`
                  WHERE `alert_id` = @api_alert_id) IS NULL
            THEN 'PASS' ELSE 'FAIL' END;

ROLLBACK;

SELECT CASE WHEN (SELECT COUNT(*) FROM `alerts`
                  WHERE `alert_uuid` = '60000000-0000-4000-8000-000000000001') = 0
            THEN 'PASS' ELSE 'FAIL' END;
