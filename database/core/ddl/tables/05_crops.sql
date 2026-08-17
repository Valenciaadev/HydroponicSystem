-- ============================================================
-- HydroBox DB v2
-- Tabla: crops
-- ============================================================
--
-- Catálogo canónico de cultivos/hortalizas soportados.
--
-- La columna crop_key es el identificador funcional estable
-- que deben utilizar API y aplicaciones. Los clientes no deben
-- depender de valores numéricos específicos de crop_id.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `crops` (
    `crop_id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `crop_key` VARCHAR(50) NOT NULL,
    `name` VARCHAR(80) NOT NULL,
    `description` VARCHAR(255) NULL,

    `default_cycle_days` SMALLINT UNSIGNED NULL,

    `is_active` TINYINT(1) UNSIGNED NOT NULL DEFAULT 1,

    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL DEFAULT NULL,

    CONSTRAINT `crops_pk`
        PRIMARY KEY (`crop_id`),

    CONSTRAINT `crops_uq_crop_key`
        UNIQUE (`crop_key`),

    CONSTRAINT `crops_uq_name`
        UNIQUE (`name`),

    CONSTRAINT `crops_ck_default_cycle_days`
        CHECK (
            `default_cycle_days` IS NULL
            OR `default_cycle_days` > 0
        ),

    CONSTRAINT `crops_ck_is_active`
        CHECK (`is_active` IN (0, 1))
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Catálogo canónico de cultivos soportados por HydroBox.';
