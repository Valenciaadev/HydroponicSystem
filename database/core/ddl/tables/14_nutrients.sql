-- ============================================================
-- HydroBox DB v2
-- Tabla: nutrients
-- ============================================================
--
-- Catálogo de nutrientes utilizados por HydroBox.
--
-- dosing_actuator_id:
--   Actuador lógico encargado de dosificar este nutriente.
--
-- La configuración física del actuador (puerto, GPIO, comando,
-- bus, etc.) NO pertenece a esta tabla y será responsabilidad
-- de la capa Edge.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `nutrients` (
    `nutrient_id` SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `nutrient_key` VARCHAR(50) NOT NULL,
    `name` VARCHAR(100) NOT NULL,

    `dosing_actuator_id` SMALLINT UNSIGNED NOT NULL,

    `description` VARCHAR(255) NULL,

    `display_order` SMALLINT UNSIGNED NOT NULL,

    `is_active` TINYINT UNSIGNED NOT NULL DEFAULT 1,

    `created_at` DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    `updated_at` DATETIME(6) NULL
        DEFAULT NULL
        ON UPDATE CURRENT_TIMESTAMP(6),

    CONSTRAINT `nutrients_pk`
        PRIMARY KEY (`nutrient_id`),

    CONSTRAINT `nutrients_uq_nutrient_key`
        UNIQUE (`nutrient_key`),

    CONSTRAINT `nutrients_uq_name`
        UNIQUE (`name`),

    CONSTRAINT `nutrients_uq_dosing_actuator`
        UNIQUE (`dosing_actuator_id`),

    CONSTRAINT `nutrients_uq_display_order`
        UNIQUE (`display_order`),

    CONSTRAINT `nutrients_uq_nutrient_actuator`
        UNIQUE (`nutrient_id`, `dosing_actuator_id`),

    CONSTRAINT `nutrients_fk_dosing_actuator`
        FOREIGN KEY (`dosing_actuator_id`)
        REFERENCES `actuators` (`actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `nutrients_ck_nutrient_key`
        CHECK (
            CHAR_LENGTH(TRIM(`nutrient_key`)) > 0
        ),

    CONSTRAINT `nutrients_ck_name`
        CHECK (
            CHAR_LENGTH(TRIM(`name`)) > 0
        ),

    CONSTRAINT `nutrients_ck_display_order`
        CHECK (`display_order` > 0),

    CONSTRAINT `nutrients_ck_is_active`
        CHECK (`is_active` IN (0, 1))
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Catálogo de nutrientes utilizados por HydroBox.';
