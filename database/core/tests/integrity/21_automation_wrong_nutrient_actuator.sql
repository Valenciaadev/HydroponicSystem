-- HydroBox DB v3 - Integrity 21
-- A nutrient dose must use the nutrient's assigned actuator.

USE `hydrobox`;

INSERT INTO `automation_rules`
(
    `rule_uuid`, `name`, `actuator_id`, `nutrient_id`,
    `action_key`, `amount_ml`, `is_enabled`
)
SELECT
    '00000000-0000-4000-8000-000000000710',
    'Actuador incorrecto',
    (SELECT `actuator_id` FROM `actuators` WHERE `actuator_key` = 'fan'),
    `nutrient_id`,
    'nutrient_dose',
    2.500,
    0
FROM `nutrients`
WHERE `nutrient_key` = 'flora_grow';
