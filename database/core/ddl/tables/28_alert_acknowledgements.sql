-- HydroBox Core v6: ACK humano idempotente.
USE `hydrobox`;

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
    CONSTRAINT `alert_acknowledgements_uq_actor_key`
        UNIQUE (`actor_type`, `actor_key`, `idempotency_key`),
    CONSTRAINT `alert_acknowledgements_fk_alert` FOREIGN KEY (`alert_id`)
        REFERENCES `alerts` (`alert_id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `alert_acknowledgements_fk_user` FOREIGN KEY (`acknowledged_by_user_id`)
        REFERENCES `users` (`id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `alert_acknowledgements_ck_idempotency_key`
        CHECK (CHAR_LENGTH(TRIM(`idempotency_key`)) BETWEEN 8 AND 128),
    CONSTRAINT `alert_acknowledgements_ck_actor`
        CHECK (
            (`actor_type` = 'core_user'
                AND `acknowledged_by_user_id` IS NOT NULL
                AND `actor_key` = CAST(`acknowledged_by_user_id` AS CHAR))
            OR (`actor_type` = 'api_user'
                AND `acknowledged_by_user_id` IS NULL
                AND `actor_key` REGEXP '^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')
        )
)
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Acuses humanos idempotentes de alertas.';
