-- ============================================================
-- HydroBox DB v5
-- Tabla: sync_ingest_events
-- ============================================================
--
-- Event log inmutable de eventos Sync v1 aceptados. La proyección de dominio
-- y este registro se comprometen en la misma transacción de ingestión.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `sync_ingest_events` (
    `sync_ingest_event_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `sync_ingest_batch_id` BIGINT UNSIGNED NOT NULL,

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

    `source_sequence` BIGINT UNSIGNED NOT NULL,
    `event_type` VARCHAR(64) NOT NULL,
    `payload_version` SMALLINT UNSIGNED NOT NULL,
    `occurred_at` DATETIME(6) NOT NULL,
    `aggregate_type` VARCHAR(32) NOT NULL,

    `aggregate_key` VARCHAR(100)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `correlation_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NULL,

    `causation_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NULL,

    `event_payload` LONGTEXT NOT NULL,

    `event_hash` CHAR(64)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `received_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    CONSTRAINT `sync_ingest_events_pk`
        PRIMARY KEY (`sync_ingest_event_id`),

    CONSTRAINT `sync_ingest_events_uq_event_uuid`
        UNIQUE (`event_uuid`),

    CONSTRAINT `sync_ingest_events_uq_source_sequence`
        UNIQUE (`site_key`, `device_key`, `source_sequence`),

    CONSTRAINT `sync_ingest_events_uq_receipt_identity`
        UNIQUE (
            `sync_ingest_event_id`,
            `sync_ingest_batch_id`,
            `event_uuid`,
            `site_key`,
            `device_key`,
            `event_hash`
        ),

    CONSTRAINT `sync_ingest_events_fk_batch_identity`
        FOREIGN KEY (`sync_ingest_batch_id`, `site_key`, `device_key`)
        REFERENCES `sync_ingest_batches`
            (`sync_ingest_batch_id`, `site_key`, `device_key`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `sync_ingest_events_ck_source_sequence`
        CHECK (
            `source_sequence` > 0
            AND `source_sequence` <= 9223372036854775807
        ),

    CONSTRAINT `sync_ingest_events_ck_payload_version`
        CHECK (
            `payload_version` = 1
            OR (`payload_version` = 2 AND `event_type` = 'automation.occurrence_omitted')
        ),

    CONSTRAINT `sync_ingest_events_ck_event_type_aggregate`
        CHECK (
            (`event_type` = 'telemetry.measurement_captured'
             AND `aggregate_type` = 'measurement')
            OR (`event_type` IN (
                    'command.received',
                    'command.accepted',
                    'command.completed',
                    'command.failed',
                    'command.rejected'
                ) AND `aggregate_type` = 'command')
            OR (`event_type` = 'actuator.state_reported'
                AND `aggregate_type` = 'actuator')
            OR (`event_type` = 'dosing_request.received'
                AND `aggregate_type` = 'dosing_request')
            OR (`event_type` = 'nutrient.applied'
                AND `aggregate_type` = 'nutrient_application')
            OR (`event_type` = 'device.health_reported'
                AND `aggregate_type` = 'device')
            OR (`event_type` = 'automation.occurrence_omitted'
                AND `aggregate_type` = 'automation_execution')
        ),

    CONSTRAINT `sync_ingest_events_ck_aggregate_key`
        CHECK (CHAR_LENGTH(TRIM(`aggregate_key`)) BETWEEN 1 AND 100),

    CONSTRAINT `sync_ingest_events_ck_event_payload_json`
        CHECK (JSON_VALID(`event_payload`)),

    CONSTRAINT `sync_ingest_events_ck_event_hash`
        CHECK (`event_hash` REGEXP '^[0-9a-f]{64}$'),

    KEY `sync_ingest_events_ix_batch`
        (`sync_ingest_batch_id`, `sync_ingest_event_id`),

    KEY `sync_ingest_events_ix_aggregate`
        (`aggregate_type`, `aggregate_key`, `occurred_at`),

    KEY `sync_ingest_events_ix_type_occurred`
        (`event_type`, `occurred_at`),

    KEY `sync_ingest_events_ix_received_at`
        (`received_at`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Event log durable de eventos Sync v1 aceptados.';
