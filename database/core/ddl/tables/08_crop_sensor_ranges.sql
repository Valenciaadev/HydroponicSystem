-- ============================================================
-- HydroBox DB v2
-- Tabla: crop_sensor_ranges
-- ============================================================
--
-- Define los rangos predeterminados aceptables de cada sensor
-- para cada cultivo.
--
-- La ausencia de una fila significa que no existe un rango
-- configurado para esa combinación.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `crop_sensor_ranges` (
    `crop_id` INT UNSIGNED NOT NULL,
    `sensor_id` INT UNSIGNED NOT NULL,

    `min_value` DECIMAL(12,4) NOT NULL,
    `max_value` DECIMAL(12,4) NOT NULL,

    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL DEFAULT NULL,

    CONSTRAINT `crop_sensor_ranges_pk`
        PRIMARY KEY (`crop_id`, `sensor_id`),

    CONSTRAINT `crop_sensor_ranges_fk_crop`
        FOREIGN KEY (`crop_id`)
        REFERENCES `crops` (`crop_id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT `crop_sensor_ranges_fk_sensor`
        FOREIGN KEY (`sensor_id`)
        REFERENCES `sensors` (`sensor_id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT `crop_sensor_ranges_ck_values`
        CHECK (`min_value` <= `max_value`),

    KEY `crop_sensor_ranges_ix_sensor_id`
        (`sensor_id`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Rangos predeterminados por cultivo y sensor.';
