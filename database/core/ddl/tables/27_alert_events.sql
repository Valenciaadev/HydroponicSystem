-- HydroBox Core v6: historial append-only de alertas.
USE `hydrobox`;

CREATE TABLE `alert_events` (
    `alert_event_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `event_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `alert_id` BIGINT UNSIGNED NOT NULL,
    `event_key` VARCHAR(20) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `severity_key` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `reason_code` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `actor_user_id` BIGINT UNSIGNED NULL,
    `correlation_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL,
    `occurred_at` DATETIME(6) NOT NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    CONSTRAINT `alert_events_pk` PRIMARY KEY (`alert_event_id`),
    CONSTRAINT `alert_events_uq_event_uuid` UNIQUE (`event_uuid`),
    CONSTRAINT `alert_events_fk_alert` FOREIGN KEY (`alert_id`)
        REFERENCES `alerts` (`alert_id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `alert_events_fk_actor` FOREIGN KEY (`actor_user_id`)
        REFERENCES `users` (`id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `alert_events_ck_event_key`
        CHECK (`event_key` IN ('opened', 'repeated', 'acknowledged', 'resolved')),
    CONSTRAINT `alert_events_ck_severity`
        CHECK (`severity_key` IN ('info', 'warning', 'critical')),
    CONSTRAINT `alert_events_ck_reason_code`
        CHECK (`reason_code` REGEXP '^[A-Z][A-Z0-9_.-]{1,63}$'),
    CONSTRAINT `alert_events_ck_actor`
        CHECK ((`event_key` = 'acknowledged' AND `actor_user_id` IS NOT NULL)
            OR (`event_key` <> 'acknowledged' AND `actor_user_id` IS NULL)),

    KEY `alert_events_ix_alert_occurred` (`alert_id`, `occurred_at`),
    KEY `alert_events_ix_occurred` (`occurred_at`)
)
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Historial inmutable del lifecycle de alertas.';
