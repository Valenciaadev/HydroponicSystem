-- ============================================================
-- HydroBox DB v2
-- Integrity Test: actuator set_state workflow
-- ============================================================
--
-- Verifica:
--   1. Un comando set_state válido puede registrarse.
--   2. target_state = 1 y duration_ms = NULL.
--   3. El comando puede avanzar:
--        pending -> sent -> acknowledged
--   4. actuator_states refleja desired/reported state.
--   5. El ROLLBACK restaura completamente el estado inicial.
-- ============================================================

USE `hydrobox`;

START TRANSACTION;

SET @fan_actuator_id = (
    SELECT `actuator_id`
    FROM `actuators`
    WHERE `actuator_key` = 'fan'
    LIMIT 1
);

INSERT INTO `actuator_commands`
(
    `command_uuid`,
    `actuator_id`,
    `requested_by_user_id`,
    `command_key`,
    `target_state`,
    `duration_ms`,
    `status_key`,
    `requested_at`
)
VALUES
(
    '00000000-0000-4000-8000-000000000501',
    @fan_actuator_id,
    NULL,
    'set_state',
    1,
    NULL,
    'pending',
    '2026-08-10 21:10:00.000000'
);

SET @test_command_id = LAST_INSERT_ID();

UPDATE `actuator_states`
SET
    `desired_state` = 1,
    `desired_changed_at` = '2026-08-10 21:10:00.000000'
WHERE `actuator_id` = @fan_actuator_id;

UPDATE `actuator_commands`
SET
    `status_key` = 'sent',
    `sent_at` = '2026-08-10 21:10:01.000000'
WHERE `actuator_command_id` = @test_command_id;

UPDATE `actuator_commands`
SET
    `status_key` = 'acknowledged',
    `acknowledged_at` = '2026-08-10 21:10:02.000000'
WHERE `actuator_command_id` = @test_command_id;

UPDATE `actuator_states`
SET
    `reported_state` = 1,
    `availability_key` = 'online',
    `reported_at` = '2026-08-10 21:10:02.000000',
    `last_seen_at` = '2026-08-10 21:10:02.000000'
WHERE `actuator_id` = @fan_actuator_id;

SELECT
    CASE
        WHEN
            EXISTS
            (
                SELECT 1
                FROM `actuator_commands`
                WHERE `actuator_command_id` = @test_command_id
                  AND `command_key` = 'set_state'
                  AND `target_state` = 1
                  AND `duration_ms` IS NULL
                  AND `status_key` = 'acknowledged'
                  AND `sent_at` IS NOT NULL
                  AND `acknowledged_at` IS NOT NULL
            )

            AND EXISTS
            (
                SELECT 1
                FROM `actuator_states`
                WHERE `actuator_id` = @fan_actuator_id
                  AND `desired_state` = 1
                  AND `reported_state` = 1
                  AND `availability_key` = 'online'
            )

        THEN 'PASS'
        ELSE 'FAIL'
    END AS `set_state_workflow_test`;

ROLLBACK;

SELECT
    CASE
        WHEN
            NOT EXISTS
            (
                SELECT 1
                FROM `actuator_commands`
                WHERE `command_uuid` =
                    '00000000-0000-4000-8000-000000000501'
            )

            AND EXISTS
            (
                SELECT 1
                FROM `actuator_states`
                WHERE `actuator_id` = @fan_actuator_id
                  AND `desired_state` = 0
                  AND `reported_state` IS NULL
                  AND `availability_key` = 'unknown'
                  AND `desired_changed_at` IS NULL
                  AND `reported_at` IS NULL
                  AND `last_seen_at` IS NULL
            )

        THEN 'PASS'
        ELSE 'FAIL'
    END AS `rollback_test`;
