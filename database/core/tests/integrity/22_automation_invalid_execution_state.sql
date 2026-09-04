-- HydroBox DB v3 - Integrity 22
-- dispatched requires a linked actuator command.

USE `hydrobox`;

START TRANSACTION;

INSERT INTO `automation_rules`
    (`rule_uuid`, `name`, `actuator_id`, `action_key`,
     `target_state`, `is_enabled`)
SELECT
    '00000000-0000-4000-8000-000000000711',
    'Estado inválido', `actuator_id`, 'set_state', 1, 0
FROM `actuators`
WHERE `actuator_key` = 'fan';

SET @automation_rule_id = LAST_INSERT_ID();
SET @fan_actuator_id = (
    SELECT `actuator_id` FROM `actuators`
    WHERE `actuator_key` = 'fan'
);

INSERT INTO `automation_executions`
(
    `execution_uuid`, `automation_rule_id`, `scheduled_for`,
    `actuator_id`, `action_key`, `target_state`, `status_key`,
    `started_at`, `finished_at`
)
VALUES
(
    '00000000-0000-4000-8000-000000000712',
    @automation_rule_id,
    '2026-09-05 16:00:00.000000',
    @fan_actuator_id,
    'set_state',
    1,
    'dispatched',
    '2026-09-05 16:00:00.000000',
    '2026-09-05 16:00:01.000000'
);

ROLLBACK;
