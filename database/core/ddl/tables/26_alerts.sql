-- HydroBox Core v6: incidentes de alerta compartidos.
USE `hydrobox`;

CREATE TABLE `alerts` (
    `alert_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `alert_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `alert_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `severity_key` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `subject_type` VARCHAR(24) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `subject_key` VARCHAR(100) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `dedupe_key` VARCHAR(191) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `active_dedupe_key` VARCHAR(191) CHARACTER SET ascii COLLATE ascii_bin NULL,
    `status_key` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `summary` VARCHAR(160) NOT NULL,
    `detail` VARCHAR(500) NOT NULL,
    `occurrence_count` INT UNSIGNED NOT NULL DEFAULT 1,
    `first_occurred_at` DATETIME(6) NOT NULL,
    `last_occurred_at` DATETIME(6) NOT NULL,
    `last_evaluated_at` DATETIME(6) NOT NULL,
    `acknowledged_at` DATETIME(6) NULL,
    `resolved_at` DATETIME(6) NULL,
    `correlation_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP(6),

    CONSTRAINT `alerts_pk` PRIMARY KEY (`alert_id`),
    CONSTRAINT `alerts_uq_alert_uuid` UNIQUE (`alert_uuid`),
    CONSTRAINT `alerts_uq_active_dedupe` UNIQUE (`active_dedupe_key`),
    CONSTRAINT `alerts_ck_alert_key`
        CHECK (CHAR_LENGTH(TRIM(`alert_key`)) BETWEEN 3 AND 64),
    CONSTRAINT `alerts_ck_severity`
        CHECK (`severity_key` IN ('info', 'warning', 'critical')),
    CONSTRAINT `alerts_ck_subject_type`
        CHECK (`subject_type` IN ('sensor', 'device', 'actuator', 'command', 'dosing', 'automation')),
    CONSTRAINT `alerts_ck_subject_key`
        CHECK (CHAR_LENGTH(TRIM(`subject_key`)) BETWEEN 1 AND 100),
    CONSTRAINT `alerts_ck_dedupe_key`
        CHECK (CHAR_LENGTH(TRIM(`dedupe_key`)) BETWEEN 3 AND 191),
    CONSTRAINT `alerts_ck_summary`
        CHECK (CHAR_LENGTH(TRIM(`summary`)) BETWEEN 1 AND 160),
    CONSTRAINT `alerts_ck_detail`
        CHECK (CHAR_LENGTH(TRIM(`detail`)) BETWEEN 1 AND 500),
    CONSTRAINT `alerts_ck_occurrence_count` CHECK (`occurrence_count` > 0),
    CONSTRAINT `alerts_ck_times`
        CHECK (`last_occurred_at` >= `first_occurred_at`
            AND `last_evaluated_at` >= `first_occurred_at`),
    CONSTRAINT `alerts_ck_lifecycle`
        CHECK (
            (`status_key` = 'open' AND `active_dedupe_key` IS NOT NULL
                AND `active_dedupe_key` = `dedupe_key`
                AND `acknowledged_at` IS NULL AND `resolved_at` IS NULL)
            OR
            (`status_key` = 'acknowledged' AND `active_dedupe_key` IS NOT NULL
                AND `active_dedupe_key` = `dedupe_key`
                AND `acknowledged_at` IS NOT NULL AND `resolved_at` IS NULL)
            OR
            (`status_key` = 'resolved' AND `active_dedupe_key` IS NULL
                AND `resolved_at` IS NOT NULL)
        ),
    CONSTRAINT `alerts_ck_acknowledged_at`
        CHECK (`acknowledged_at` IS NULL OR `acknowledged_at` >= `first_occurred_at`),
    CONSTRAINT `alerts_ck_resolved_at`
        CHECK (`resolved_at` IS NULL OR `resolved_at` >= `first_occurred_at`),

    KEY `alerts_ix_status_activity` (`status_key`, `last_occurred_at`),
    KEY `alerts_ix_subject_activity` (`subject_type`, `subject_key`, `last_occurred_at`),
    KEY `alerts_ix_key_activity` (`alert_key`, `last_occurred_at`)
)
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Incidentes de alerta durables y deduplicados.';
