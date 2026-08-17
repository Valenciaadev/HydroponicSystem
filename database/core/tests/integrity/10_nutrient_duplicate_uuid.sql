-- ============================================================
-- HydroBox DB v2
-- Integrity Test: duplicate nutrient application UUID
-- ============================================================
--
-- ESTE TEST DEBE SER RECHAZADO POR MARIADB.
--
-- application_uuid debe ser único.
--
-- El primer INSERT es válido.
-- El segundo reutiliza deliberadamente el mismo UUID.
--
-- Se espera ERROR 1062 por clave única duplicada.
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
    '00000000-0000-4000-8000-000000000604',
    @flora_grow_nutrient_id,
    @flora_grow_actuator_id,
    NULL,
    NULL,
    10.000,
    '2026-08-10 21:45:00.000000',
    'First UUID integrity test record'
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
    '00000000-0000-4000-8000-000000000604',
    @flora_grow_nutrient_id,
    @flora_grow_actuator_id,
    NULL,
    NULL,
    15.000,
    '2026-08-10 21:45:01.000000',
    'Duplicate UUID integrity test record'
);

ROLLBACK;
