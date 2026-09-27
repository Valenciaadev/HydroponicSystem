USE `hydrobox`;
START TRANSACTION;

INSERT INTO `smart_rules`
    (`rule_uuid`, `name`, `sensor_id`, `direction_key`, `threshold_value`,
     `hysteresis`, `debounce_seconds`, `cooldown_seconds`, `freshness_seconds`,
     `priority`, `actuator_id`, `actuator_type`, `active_state`, `inactive_state`,
     `is_enabled`)
SELECT
    '70000000-0000-4000-8000-000000000001', 'Ventilar por temperatura',
    s.`sensor_id`, 'above', 28.0000, 1.5000, 30, 120, 60, 80,
    a.`actuator_id`, a.`actuator_type`, 1, 0, 1
FROM `sensors` s
CROSS JOIN `actuators` a
WHERE s.`sensor_key` = 'air_temperature' AND a.`actuator_key` = 'fan';

SELECT IF(
    COUNT(*) = 1 AND MIN(`version`) = 1 AND MIN(`active_state`) = 1,
    'PASS', 'FAIL'
)
FROM `smart_rules`
WHERE `rule_uuid` = '70000000-0000-4000-8000-000000000001';

ROLLBACK;
