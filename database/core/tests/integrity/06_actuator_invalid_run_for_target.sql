-- ============================================================
-- HydroBox DB v2
-- Integrity Test: invalid run_for with target state
-- ============================================================
--
-- ESTE TEST DEBE SER RECHAZADO POR MARIADB.
--
-- run_for exige:
--   target_state = NULL
--   duration_ms  > 0
--
-- Aquí se proporciona target_state deliberadamente.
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
    '00000000-0000-4000-8000-000000000504',
    @water_pump_actuator_id,
    NULL,
    'run_for',
    1,
    3452,
    'pending',
    '2026-08-10 21:25:00.000000'
);

ROLLBACK;
