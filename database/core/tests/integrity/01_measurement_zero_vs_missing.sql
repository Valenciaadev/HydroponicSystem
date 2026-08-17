-- ============================================================
-- HydroBox DB v2
-- Integrity Test: zero value vs missing sensor
-- ============================================================
--
-- Verifica que:
--   1. Un valor real 0.0000 pueda almacenarse.
--   2. Un sensor no recibido permanezca ausente.
--   3. El ROLLBACK elimine completamente la prueba.
-- ============================================================

USE `hydrobox`;

START TRANSACTION;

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
    '00000000-0000-4000-8000-000000000401',
    NULL,
    NULL,
    'schema_test',
    'zero-vs-missing',
    '2026-08-10 21:00:00.000000'
);

SET @test_batch_id = LAST_INSERT_ID();

INSERT INTO `measurement_values`
(
    `measurement_batch_id`,
    `sensor_id`,
    `value`
)
SELECT
    @test_batch_id,
    `sensor_id`,
    0.0000
FROM `sensors`
WHERE `sensor_key` = 'ph';

SELECT
    CASE
        WHEN
            (
                SELECT COUNT(*)
                FROM `measurement_values`
                WHERE `measurement_batch_id` = @test_batch_id
            ) = 1

            AND EXISTS
            (
                SELECT 1
                FROM `measurement_values` mv
                INNER JOIN `sensors` s
                    ON s.`sensor_id` = mv.`sensor_id`
                WHERE mv.`measurement_batch_id` = @test_batch_id
                  AND s.`sensor_key` = 'ph'
                  AND mv.`value` = 0.0000
            )

            AND NOT EXISTS
            (
                SELECT 1
                FROM `measurement_values` mv
                INNER JOIN `sensors` s
                    ON s.`sensor_id` = mv.`sensor_id`
                WHERE mv.`measurement_batch_id` = @test_batch_id
                  AND s.`sensor_key` = 'orp'
            )

        THEN 'PASS'
        ELSE 'FAIL'
    END AS `zero_vs_missing_test`;

ROLLBACK;

SELECT
    CASE
        WHEN
            NOT EXISTS
            (
                SELECT 1
                FROM `measurement_batches`
                WHERE `event_uuid` =
                    '00000000-0000-4000-8000-000000000401'
            )

            AND NOT EXISTS
            (
                SELECT 1
                FROM `measurement_values`
                WHERE `measurement_batch_id` = @test_batch_id
            )

        THEN 'PASS'
        ELSE 'FAIL'
    END AS `rollback_test`;
