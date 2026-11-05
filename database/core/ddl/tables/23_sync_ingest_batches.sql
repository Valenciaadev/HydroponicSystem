-- ============================================================
-- HydroBox DB v5
-- Tabla: sync_ingest_batches
-- ============================================================
--
-- Identidad durable de cada batch HTTPS Edge -> Core. El UUID y el hash
-- permiten responder retries idénticos y rechazar reutilización conflictiva
-- de la Idempotency-Key sin reproyectar eventos.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `sync_ingest_batches` (
    `sync_ingest_batch_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `batch_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `site_key` VARCHAR(64)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `device_key` VARCHAR(64)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `payload_version` SMALLINT UNSIGNED NOT NULL,
    `event_count` SMALLINT UNSIGNED NOT NULL,

    `request_hash` CHAR(64)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `received_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    CONSTRAINT `sync_ingest_batches_pk`
        PRIMARY KEY (`sync_ingest_batch_id`),

    CONSTRAINT `sync_ingest_batches_uq_batch_uuid`
        UNIQUE (`batch_uuid`),

    CONSTRAINT `sync_ingest_batches_uq_identity`
        UNIQUE (`sync_ingest_batch_id`, `site_key`, `device_key`),

    CONSTRAINT `sync_ingest_batches_ck_site_key`
        CHECK (CHAR_LENGTH(TRIM(`site_key`)) BETWEEN 3 AND 64),

    CONSTRAINT `sync_ingest_batches_ck_device_key`
        CHECK (CHAR_LENGTH(TRIM(`device_key`)) BETWEEN 3 AND 64),

    CONSTRAINT `sync_ingest_batches_ck_payload_version`
        CHECK (`payload_version` IN (1, 2)),

    CONSTRAINT `sync_ingest_batches_ck_event_count`
        CHECK (`event_count` BETWEEN 1 AND 100),

    CONSTRAINT `sync_ingest_batches_ck_request_hash`
        CHECK (`request_hash` REGEXP '^[0-9a-f]{64}$'),

    KEY `sync_ingest_batches_ix_identity_received`
        (`site_key`, `device_key`, `received_at`),

    KEY `sync_ingest_batches_ix_received_at`
        (`received_at`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Batches idempotentes recibidos desde dispositivos Edge.';
