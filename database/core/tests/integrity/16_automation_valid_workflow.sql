-- HydroBox DB v3 - Integrity 16
-- Valid rule, schedule, execution and dispatch lifecycle.

USE `hydrobox`;

START TRANSACTION;

SET @fan_actuator_id = (
    SELECT `actuator_id` FROM `actuators`
    WHERE `actuator_key` = 'fan'
);

INSERT INTO `automation_rules`
(
    `rule_uuid`, `name`, `actuator_id`, `action_key`,
    `target_state`, `is_enabled`
)
VALUES
(
    '00000000-0000-4000-8000-000000000701',
    'Ventilación diaria de prueba',
    @fan_actuator_id,
    'set_state',
    1,
    1
);

SET @automation_rule_id = LAST_INSERT_ID();

INSERT INTO `automation_schedules`
(
    `automation_rule_id`, `schedule_type`, `time_of_day`,
    `timezone_name`, `next_run_at`, `misfire_grace_seconds`
)
VALUES
(
    @automation_rule_id,
    'daily',
    '08:30:00',
    'America/Mexico_City',
    '2026-09-05 14:30:00.000000',
    300
);

INSERT INTO `automation_executions`
(
    `execution_uuid`, `automation_rule_id`, `scheduled_for`,
    `actuator_id`, `action_key`, `target_state`, `status_key`,
    `started_at`
)
VALUES
(
    '00000000-0000-4000-8000-000000000702',
    @automation_rule_id,
    '2026-09-05 14:30:00.000000',
    @fan_actuator_id,
    'set_state',
    1,
    'running',
    '2026-09-05 14:30:00.100000'
);

SET @automation_execution_id = LAST_INSERT_ID();

INSERT INTO `actuator_commands`
(
    `command_uuid`, `actuator_id`, `command_key`, `target_state`,
    `status_key`, `requested_at`, `sent_at`
)
VALUES
(
    '00000000-0000-4000-8000-000000000703',
    @fan_actuator_id,
    'set_state',
    1,
    'sent',
    '2026-09-05 14:30:00.200000',
    '2026-09-05 14:30:00.300000'
);

SET @actuator_command_id = LAST_INSERT_ID();

UPDATE `automation_executions`
SET
    `status_key` = 'dispatched',
    `actuator_command_id` = @actuator_command_id,
    `finished_at` = '2026-09-05 14:30:00.400000'
WHERE `automation_execution_id` = @automation_execution_id;

SELECT CASE WHEN EXISTS (
    SELECT 1
    FROM `automation_executions`
    WHERE `automation_execution_id` = @automation_execution_id
      AND `status_key` = 'dispatched'
      AND `actuator_command_id` = @actuator_command_id
) THEN 'PASS' ELSE 'FAIL' END AS `automation_workflow_test`;

ROLLBACK;

SELECT CASE WHEN
    NOT EXISTS (
        SELECT 1 FROM `automation_rules`
        WHERE `rule_uuid` = '00000000-0000-4000-8000-000000000701'
    )
    AND NOT EXISTS (
        SELECT 1 FROM `actuator_commands`
        WHERE `command_uuid` = '00000000-0000-4000-8000-000000000703'
    )
THEN 'PASS' ELSE 'FAIL' END AS `rollback_test`;
