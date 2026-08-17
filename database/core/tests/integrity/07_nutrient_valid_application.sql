-- ============================================================
-- HydroBox DB v2
-- Integrity Test: valid nutrient application
-- ============================================================
--
-- Verifica que:
--   1. Flora Grow pueda aplicarse usando flora_grow_pump.
--   2. amount_ml preserve correctamente 12.500 ml.
--   3. crop_cycle_id y requested_by_user_id puedan ser NULL.
--   4. El ROLLBACK elimine completamente la aplicación.
-- ============================================================

USE `hydrobox`;

START TRANSACTION;

SET @flora_grow_nutrient_id = (
    SELECT `nutrient_id`
    FROM `nutrients`
    WHERE `nutrient_key` = 'flora_grow'
    LIMIT 1
);

SET @flora_grow_actuator_id = (
    SELECT `actuator_id`
    FROM `actuators`
    WHERE `actuator_key` = 'flora_grow_pump'
    LIMIT 1
);

INSERT INTO `nutrient_applications`
(
    `application_uuid`,
    `nutrient_id`,
    `actuator_id`,
    `crop_cycle_id`,
    `requested_by_user_id`,
    `amount_ml`,
    `applied_at`,
    `notes`
)
VALUES
(
    '00000000-0000-4000-8000-000000000601',
    @flora_grow_nutrient_id,
    @flora_grow_actuator_id,
    NULL,
    NULL,
    12.500,
    '2026-08-10 21:30:00.000000',
    'Integrity test'
);

SET @test_application_id = LAST_INSERT_ID();

SELECT
    CASE
        WHEN EXISTS
        (
            SELECT 1
            FROM `nutrient_applications` na
            INNER JOIN `nutrients` n
                ON n.`nutrient_id` = na.`nutrient_id`
            INNER JOIN `actuators` a
                ON a.`actuator_id` = na.`actuator_id`
            WHERE na.`nutrient_application_id` = @test_application_id
              AND na.`application_uuid` =
                    '00000000-0000-4000-8000-000000000601'
              AND n.`nutrient_key` = 'flora_grow'
              AND a.`actuator_key` = 'flora_grow_pump'
              AND na.`amount_ml` = 12.500
              AND na.`crop_cycle_id` IS NULL
              AND na.`requested_by_user_id` IS NULL
        )
        THEN 'PASS'
        ELSE 'FAIL'
    END AS `valid_nutrient_application_test`;

ROLLBACK;

SELECT
    CASE
        WHEN NOT EXISTS
        (
            SELECT 1
            FROM `nutrient_applications`
            WHERE `application_uuid` =
                '00000000-0000-4000-8000-000000000601'
        )
        THEN 'PASS'
        ELSE 'FAIL'
    END AS `rollback_test`;
