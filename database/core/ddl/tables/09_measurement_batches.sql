-- ============================================================
-- HydroBox DB v2
-- Tabla: measurement_batches
-- ============================================================
--
-- Representa un evento de captura de telemetría.
--
-- Un batch agrupa las diferentes magnitudes capturadas en el
-- mismo evento físico.
--
-- event_uuid:
--   Identificador estable utilizado para idempotencia y
--   sincronización offline.
--
-- captured_at:
--   Momento en el que ocurrió físicamente la captura.
--
-- ingested_at:
--   Momento en el que esta base recibió el evento.
--
-- crop_id puede existir sin crop_cycle_id para preservar
-- mediciones legacy cuyo cultivo sí es conocido pero cuyo ciclo
-- histórico no puede determinarse con certeza.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `measurement_batches` (
    `measurement_batch_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `event_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `crop_id` INT UNSIGNED NULL,
    `crop_cycle_id` BIGINT UNSIGNED NULL,

    `source_key` VARCHAR(32) NOT NULL,
    `source_record_key` VARCHAR(100) NULL,

    `captured_at` DATETIME(6) NOT NULL,
    `ingested_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    CONSTRAINT `measurement_batches_pk`
        PRIMARY KEY (`measurement_batch_id`),

    CONSTRAINT `measurement_batches_uq_event_uuid`
        UNIQUE (`event_uuid`),

    CONSTRAINT `measurement_batches_uq_source_record`
        UNIQUE (`source_key`, `source_record_key`),

    CONSTRAINT `measurement_batches_fk_crop`
        FOREIGN KEY (`crop_id`)
        REFERENCES `crops` (`crop_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `measurement_batches_fk_crop_cycle`
        FOREIGN KEY (`crop_cycle_id`, `crop_id`)
        REFERENCES `crop_cycles` (`crop_cycle_id`, `crop_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `measurement_batches_ck_cycle_requires_crop`
        CHECK (
            `crop_cycle_id` IS NULL
            OR `crop_id` IS NOT NULL
        ),

    CONSTRAINT `measurement_batches_ck_source_key`
        CHECK (CHAR_LENGTH(TRIM(`source_key`)) > 0),

    KEY `measurement_batches_ix_captured_at`
        (`captured_at`),

    KEY `measurement_batches_ix_crop_captured`
        (`crop_id`, `captured_at`),

    KEY `measurement_batches_ix_cycle_captured`
        (`crop_cycle_id`, `captured_at`),

    KEY `measurement_batches_ix_source_captured`
        (`source_key`, `captured_at`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Eventos de captura de telemetría de HydroBox.';
