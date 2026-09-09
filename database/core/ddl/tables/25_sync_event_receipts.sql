-- ============================================================
-- HydroBox DB v5
-- Tabla: sync_event_receipts
-- ============================================================
--
-- Resultado terminal original por event_uuid. `duplicate` no se persiste:
-- una repetición byte-equivalente devuelve este receipt con status duplicate;
-- un hash diferente constituye sync.event_payload_conflict.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `sync_event_receipts` (
    `sync_event_receipt_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `sync_ingest_batch_id` BIGINT UNSIGNED NOT NULL,
    `sync_ingest_event_id` BIGINT UNSIGNED NULL,

    `event_uuid` CHAR(36)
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

    `event_hash` CHAR(64)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `status_key` VARCHAR(16) NOT NULL,
    `error_code` VARCHAR(64) NULL,
    `received_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    CONSTRAINT `sync_event_receipts_pk`
        PRIMARY KEY (`sync_event_receipt_id`),

    CONSTRAINT `sync_event_receipts_uq_event_uuid`
        UNIQUE (`event_uuid`),

    CONSTRAINT `sync_event_receipts_uq_ingest_event`
        UNIQUE (`sync_ingest_event_id`),

    CONSTRAINT `sync_event_receipts_fk_batch_identity`
        FOREIGN KEY (`sync_ingest_batch_id`, `site_key`, `device_key`)
        REFERENCES `sync_ingest_batches`
            (`sync_ingest_batch_id`, `site_key`, `device_key`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `sync_event_receipts_fk_event_identity`
        FOREIGN KEY (
            `sync_ingest_event_id`,
            `sync_ingest_batch_id`,
            `event_uuid`,
            `site_key`,
            `device_key`,
            `event_hash`
        )
        REFERENCES `sync_ingest_events` (
            `sync_ingest_event_id`,
            `sync_ingest_batch_id`,
            `event_uuid`,
            `site_key`,
            `device_key`,
            `event_hash`
        )
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `sync_event_receipts_ck_event_hash`
        CHECK (`event_hash` REGEXP '^[0-9a-f]{64}$'),

    CONSTRAINT `sync_event_receipts_ck_status_lifecycle`
        CHECK (
            (`status_key` = 'accepted'
             AND `sync_ingest_event_id` IS NOT NULL
             AND `error_code` IS NULL)
            OR
            (`status_key` = 'rejected'
             AND `sync_ingest_event_id` IS NULL
             AND `error_code` IN (
                 'sync.unsupported_event',
                 'sync.payload_invalid',
                 'sync.identity_mismatch',
                 'sync.event_payload_conflict',
                 'sync.sequence_conflict',
                 'sync.window_exceeded'
             ))
        ),

    KEY `sync_event_receipts_ix_identity_received`
        (`site_key`, `device_key`, `received_at`),

    KEY `sync_event_receipts_ix_status_received`
        (`status_key`, `received_at`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Receipts terminales originales de ingestión Sync v1.';
