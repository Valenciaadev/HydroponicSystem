-- ============================================================
-- HydroBox DB v2
-- Catálogo: sensors
-- ============================================================
--
-- Los identificadores numéricos no forman parte del contrato.
-- Las aplicaciones deberán utilizar sensor_key.
-- ============================================================

USE `hydrobox`;

INSERT INTO `sensors`
(
    `sensor_key`,
    `name`,
    `unit_symbol`,
    `description`,
    `display_order`
)
VALUES
(
    'ph',
    'pH del agua',
    'pH',
    'Nivel de pH medido en la solución nutritiva.',
    1
),
(
    'water_temperature',
    'Temperatura del agua',
    '°C',
    'Temperatura de la solución nutritiva.',
    2
),
(
    'orp',
    'Potencial ORP',
    'mV',
    'Potencial de oxidación-reducción de la solución nutritiva.',
    3
),
(
    'water_level',
    'Nivel del agua',
    'cm',
    'Nivel de agua medido en el depósito del sistema.',
    4
),
(
    'air_temperature',
    'Temperatura del aire',
    '°C',
    'Temperatura ambiental del área de cultivo.',
    5
),
(
    'air_humidity',
    'Humedad del aire',
    '%',
    'Humedad relativa ambiental del área de cultivo.',
    6
)
ON DUPLICATE KEY UPDATE
    `name` = VALUES(`name`),
    `unit_symbol` = VALUES(`unit_symbol`),
    `description` = VALUES(`description`),
    `display_order` = VALUES(`display_order`);
