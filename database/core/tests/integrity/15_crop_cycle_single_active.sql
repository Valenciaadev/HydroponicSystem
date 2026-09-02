-- ============================================================
-- HydroBox DB v2
-- Integridad 15
-- Solo puede existir un crop_cycle activo
-- ============================================================
--
-- Resultado esperado:
--   ERROR 1062
--   crop_cycles_uq_single_active
--
-- El segundo INSERT activo debe ser rechazado por MariaDB.
-- ============================================================

USE `hydrobox`;

START TRANSACTION;

INSERT INTO `crop_cycles`
(
    `cycle_uuid`,
    `crop_id`,
    `started_at`,
    `planned_duration_days`,
    `is_active`,
    `source`
)
SELECT
    '00000000-0000-4000-8000-000000000415',
    `crop_id`,
    '2026-09-02 09:00:00.000000',
    `default_cycle_days`,
    1,
    'schema_test'
FROM `crops`
WHERE `crop_key` = 'lettuce';

INSERT INTO `crop_cycles`
(
    `cycle_uuid`,
    `crop_id`,
    `started_at`,
    `planned_duration_days`,
    `is_active`,
    `source`
)
SELECT
    '00000000-0000-4000-8000-000000000416',
    `crop_id`,
    '2026-09-02 09:01:00.000000',
    `default_cycle_days`,
    1,
    'schema_test'
FROM `crops`
WHERE `crop_key` = 'spinach';

ROLLBACK;
