-- HydroBox DB v3 - Integrity 18
-- A rule occurrence can be claimed only once.

USE `hydrobox`;

START TRANSACTION;

SET @fan_actuator_id = (
    SELECT `actuator_id` FROM `actuators`
    WHERE `actuator_key` = 'fan'
);

INSERT INTO `automation_rules`
    (`rule_uuid`, `name`, `actuator_id`, `action_key`,
     `target_state`, `is_enabled`)
VALUES
    ('00000000-0000-4000-8000-000000000705',
     'Deduplicación', @fan_actuator_id, 'set_state', 1, 1);

SET @automation_rule_id = LAST_INSERT_ID();

INSERT INTO `automation_executions`
    (`execution_uuid`, `automation_rule_id`, `scheduled_for`,
     `actuator_id`, `action_key`, `target_state`, `status_key`,
     `started_at`)
VALUES
    ('00000000-0000-4000-8000-000000000706',
     @automation_rule_id, '2026-09-05 15:00:00.000000',
     @fan_actuator_id, 'set_state', 1, 'running',
     '2026-09-05 15:00:00.000000');

INSERT INTO `automation_executions`
    (`execution_uuid`, `automation_rule_id`, `scheduled_for`,
     `actuator_id`, `action_key`, `target_state`, `status_key`,
     `started_at`)
VALUES
    ('00000000-0000-4000-8000-000000000707',
     @automation_rule_id, '2026-09-05 15:00:00.000000',
     @fan_actuator_id, 'set_state', 1, 'running',
     '2026-09-05 15:00:00.000000');

ROLLBACK;
