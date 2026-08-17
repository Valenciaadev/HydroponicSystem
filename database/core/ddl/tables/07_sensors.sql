-- ============================================================
-- HydroBox DB v2
-- Tabla: sensors
-- ============================================================
--
-- Catálogo canónico de sensores/magnitudes lógicas de HydroBox.
--
-- Esta tabla describe QUÉ se mide, no CÓMO está conectado
-- físicamente el dispositivo.
--
-- La configuración de puertos, buses, GPIO, direcciones y
-- protocolos pertenece a la capa Edge/Jetson.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `sensors` (
    `sensor_id` INT UNSIGNED NOT NULL AUTO_INCREMENT,

    `sensor_key` VARCHAR(50) NOT NULL,
    `name` VARCHAR(100) NOT NULL,
    `unit_symbol` VARCHAR(16) NOT NULL,
    `description` VARCHAR(255) NULL,

    `display_order` SMALLINT UNSIGNED NOT NULL,

    `is_active` TINYINT(1) UNSIGNED NOT NULL DEFAULT 1,

    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL DEFAULT NULL,

    CONSTRAINT `sensors_pk`
        PRIMARY KEY (`sensor_id`),

    CONSTRAINT `sensors_uq_sensor_key`
        UNIQUE (`sensor_key`),

    CONSTRAINT `sensors_uq_name`
        UNIQUE (`name`),

    CONSTRAINT `sensors_ck_display_order`
        CHECK (`display_order` > 0),

    CONSTRAINT `sensors_ck_is_active`
        CHECK (`is_active` IN (0, 1))
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Catálogo de sensores y magnitudes lógicas medibles por HydroBox.';
