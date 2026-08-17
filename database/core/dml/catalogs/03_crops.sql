-- ============================================================
-- HydroBox DB v2
-- Catálogo: crops
-- ============================================================
--
-- No se establecen todavía duraciones predeterminadas.
-- Las bases legacy no contienen una fuente autoritativa para
-- esos valores y los datos hardcodeados de clientes antiguos
-- no deben convertirse automáticamente en datos oficiales.
-- ============================================================

USE `hydrobox`;

INSERT INTO `crops`
(
    `crop_key`,
    `name`,
    `default_cycle_days`
)
VALUES
(
    'lettuce',
    'Lechuga',
    NULL
),
(
    'spinach',
    'Espinaca',
    NULL
),
(
    'chard',
    'Acelga',
    NULL
),
(
    'arugula',
    'Rúcula',
    NULL
),
(
    'basil',
    'Albahaca',
    NULL
),
(
    'mustard',
    'Mostaza',
    NULL
)
ON DUPLICATE KEY UPDATE
    `name` = VALUES(`name`);
