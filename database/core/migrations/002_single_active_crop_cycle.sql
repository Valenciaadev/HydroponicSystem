-- ============================================================
-- HydroBox DB v2
-- Migración Core 002
-- Un único ciclo de cultivo activo
-- ============================================================
--
-- Aplica sobre una instalación Core versión 1 existente.
--
-- La columna generada active_guard produce:
--
--   NULL -> ciclo inactivo
--   1    -> ciclo activo
--
-- MariaDB permite múltiples NULL en un UNIQUE, pero solamente
-- un valor 1. De esta manera la propia base de datos garantiza
-- que HydroBox tenga como máximo un ciclo activo.
-- ============================================================

USE `hydrobox`;

ALTER TABLE `crop_cycles`
    ADD COLUMN `active_guard` TINYINT(1) UNSIGNED
        GENERATED ALWAYS AS (
            CASE
                WHEN `is_active` = 1 THEN 1
                ELSE NULL
            END
        )
        PERSISTENT
        AFTER `is_active`,

    ADD CONSTRAINT `crop_cycles_uq_single_active`
        UNIQUE (`active_guard`);

INSERT INTO `schema_versions`
(
    `version_number`,
    `version_key`,
    `description`
)
VALUES
(
    2,
    'core-v2-single-active-cycle',
    'Garantiza un único ciclo de cultivo activo en HydroBox.'
);
