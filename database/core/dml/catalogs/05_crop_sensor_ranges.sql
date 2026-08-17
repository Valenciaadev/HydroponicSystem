-- ============================================================
-- HydroBox DB v2
-- Catálogo: crop_sensor_ranges
-- ============================================================
--
-- Fuente legacy contrastada:
--   - DB Desktop
--   - DB Web
--
-- Ambas fuentes contienen los mismos 36 rangos.
--
-- Los hardcodes existentes en clientes antiguos, especialmente
-- Mobile, no forman parte de esta fuente canónica.
-- ============================================================

USE `hydrobox`;

INSERT INTO `crop_sensor_ranges`
(
    `crop_id`,
    `sensor_id`,
    `min_value`,
    `max_value`
)
VALUES

-- ------------------------------------------------------------
-- Lechuga
-- ------------------------------------------------------------
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'lettuce'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'ph'),
    5.5000,
    6.5000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'lettuce'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_temperature'),
    18.0000,
    24.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'lettuce'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'orp'),
    300.0000,
    400.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'lettuce'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_level'),
    5.0000,
    25.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'lettuce'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_temperature'),
    18.0000,
    22.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'lettuce'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_humidity'),
    50.0000,
    70.0000
),

-- ------------------------------------------------------------
-- Espinaca
-- ------------------------------------------------------------
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'spinach'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'ph'),
    5.5000,
    6.6000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'spinach'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_temperature'),
    15.0000,
    21.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'spinach'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'orp'),
    300.0000,
    400.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'spinach'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_level'),
    5.0000,
    25.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'spinach'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_temperature'),
    16.0000,
    20.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'spinach'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_humidity'),
    60.0000,
    80.0000
),

-- ------------------------------------------------------------
-- Acelga
-- ------------------------------------------------------------
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'chard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'ph'),
    6.0000,
    6.5000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'chard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_temperature'),
    18.0000,
    24.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'chard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'orp'),
    300.0000,
    400.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'chard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_level'),
    5.0000,
    25.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'chard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_temperature'),
    18.0000,
    22.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'chard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_humidity'),
    60.0000,
    80.0000
),

-- ------------------------------------------------------------
-- Rúcula
-- ------------------------------------------------------------
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'arugula'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'ph'),
    6.0000,
    7.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'arugula'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_temperature'),
    17.0000,
    23.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'arugula'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'orp'),
    300.0000,
    400.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'arugula'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_level'),
    5.0000,
    25.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'arugula'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_temperature'),
    18.0000,
    22.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'arugula'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_humidity'),
    60.0000,
    75.0000
),

-- ------------------------------------------------------------
-- Albahaca
-- ------------------------------------------------------------
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'basil'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'ph'),
    6.0000,
    6.2000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'basil'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_temperature'),
    20.0000,
    26.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'basil'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'orp'),
    300.0000,
    400.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'basil'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_level'),
    5.0000,
    25.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'basil'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_temperature'),
    20.0000,
    24.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'basil'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_humidity'),
    60.0000,
    70.0000
),

-- ------------------------------------------------------------
-- Mostaza
-- ------------------------------------------------------------
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'mustard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'ph'),
    6.0000,
    6.5000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'mustard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_temperature'),
    20.0000,
    24.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'mustard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'orp'),
    300.0000,
    400.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'mustard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'water_level'),
    5.0000,
    25.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'mustard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_temperature'),
    18.0000,
    22.0000
),
(
    (SELECT `crop_id` FROM `crops` WHERE `crop_key` = 'mustard'),
    (SELECT `sensor_id` FROM `sensors` WHERE `sensor_key` = 'air_humidity'),
    50.0000,
    70.0000
)

ON DUPLICATE KEY UPDATE
    `min_value` = VALUES(`min_value`),
    `max_value` = VALUES(`max_value`),
    `updated_at` = CURRENT_TIMESTAMP(6);
