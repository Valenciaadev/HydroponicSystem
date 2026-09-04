-- HydroBox DB v3 - Integrity 20
-- ISO weekdays are restricted to 1..7.

USE `hydrobox`;

START TRANSACTION;

INSERT INTO `automation_rules`
    (`rule_uuid`, `name`, `actuator_id`, `action_key`,
     `target_state`, `is_enabled`)
SELECT
    '00000000-0000-4000-8000-000000000709',
    'Weekday inválido', `actuator_id`, 'set_state', 0, 0
FROM `actuators`
WHERE `actuator_key` = 'fan';

SET @automation_rule_id = LAST_INSERT_ID();

INSERT INTO `automation_schedules`
    (`automation_rule_id`, `schedule_type`, `time_of_day`,
     `timezone_name`, `misfire_grace_seconds`)
VALUES
    (@automation_rule_id, 'weekdays', '06:00:00',
     'America/Mexico_City', 300);

SET @automation_schedule_id = LAST_INSERT_ID();

INSERT INTO `automation_schedule_weekdays`
    (`automation_schedule_id`, `iso_weekday`)
VALUES
    (@automation_schedule_id, 8);

ROLLBACK;
