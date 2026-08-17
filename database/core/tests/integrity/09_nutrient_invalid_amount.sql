-- ============================================================
-- HydroBox DB v2
-- Integrity Test: invalid nutrient amount
-- ============================================================
--
-- ESTE TEST DEBE SER RECHAZADO POR MARIADB.
--
-- nutrient_applications exige:
--   amount_ml > 0
--
-- Este test intenta registrar deliberadamente:
--   amount_ml = 0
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
    '00000000-0000-4000-8000-000000000603',
    @flora_grow_nutrient_id,
    @flora_grow_actuator_id,
    NULL,
    NULL,
    0.000,
    '2026-08-10 21:40:00.000000',
    'Invalid amount integrity test'
);

ROLLBACK;
