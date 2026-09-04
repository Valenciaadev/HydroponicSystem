-- HydroBox DB v3 - Integrity 19
-- A daily schedule cannot carry once_at_utc.

USE `hydrobox`;

START TRANSACTION;

INSERT INTO `automation_rules`
    (`rule_uuid`, `name`, `actuator_id`, `action_key`,
     `target_state`, `is_enabled`)
SELECT
    '00000000-0000-4000-8000-000000000708',
    'Schedule inválido', `actuator_id`, 'set_state', 0, 0
FROM `actuators`
WHERE `actuator_key` = 'fan';

SET @automation_rule_id = LAST_INSERT_ID();

INSERT INTO `automation_schedules`
(
    `automation_rule_id`, `schedule_type`, `once_at_utc`,
    `time_of_day`, `timezone_name`, `misfire_grace_seconds`
)
VALUES
(
    @automation_rule_id, 'daily', '2026-09-06 12:00:00.000000',
    '06:00:00', 'America/Mexico_City', 300
);

ROLLBACK;
