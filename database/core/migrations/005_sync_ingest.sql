-- HydroBox DB v5 - Migration 005: durable Sync v1 ingest
-- Applies to an existing Core schema version 4.

USE `hydrobox`;

ALTER TABLE `actuator_commands`
    ADD CONSTRAINT `actuator_commands_uq_id_uuid_actuator`
        UNIQUE (`actuator_command_id`, `command_uuid`, `actuator_id`);

ALTER TABLE `dosing_requests`
    DROP CONSTRAINT `dosing_requests_ck_correlation_pair`,
    DROP CONSTRAINT `dosing_requests_ck_status_lifecycle`,
    ADD COLUMN `command_uuid` CHAR(36)
        CHARACTER SET ascii COLLATE ascii_bin NULL
        AFTER `status_key`,
    ADD CONSTRAINT `dosing_requests_uq_command_uuid`
        UNIQUE (`command_uuid`),
    ADD CONSTRAINT `dosing_requests_fk_command_identity`
        FOREIGN KEY (`actuator_command_id`, `command_uuid`, `actuator_id`)
        REFERENCES `actuator_commands`
            (`actuator_command_id`, `command_uuid`, `actuator_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    ADD CONSTRAINT `dosing_requests_ck_correlation_pair`
        CHECK (
            (`actuator_command_id` IS NULL AND `command_uuid` IS NULL
             AND `correlated_at` IS NULL)
            OR (`command_uuid` IS NOT NULL AND `correlated_at` IS NOT NULL)
        ),
    ADD CONSTRAINT `dosing_requests_ck_status_lifecycle`
        CHECK (
            (`status_key` = 'pending' AND `actuator_command_id` IS NULL
             AND `command_uuid` IS NULL
             AND `nutrient_application_id` IS NULL AND `completed_at` IS NULL
             AND `failed_at` IS NULL AND `error_message` IS NULL)
            OR
            (`status_key` = 'command_created' AND `command_uuid` IS NOT NULL
             AND `nutrient_application_id` IS NULL AND `completed_at` IS NULL
             AND `failed_at` IS NULL AND `error_message` IS NULL)
            OR
            (`status_key` = 'completed' AND `command_uuid` IS NOT NULL
             AND `nutrient_application_id` IS NOT NULL
             AND `completed_at` IS NOT NULL AND `failed_at` IS NULL
             AND `error_message` IS NULL)
            OR
            (`status_key` = 'failed' AND `nutrient_application_id` IS NULL
             AND `completed_at` IS NULL AND `failed_at` IS NOT NULL
             AND CHAR_LENGTH(TRIM(`error_message`)) > 0)
            OR
            (`status_key` = 'expired' AND `actuator_command_id` IS NULL
             AND `command_uuid` IS NULL
             AND `nutrient_application_id` IS NULL AND `completed_at` IS NULL
             AND `failed_at` IS NULL AND `error_message` IS NULL)
        );

CREATE TABLE `sync_ingest_batches` (
    `sync_ingest_batch_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `batch_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `site_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `device_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `payload_version` SMALLINT UNSIGNED NOT NULL,
    `event_count` SMALLINT UNSIGNED NOT NULL,
    `request_hash` CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `received_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT `sync_ingest_batches_pk` PRIMARY KEY (`sync_ingest_batch_id`),
    CONSTRAINT `sync_ingest_batches_uq_batch_uuid` UNIQUE (`batch_uuid`),
    CONSTRAINT `sync_ingest_batches_uq_identity`
        UNIQUE (`sync_ingest_batch_id`, `site_key`, `device_key`),
    CONSTRAINT `sync_ingest_batches_ck_site_key`
        CHECK (CHAR_LENGTH(TRIM(`site_key`)) BETWEEN 3 AND 64),
    CONSTRAINT `sync_ingest_batches_ck_device_key`
        CHECK (CHAR_LENGTH(TRIM(`device_key`)) BETWEEN 3 AND 64),
    CONSTRAINT `sync_ingest_batches_ck_payload_version`
        CHECK (`payload_version` = 1),
    CONSTRAINT `sync_ingest_batches_ck_event_count`
        CHECK (`event_count` BETWEEN 1 AND 100),
    CONSTRAINT `sync_ingest_batches_ck_request_hash`
        CHECK (`request_hash` REGEXP '^[0-9a-f]{64}$'),
    KEY `sync_ingest_batches_ix_identity_received`
        (`site_key`, `device_key`, `received_at`),
    KEY `sync_ingest_batches_ix_received_at` (`received_at`)
)
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Batches idempotentes recibidos desde dispositivos Edge.';

CREATE TABLE `sync_ingest_events` (
    `sync_ingest_event_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `sync_ingest_batch_id` BIGINT UNSIGNED NOT NULL,
    `event_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `site_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `device_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `source_sequence` BIGINT UNSIGNED NOT NULL,
    `event_type` VARCHAR(64) NOT NULL,
    `payload_version` SMALLINT UNSIGNED NOT NULL,
    `occurred_at` DATETIME(6) NOT NULL,
    `aggregate_type` VARCHAR(32) NOT NULL,
    `aggregate_key` VARCHAR(100) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `correlation_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL,
    `causation_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL,
    `event_payload` LONGTEXT NOT NULL,
    `event_hash` CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `received_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT `sync_ingest_events_pk` PRIMARY KEY (`sync_ingest_event_id`),
    CONSTRAINT `sync_ingest_events_uq_event_uuid` UNIQUE (`event_uuid`),
    CONSTRAINT `sync_ingest_events_uq_source_sequence`
        UNIQUE (`site_key`, `device_key`, `source_sequence`),
    CONSTRAINT `sync_ingest_events_uq_receipt_identity`
        UNIQUE (`sync_ingest_event_id`, `sync_ingest_batch_id`, `event_uuid`,
                `site_key`, `device_key`, `event_hash`),
    CONSTRAINT `sync_ingest_events_fk_batch_identity`
        FOREIGN KEY (`sync_ingest_batch_id`, `site_key`, `device_key`)
        REFERENCES `sync_ingest_batches`
            (`sync_ingest_batch_id`, `site_key`, `device_key`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `sync_ingest_events_ck_source_sequence`
        CHECK (`source_sequence` > 0
            AND `source_sequence` <= 9223372036854775807),
    CONSTRAINT `sync_ingest_events_ck_payload_version`
        CHECK (`payload_version` = 1),
    CONSTRAINT `sync_ingest_events_ck_event_type_aggregate`
        CHECK (
            (`event_type` = 'telemetry.measurement_captured'
             AND `aggregate_type` = 'measurement')
            OR (`event_type` IN (
                    'command.received', 'command.accepted',
                    'command.completed', 'command.failed'
                ) AND `aggregate_type` = 'command')
            OR (`event_type` = 'actuator.state_reported'
                AND `aggregate_type` = 'actuator')
            OR (`event_type` = 'dosing_request.received'
                AND `aggregate_type` = 'dosing_request')
            OR (`event_type` = 'nutrient.applied'
                AND `aggregate_type` = 'nutrient_application')
            OR (`event_type` = 'device.health_reported'
                AND `aggregate_type` = 'device')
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
    KEY `sync_ingest_events_ix_received_at` (`received_at`)
)
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Event log durable de eventos Sync v1 aceptados.';

CREATE TABLE `sync_event_receipts` (
    `sync_event_receipt_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `sync_ingest_batch_id` BIGINT UNSIGNED NOT NULL,
    `sync_ingest_event_id` BIGINT UNSIGNED NULL,
    `event_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `site_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `device_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `event_hash` CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `status_key` VARCHAR(16) NOT NULL,
    `error_code` VARCHAR(64) NULL,
    `received_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT `sync_event_receipts_pk` PRIMARY KEY (`sync_event_receipt_id`),
    CONSTRAINT `sync_event_receipts_uq_event_uuid` UNIQUE (`event_uuid`),
    CONSTRAINT `sync_event_receipts_uq_ingest_event`
        UNIQUE (`sync_ingest_event_id`),
    CONSTRAINT `sync_event_receipts_fk_batch_identity`
        FOREIGN KEY (`sync_ingest_batch_id`, `site_key`, `device_key`)
        REFERENCES `sync_ingest_batches`
            (`sync_ingest_batch_id`, `site_key`, `device_key`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `sync_event_receipts_fk_event_identity`
        FOREIGN KEY (`sync_ingest_event_id`, `sync_ingest_batch_id`,
                     `event_uuid`, `site_key`, `device_key`, `event_hash`)
        REFERENCES `sync_ingest_events`
            (`sync_ingest_event_id`, `sync_ingest_batch_id`, `event_uuid`,
             `site_key`, `device_key`, `event_hash`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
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
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Receipts terminales originales de ingestión Sync v1.';

DELIMITER $$

CREATE TRIGGER `sync_event_receipts_bu_immutable`
BEFORE UPDATE ON `sync_event_receipts`
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MYSQL_ERRNO = 1644,
            MESSAGE_TEXT = 'sync_event_receipts are immutable';
END$$

DELIMITER ;

INSERT INTO `schema_versions`
    (`version_number`, `version_key`, `description`)
VALUES
    (5, 'core-v5-sync-ingest',
     'Agrega batches, event log y receipts durables para Sync v1.');
