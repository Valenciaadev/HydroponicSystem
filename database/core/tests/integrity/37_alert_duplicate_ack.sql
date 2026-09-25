USE `hydrobox`;
START TRANSACTION;
INSERT INTO `users` (`role_id`, `user_status_id`, `name`, `email`, `password`)
VALUES (1, 1, 'Ack Tester', 'ack@example.invalid', 'not-a-real-secret');
SET @user_id = LAST_INSERT_ID();
INSERT INTO `alerts`
    (`alert_uuid`, `alert_key`, `severity_key`, `subject_type`, `subject_key`,
     `dedupe_key`, `active_dedupe_key`, `status_key`, `summary`, `detail`,
     `first_occurred_at`, `last_occurred_at`, `last_evaluated_at`, `acknowledged_at`)
VALUES ('60000000-0000-4000-8000-000000000031', 'command_timeout', 'warning',
        'command', '60000000-0000-4000-8000-000000000030',
        'command_timeout:command:60000000-0000-4000-8000-000000000030',
        'command_timeout:command:60000000-0000-4000-8000-000000000030',
        'acknowledged', 'Comando demorado', 'Expiró sin estado terminal.',
        NOW(6), NOW(6), NOW(6), NOW(6));
SET @alert_id = LAST_INSERT_ID();
INSERT INTO `alert_acknowledgements`
    (`acknowledgement_uuid`, `alert_id`, `idempotency_key`,
     `actor_type`, `actor_key`, `acknowledged_by_user_id`, `acknowledged_at`)
VALUES
    ('60000000-0000-4000-8000-000000000032', @alert_id,
     'alert-ack-test-0002', 'core_user', CAST(@user_id AS CHAR), @user_id, NOW(6)),
    ('60000000-0000-4000-8000-000000000033', @alert_id,
     'alert-ack-test-0003', 'core_user', CAST(@user_id AS CHAR), @user_id, NOW(6));
ROLLBACK;
