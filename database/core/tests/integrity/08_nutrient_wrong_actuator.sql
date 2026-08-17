-- ============================================================
-- HydroBox DB v2
-- Integrity Test: nutrient with wrong dosing actuator
-- ============================================================
--
-- ESTE TEST DEBE SER RECHAZADO POR MARIADB.
--
-- Flora Grow está asociado exclusivamente a:
--   flora_grow_pump
--
-- Este test intenta registrar Flora Grow utilizando:
--   flora_micro_pump
--
-- La FK compuesta nutrient_id + actuator_id debe impedirlo.
-- ============================================================

USE `hydrobox`;

START TRANSACTION;

SET @flora_grow_nutrient_id = (
    SELECT `nutrient_id`
    FROM `nutrients`
    WHERE `nutrient_key` = 'flora_grow'
    LIMIT 1
);

SET @flora_micro_actuator_id = (
    SELECT `actuator_id`
    FROM `actuators`
    WHERE `actuator_key` = 'flora_micro_pump'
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
    '00000000-0000-4000-8000-000000000602',
    @flora_grow_nutrient_id,
    @flora_micro_actuator_id,
    NULL,
    NULL,
    12.500,
    '2026-08-10 21:35:00.000000',
    'Invalid actuator integrity test'
);

ROLLBACK;
