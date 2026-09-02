-- ============================================================
-- HydroBox DB v2
-- Tabla: crop_cycles
-- ============================================================
--
-- Representa una ejecución concreta de un cultivo.
--
-- Ejemplo:
--   crop: Lechuga
--   ciclo A: enero-marzo
--   ciclo B: agosto-octubre
--
-- Los registros históricos permanecen ligados al ciclo que
-- existía cuando fueron generados.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `crop_cycles` (
    `crop_cycle_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `cycle_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `crop_id` INT UNSIGNED NOT NULL,

    `started_at` DATETIME(6) NULL,
    `ended_at` DATETIME(6) NULL,

    `planned_duration_days` SMALLINT UNSIGNED NULL,

    `is_active` TINYINT(1) UNSIGNED NOT NULL DEFAULT 0,

    -- NULL para ciclos inactivos y 1 para el único ciclo activo.
    -- UNIQUE permite múltiples NULL, pero solamente un valor 1.
    `active_guard` TINYINT(1) UNSIGNED
        GENERATED ALWAYS AS (
            CASE
                WHEN `is_active` = 1 THEN 1
                ELSE NULL
            END
        )
        PERSISTENT,

    `source` VARCHAR(32) NOT NULL DEFAULT 'native',
    `notes` VARCHAR(500) NULL,

    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL DEFAULT NULL,

    CONSTRAINT `crop_cycles_pk`
        PRIMARY KEY (`crop_cycle_id`),

    CONSTRAINT `crop_cycles_uq_cycle_uuid`
        UNIQUE (`cycle_uuid`),

    CONSTRAINT `crop_cycles_uq_cycle_crop`
        UNIQUE (`crop_cycle_id`, `crop_id`),

    CONSTRAINT `crop_cycles_uq_single_active`
        UNIQUE (`active_guard`),

    CONSTRAINT `crop_cycles_fk_crop`
        FOREIGN KEY (`crop_id`)
        REFERENCES `crops` (`crop_id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT `crop_cycles_ck_dates`
        CHECK (
            `started_at` IS NULL
            OR `ended_at` IS NULL
            OR `ended_at` >= `started_at`
        ),

    CONSTRAINT `crop_cycles_ck_planned_duration_days`
        CHECK (
            `planned_duration_days` IS NULL
            OR `planned_duration_days` > 0
        ),

    CONSTRAINT `crop_cycles_ck_is_active`
        CHECK (`is_active` IN (0, 1)),

    KEY `crop_cycles_ix_crop_id`
        (`crop_id`),

    KEY `crop_cycles_ix_started_at`
        (`started_at`),

    KEY `crop_cycles_ix_ended_at`
        (`ended_at`),

    KEY `crop_cycles_ix_active_crop`
        (`is_active`, `crop_id`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Ciclos históricos y actuales de los cultivos de HydroBox.';
