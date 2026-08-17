-- ============================================================
-- HydroBox DB v2
-- Integrity Test: invalid set_state with duration
-- ============================================================
--
-- ESTE TEST DEBE SER RECHAZADO POR MARIADB.
--
-- set_state exige:
--   target_state = 0 o 1
--   duration_ms  = NULL
--
-- Aquí se proporciona duration_ms deliberadamente.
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
    '00000000-0000-4000-8000-000000000503',
    @fan_actuator_id,
    NULL,
    'set_state',
    1,
    5000,
    'pending',
    '2026-08-10 21:20:00.000000'
);

ROLLBACK;
