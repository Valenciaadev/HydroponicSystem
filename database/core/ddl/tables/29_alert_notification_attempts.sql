-- HydroBox Core v6: resultados inmutables de entrega de notificaciones.
USE `hydrobox`;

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
    CONSTRAINT `alert_notification_attempts_uq_event_channel_attempt`
        UNIQUE (`alert_event_id`, `channel_key`, `attempt_number`),
    CONSTRAINT `alert_notification_attempts_fk_event` FOREIGN KEY (`alert_event_id`)
        REFERENCES `alert_events` (`alert_event_id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `alert_notification_attempts_ck_channel`
        CHECK (`channel_key` IN ('in_app')),
    CONSTRAINT `alert_notification_attempts_ck_attempt` CHECK (`attempt_number` > 0),
    CONSTRAINT `alert_notification_attempts_ck_lifecycle`
        CHECK (
            (`status_key` = 'delivered' AND `delivered_at` IS NOT NULL
                AND `next_attempt_at` IS NULL AND `error_code` IS NULL)
            OR
            (`status_key` = 'failed' AND `delivered_at` IS NULL
                AND `next_attempt_at` IS NOT NULL
                AND `next_attempt_at` > `attempted_at`
                AND `error_code` IS NOT NULL
                AND `error_code` REGEXP '^[A-Z][A-Z0-9_.-]{1,63}$')
        ),
    KEY `alert_notification_attempts_ix_retry`
        (`status_key`, `next_attempt_at`),
    KEY `alert_notification_attempts_ix_event` (`alert_event_id`)
)
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Intentos inmutables de notificación sin secretos.';
