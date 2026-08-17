-- ============================================================
-- HydroBox DB v2
-- Integrity Test: actuator run_for
-- ============================================================
--
-- Verifica que:
--   1. Un comando run_for válido pueda registrarse.
--   2. target_state permanezca NULL.
--   3. duration_ms sea mayor que cero.
--   4. El ROLLBACK elimine completamente el comando.
--   5. actuator_states no sea modificado.
-- ============================================================

USE `hydrobox`;

START TRANSACTION;

SET @water_pump_actuator_id = (
    SELECT `actuator_id`
    FROM `actuators`
    WHERE `actuator_key` = 'water_pump'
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
    '00000000-0000-4000-8000-000000000502',
    @water_pump_actuator_id,
    NULL,
    'run_for',
    NULL,
    3452,
    'pending',
    '2026-08-10 21:15:00.000000'
);

SET @test_command_id = LAST_INSERT_ID();

SELECT
    CASE
        WHEN EXISTS
        (
            SELECT 1
            FROM `actuator_commands`
            WHERE `actuator_command_id` = @test_command_id
              AND `actuator_id` = @water_pump_actuator_id
              AND `command_key` = 'run_for'
              AND `target_state` IS NULL
              AND `duration_ms` = 3452
              AND `status_key` = 'pending'
        )
        THEN 'PASS'
        ELSE 'FAIL'
    END AS `run_for_test`;

ROLLBACK;

SELECT
    CASE
        WHEN
            NOT EXISTS
            (
                SELECT 1
                FROM `actuator_commands`
                WHERE `command_uuid` =
                    '00000000-0000-4000-8000-000000000502'
            )

            AND EXISTS
            (
                SELECT 1
                FROM `actuator_states`
                WHERE `actuator_id` = @water_pump_actuator_id
                  AND `desired_state` = 0
                  AND `reported_state` IS NULL
                  AND `availability_key` = 'unknown'
            )

        THEN 'PASS'
        ELSE 'FAIL'
    END AS `rollback_test`;
