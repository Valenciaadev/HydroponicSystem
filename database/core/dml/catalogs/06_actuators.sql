-- ============================================================
-- HydroBox DB v2
-- Catálogo: actuators
-- ============================================================
--
-- Actuadores físicos que forman parte del sistema HydroBox.
--
-- Todos comienzan con safe_state = 0 (apagado).
-- ============================================================

USE `hydrobox`;

INSERT INTO `actuators`
(
    `actuator_key`,
    `name`,
    `actuator_type`,
    `safe_state`,
    `display_order`,
    `is_active`
)
VALUES
(
    'flora_grow_pump',
    'Bomba Flora Grow',
    'dosing_pump',
    0,
    1,
    1
),
(
    'flora_micro_pump',
    'Bomba Flora Micro',
    'dosing_pump',
    0,
    2,
    1
),
(
    'flora_bloom_pump',
    'Bomba Flora Bloom',
    'dosing_pump',
    0,
    3,
    1
),
(
    'water_pump',
    'Bomba de Agua',
    'water_pump',
    0,
    4,
    1
),
(
    'led_lamp',
    'Lámpara LED',
    'light',
    0,
    5,
    1
),
(
    'fan',
    'Ventilador',
    'fan',
    0,
    6,
    1
)
ON DUPLICATE KEY UPDATE
    `name` = VALUES(`name`),
    `actuator_type` = VALUES(`actuator_type`),
    `safe_state` = VALUES(`safe_state`),
    `display_order` = VALUES(`display_order`),
    `is_active` = VALUES(`is_active`);
