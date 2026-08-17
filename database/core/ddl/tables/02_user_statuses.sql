-- ============================================================
-- HydroBox DB v2
-- Tabla: user_statuses
-- ============================================================

USE `hydrobox`;

CREATE TABLE `user_statuses` (
    `user_status_id` SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `status_key` VARCHAR(32) NOT NULL,
    `name` VARCHAR(60) NOT NULL,
    `description` VARCHAR(255) NULL,
    `is_active` TINYINT(1) UNSIGNED NOT NULL DEFAULT 1,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL DEFAULT NULL,

    CONSTRAINT `user_statuses_pk`
        PRIMARY KEY (`user_status_id`),

    CONSTRAINT `user_statuses_uq_status_key`
        UNIQUE (`status_key`),

    CONSTRAINT `user_statuses_ck_is_active`
        CHECK (`is_active` IN (0, 1))
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Catálogo de estados de las cuentas de usuario.';
