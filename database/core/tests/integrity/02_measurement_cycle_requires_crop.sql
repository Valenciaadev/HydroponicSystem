-- ============================================================
-- HydroBox DB v2
-- Integrity Test: crop cycle requires crop
-- ============================================================
--
-- ESTE TEST DEBE SER RECHAZADO POR MARIADB.
--
-- Crea temporalmente un ciclo válido para Lechuga y después
-- intenta registrar una medición con:
--
--   crop_id       = NULL
--   crop_cycle_id = ciclo válido
--
-- measurement_batches debe impedir esa combinación.
--
-- La transacción nunca debe persistir datos de prueba.
-- ============================================================

USE `hydrobox`;

START TRANSACTION;

INSERT INTO `crop_cycles`
(
    `cycle_uuid`,
    `crop_id`,
    `started_at`,
    `is_active`,
    `source`
)
SELECT
    '00000000-0000-4000-8000-000000000402',
    `crop_id`,
    '2026-08-10 21:05:00.000000',
    0,
    'schema_test'
FROM `crops`
WHERE `crop_key` = 'lettuce';

SET @test_cycle_id = LAST_INSERT_ID();

INSERT INTO `measurement_batches`
(
    `event_uuid`,
    `crop_id`,
    `crop_cycle_id`,
    `source_key`,
    `source_record_key`,
    `captured_at`
)
VALUES
(
    '00000000-0000-4000-8000-000000000403',
    NULL,
    @test_cycle_id,
    'schema_test',
    'cycle-without-crop',
    '2026-08-10 21:05:01.000000'
);

ROLLBACK;
