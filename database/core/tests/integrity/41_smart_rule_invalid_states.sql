USE `hydrobox`;
START TRANSACTION;

INSERT INTO `smart_rules`
    (`rule_uuid`, `name`, `sensor_id`, `direction_key`, `threshold_value`,
     `hysteresis`, `debounce_seconds`, `cooldown_seconds`, `freshness_seconds`,
     `priority`, `actuator_id`, `actuator_type`, `active_state`, `inactive_state`)
SELECT
    '70000000-0000-4000-8000-000000000002', 'Estados inválidos',
    s.`sensor_id`, 'above', 28.0000, 1.0000, 0, 0, 60, 50,
    a.`actuator_id`, a.`actuator_type`, 1, 1
FROM `sensors` s
CROSS JOIN `actuators` a
WHERE s.`sensor_key` = 'air_temperature' AND a.`actuator_key` = 'fan';

ROLLBACK;
