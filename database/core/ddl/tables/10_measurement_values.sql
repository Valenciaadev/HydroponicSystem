-- ============================================================
-- HydroBox DB v2
-- Tabla: measurement_values
-- ============================================================
--
-- Valores individuales pertenecientes a un evento de captura.
--
-- La ausencia de una fila para un sensor significa que dicho
-- sensor no produjo una lectura válida para ese batch.
--
-- Un valor numérico 0 es una lectura real y, por tanto, debe
-- almacenarse explícitamente como value = 0.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `measurement_values` (
    `measurement_batch_id` BIGINT UNSIGNED NOT NULL,
    `sensor_id` INT UNSIGNED NOT NULL,

    `value` DECIMAL(12,4) NOT NULL,

    CONSTRAINT `measurement_values_pk`
        PRIMARY KEY (`measurement_batch_id`, `sensor_id`),

    CONSTRAINT `measurement_values_fk_batch`
        FOREIGN KEY (`measurement_batch_id`)
        REFERENCES `measurement_batches` (`measurement_batch_id`)
        ON UPDATE RESTRICT
        ON DELETE CASCADE,

    CONSTRAINT `measurement_values_fk_sensor`
        FOREIGN KEY (`sensor_id`)
        REFERENCES `sensors` (`sensor_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    KEY `measurement_values_ix_sensor_batch`
        (`sensor_id`, `measurement_batch_id`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Valores de sensores asociados a eventos de captura.';
