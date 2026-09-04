-- HydroBox DB v3 - Integrity 17
-- A set_state rule must not carry a duration.

USE `hydrobox`;

INSERT INTO `automation_rules`
(
    `rule_uuid`, `name`, `actuator_id`, `action_key`,
    `target_state`, `duration_seconds`, `is_enabled`
)
SELECT
    '00000000-0000-4000-8000-000000000704',
    'Payload inválido',
    `actuator_id`,
    'set_state',
    1,
    60,
    0
FROM `actuators`
WHERE `actuator_key` = 'fan';
