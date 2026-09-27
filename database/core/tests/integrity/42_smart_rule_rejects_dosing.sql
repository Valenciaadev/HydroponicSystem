USE `hydrobox`;
START TRANSACTION;

INSERT INTO `smart_rules`
    (`rule_uuid`, `name`, `sensor_id`, `direction_key`, `threshold_value`,
     `hysteresis`, `debounce_seconds`, `cooldown_seconds`, `freshness_seconds`,
     `priority`, `actuator_id`, `actuator_type`, `active_state`, `inactive_state`)
SELECT
    '70000000-0000-4000-8000-000000000003', 'Dosing prohibido',
    s.`sensor_id`, 'below', 5.5000, 0.2000, 30, 300, 60, 100,
    a.`actuator_id`, a.`actuator_type`, 1, 0
FROM `sensors` s
CROSS JOIN `actuators` a
WHERE s.`sensor_key` = 'ph' AND a.`actuator_key` = 'flora_grow_pump';

ROLLBACK;
