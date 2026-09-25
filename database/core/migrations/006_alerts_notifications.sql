-- HydroBox Core v5 -> v6: alertas y notificaciones.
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
    CONSTRAINT `alerts_ck_alert_key` CHECK (CHAR_LENGTH(TRIM(`alert_key`)) BETWEEN 3 AND 64),
    CONSTRAINT `alerts_ck_severity` CHECK (`severity_key` IN ('info', 'warning', 'critical')),
    CONSTRAINT `alerts_ck_subject_type` CHECK (`subject_type` IN ('sensor', 'device', 'actuator', 'command', 'dosing', 'automation')),
    CONSTRAINT `alerts_ck_subject_key` CHECK (CHAR_LENGTH(TRIM(`subject_key`)) BETWEEN 1 AND 100),
    CONSTRAINT `alerts_ck_dedupe_key` CHECK (CHAR_LENGTH(TRIM(`dedupe_key`)) BETWEEN 3 AND 191),
    CONSTRAINT `alerts_ck_summary` CHECK (CHAR_LENGTH(TRIM(`summary`)) BETWEEN 1 AND 160),
    CONSTRAINT `alerts_ck_detail` CHECK (CHAR_LENGTH(TRIM(`detail`)) BETWEEN 1 AND 500),
    CONSTRAINT `alerts_ck_occurrence_count` CHECK (`occurrence_count` > 0),
    CONSTRAINT `alerts_ck_times` CHECK (`last_occurred_at` >= `first_occurred_at` AND `last_evaluated_at` >= `first_occurred_at`),
    CONSTRAINT `alerts_ck_lifecycle` CHECK (
        (`status_key` = 'open' AND `active_dedupe_key` IS NOT NULL AND `active_dedupe_key` = `dedupe_key` AND `acknowledged_at` IS NULL AND `resolved_at` IS NULL)
        OR (`status_key` = 'acknowledged' AND `active_dedupe_key` IS NOT NULL AND `active_dedupe_key` = `dedupe_key` AND `acknowledged_at` IS NOT NULL AND `resolved_at` IS NULL)
        OR (`status_key` = 'resolved' AND `active_dedupe_key` IS NULL AND `resolved_at` IS NOT NULL)
    ),
    CONSTRAINT `alerts_ck_acknowledged_at` CHECK (`acknowledged_at` IS NULL OR `acknowledged_at` >= `first_occurred_at`),
    CONSTRAINT `alerts_ck_resolved_at` CHECK (`resolved_at` IS NULL OR `resolved_at` >= `first_occurred_at`),
    KEY `alerts_ix_status_activity` (`status_key`, `last_occurred_at`),
    KEY `alerts_ix_subject_activity` (`subject_type`, `subject_key`, `last_occurred_at`),
    KEY `alerts_ix_key_activity` (`alert_key`, `last_occurred_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Incidentes de alerta durables y deduplicados.';

CREATE TABLE `alert_events` (
    `alert_event_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `event_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `alert_id` BIGINT UNSIGNED NOT NULL,
    `event_key` VARCHAR(20) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `severity_key` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `reason_code` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `actor_type` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NULL,
    `actor_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL,
    `actor_user_id` BIGINT UNSIGNED NULL,
    `correlation_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL,
    `occurred_at` DATETIME(6) NOT NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT `alert_events_pk` PRIMARY KEY (`alert_event_id`),
    CONSTRAINT `alert_events_uq_event_uuid` UNIQUE (`event_uuid`),
    CONSTRAINT `alert_events_fk_alert` FOREIGN KEY (`alert_id`) REFERENCES `alerts` (`alert_id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `alert_events_fk_actor` FOREIGN KEY (`actor_user_id`) REFERENCES `users` (`id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `alert_events_ck_event_key` CHECK (`event_key` IN ('opened', 'repeated', 'acknowledged', 'resolved')),
    CONSTRAINT `alert_events_ck_severity` CHECK (`severity_key` IN ('info', 'warning', 'critical')),
    CONSTRAINT `alert_events_ck_reason_code` CHECK (`reason_code` REGEXP '^[A-Z][A-Z0-9_.-]{1,63}$'),
    CONSTRAINT `alert_events_ck_actor` CHECK (
        (`event_key` = 'acknowledged' AND `actor_type` IN ('core_user', 'api_user') AND CHAR_LENGTH(TRIM(`actor_key`)) BETWEEN 1 AND 64
            AND ((`actor_type` = 'core_user' AND `actor_user_id` IS NOT NULL AND `actor_key` = CAST(`actor_user_id` AS CHAR))
                OR (`actor_type` = 'api_user' AND `actor_user_id` IS NULL AND `actor_key` REGEXP '^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')))
        OR (`event_key` <> 'acknowledged' AND `actor_type` IS NULL AND `actor_key` IS NULL AND `actor_user_id` IS NULL)
    ),
    KEY `alert_events_ix_alert_occurred` (`alert_id`, `occurred_at`),
    KEY `alert_events_ix_occurred` (`occurred_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Historial inmutable del lifecycle de alertas.';

CREATE TABLE `alert_acknowledgements` (
    `alert_acknowledgement_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `acknowledgement_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `alert_id` BIGINT UNSIGNED NOT NULL,
    `idempotency_key` VARCHAR(128) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `actor_type` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `actor_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `acknowledged_by_user_id` BIGINT UNSIGNED NULL,
    `acknowledged_at` DATETIME(6) NOT NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT `alert_acknowledgements_pk` PRIMARY KEY (`alert_acknowledgement_id`),
    CONSTRAINT `alert_acknowledgements_uq_uuid` UNIQUE (`acknowledgement_uuid`),
    CONSTRAINT `alert_acknowledgements_uq_alert` UNIQUE (`alert_id`),
    CONSTRAINT `alert_acknowledgements_uq_actor_key` UNIQUE (`actor_type`, `actor_key`, `idempotency_key`),
    CONSTRAINT `alert_acknowledgements_fk_alert` FOREIGN KEY (`alert_id`) REFERENCES `alerts` (`alert_id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `alert_acknowledgements_fk_user` FOREIGN KEY (`acknowledged_by_user_id`) REFERENCES `users` (`id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `alert_acknowledgements_ck_idempotency_key` CHECK (CHAR_LENGTH(TRIM(`idempotency_key`)) BETWEEN 8 AND 128),
    CONSTRAINT `alert_acknowledgements_ck_actor` CHECK (
        (`actor_type` = 'core_user' AND `acknowledged_by_user_id` IS NOT NULL AND `actor_key` = CAST(`acknowledged_by_user_id` AS CHAR))
        OR (`actor_type` = 'api_user' AND `acknowledged_by_user_id` IS NULL AND `actor_key` REGEXP '^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Acuses humanos idempotentes de alertas.';

CREATE TABLE `alert_notification_attempts` (
    `alert_notification_attempt_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `notification_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `alert_event_id` BIGINT UNSIGNED NOT NULL,
    `channel_key` VARCHAR(24) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `attempt_number` SMALLINT UNSIGNED NOT NULL,
    `status_key` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `attempted_at` DATETIME(6) NOT NULL,
    `delivered_at` DATETIME(6) NULL,
    `next_attempt_at` DATETIME(6) NULL,
    `error_code` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT `alert_notification_attempts_pk` PRIMARY KEY (`alert_notification_attempt_id`),
    CONSTRAINT `alert_notification_attempts_uq_uuid` UNIQUE (`notification_uuid`),
    CONSTRAINT `alert_notification_attempts_uq_event_channel_attempt` UNIQUE (`alert_event_id`, `channel_key`, `attempt_number`),
    CONSTRAINT `alert_notification_attempts_fk_event` FOREIGN KEY (`alert_event_id`) REFERENCES `alert_events` (`alert_event_id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `alert_notification_attempts_ck_channel` CHECK (`channel_key` IN ('in_app')),
    CONSTRAINT `alert_notification_attempts_ck_attempt` CHECK (`attempt_number` > 0),
    CONSTRAINT `alert_notification_attempts_ck_lifecycle` CHECK (
        (`status_key` = 'delivered' AND `delivered_at` IS NOT NULL AND `next_attempt_at` IS NULL AND `error_code` IS NULL)
        OR (`status_key` = 'failed' AND `delivered_at` IS NULL AND `next_attempt_at` IS NOT NULL AND `next_attempt_at` > `attempted_at` AND `error_code` IS NOT NULL AND `error_code` REGEXP '^[A-Z][A-Z0-9_.-]{1,63}$')
    ),
    KEY `alert_notification_attempts_ix_retry` (`status_key`, `next_attempt_at`),
    KEY `alert_notification_attempts_ix_event` (`alert_event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Intentos inmutables de notificación sin secretos.';

DELIMITER $$
CREATE TRIGGER `alert_events_bu_immutable` BEFORE UPDATE ON `alert_events` FOR EACH ROW
BEGIN SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'alert_events are immutable'; END$$
CREATE TRIGGER `alert_events_bd_immutable` BEFORE DELETE ON `alert_events` FOR EACH ROW
BEGIN SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'alert_events are immutable'; END$$
CREATE TRIGGER `alert_acknowledgements_bu_immutable` BEFORE UPDATE ON `alert_acknowledgements` FOR EACH ROW
BEGIN SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'alert_acknowledgements are immutable'; END$$
CREATE TRIGGER `alert_acknowledgements_bd_immutable` BEFORE DELETE ON `alert_acknowledgements` FOR EACH ROW
BEGIN SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'alert_acknowledgements are immutable'; END$$
CREATE TRIGGER `alert_notification_attempts_bu_immutable` BEFORE UPDATE ON `alert_notification_attempts` FOR EACH ROW
BEGIN SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'alert_notification_attempts are immutable'; END$$
CREATE TRIGGER `alert_notification_attempts_bd_immutable` BEFORE DELETE ON `alert_notification_attempts` FOR EACH ROW
BEGIN SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'alert_notification_attempts are immutable'; END$$
DELIMITER ;

INSERT INTO `schema_versions` (`version_number`, `version_key`, `description`)
VALUES (6, 'core-v6-alerts-notifications',
    'Agrega incidentes, eventos, ACK humano e intentos de notificación.');
