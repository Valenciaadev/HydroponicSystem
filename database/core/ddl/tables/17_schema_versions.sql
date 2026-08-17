-- ============================================================
-- HydroBox DB v2
-- Tabla: schema_versions
-- ============================================================
--
-- Registro histórico de versiones aplicadas al esquema Core
-- de HydroBox.
--
-- version_number:
--   Número entero y monotónico de versión del esquema.
--
-- version_key:
--   Identificador legible de la versión.
--
-- Cada cambio estructural futuro que constituya una nueva
-- versión deberá insertar una nueva fila, sin modificar el
-- historial anterior.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `schema_versions` (
    `version_number` INT UNSIGNED NOT NULL,

    `version_key` VARCHAR(32) NOT NULL,

    `description` VARCHAR(255) NULL,

    `applied_at` DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    CONSTRAINT `schema_versions_pk`
        PRIMARY KEY (`version_number`),

    CONSTRAINT `schema_versions_uq_version_key`
        UNIQUE (`version_key`),

    CONSTRAINT `schema_versions_ck_version_number`
        CHECK (`version_number` > 0),

    CONSTRAINT `schema_versions_ck_version_key`
        CHECK (
            CHAR_LENGTH(TRIM(`version_key`)) > 0
        )
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Historial de versiones aplicadas al esquema Core de HydroBox.';
