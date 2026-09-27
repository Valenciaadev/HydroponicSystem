-- ============================================================
-- HydroBox DB v2
-- Tabla: actuators
-- ============================================================
--
-- Catálogo lógico de actuadores controlables por HydroBox.
--
-- Esta tabla NO almacena detalles físicos como puerto, bus,
-- dirección, GPIO o comando serial. Esa configuración pertenece
-- a la capa Edge/hardware.
--
-- safe_state:
--   Estado lógico al que debe tender el actuador ante una
--   condición segura o de apagado.
--
--   0 = apagado
--   1 = encendido
-- ============================================================

USE `hydrobox`;

CREATE TABLE `actuators` (
    `actuator_id` SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `actuator_key` VARCHAR(50) NOT NULL,
    `name` VARCHAR(100) NOT NULL,
    `actuator_type` VARCHAR(32) NOT NULL,

    `safe_state` TINYINT UNSIGNED NOT NULL DEFAULT 0,

    `display_order` SMALLINT UNSIGNED NOT NULL,

    `is_active` TINYINT UNSIGNED NOT NULL DEFAULT 1,

    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    `updated_at` DATETIME(6) NULL
        DEFAULT NULL
        ON UPDATE CURRENT_TIMESTAMP(6),

    CONSTRAINT `actuators_pk`
        PRIMARY KEY (`actuator_id`),

    CONSTRAINT `actuators_uq_actuator_key`
        UNIQUE (`actuator_key`),

    CONSTRAINT `actuators_uq_name`
        UNIQUE (`name`),

    CONSTRAINT `actuators_uq_display_order`
        UNIQUE (`display_order`),

    CONSTRAINT `actuators_uq_id_type`
        UNIQUE (`actuator_id`, `actuator_type`),

    CONSTRAINT `actuators_ck_safe_state`
        CHECK (`safe_state` IN (0, 1)),

    CONSTRAINT `actuators_ck_display_order`
        CHECK (`display_order` > 0),

    CONSTRAINT `actuators_ck_is_active`
        CHECK (`is_active` IN (0, 1)),

    CONSTRAINT `actuators_ck_actuator_key`
        CHECK (CHAR_LENGTH(TRIM(`actuator_key`)) > 0),

    CONSTRAINT `actuators_ck_name`
        CHECK (CHAR_LENGTH(TRIM(`name`)) > 0),

    CONSTRAINT `actuators_ck_actuator_type`
        CHECK (CHAR_LENGTH(TRIM(`actuator_type`)) > 0)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Catálogo lógico de actuadores controlables por HydroBox.';
