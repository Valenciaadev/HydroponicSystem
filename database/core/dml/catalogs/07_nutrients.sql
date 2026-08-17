-- ============================================================
-- HydroBox DB v2
-- Catálogo: nutrients
-- ============================================================
--
-- Nutrientes utilizados actualmente por HydroBox.
--
-- Cada nutriente se asocia a su actuador lógico de
-- dosificación mediante actuator_key.
-- ============================================================

USE `hydrobox`;

INSERT INTO `nutrients`
(
    `nutrient_key`,
    `name`,
    `dosing_actuator_id`,
    `description`,
    `display_order`,
    `is_active`
)
VALUES
(
    'flora_grow',
    'Flora Grow',
    (
        SELECT `actuator_id`
        FROM `actuators`
        WHERE `actuator_key` = 'flora_grow_pump'
    ),
    NULL,
    1,
    1
),
(
    'flora_micro',
    'Flora Micro',
    (
        SELECT `actuator_id`
        FROM `actuators`
        WHERE `actuator_key` = 'flora_micro_pump'
    ),
    NULL,
    2,
    1
),
(
    'flora_bloom',
    'Flora Bloom',
    (
        SELECT `actuator_id`
        FROM `actuators`
        WHERE `actuator_key` = 'flora_bloom_pump'
    ),
    NULL,
    3,
    1
)
ON DUPLICATE KEY UPDATE
    `name` = VALUES(`name`),
    `dosing_actuator_id` = VALUES(`dosing_actuator_id`),
    `description` = VALUES(`description`),
    `display_order` = VALUES(`display_order`),
    `is_active` = VALUES(`is_active`);
