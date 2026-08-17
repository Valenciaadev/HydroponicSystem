-- ============================================================
-- HydroBox DB v2
-- Tabla: roles
-- ============================================================

USE `hydrobox`;

CREATE TABLE `roles` (
    `role_id` SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `role_key` VARCHAR(32) NOT NULL,
    `name` VARCHAR(60) NOT NULL,
    `description` VARCHAR(255) NULL,
    `is_active` TINYINT(1) UNSIGNED NOT NULL DEFAULT 1,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL DEFAULT NULL,

    CONSTRAINT `roles_pk`
        PRIMARY KEY (`role_id`),

    CONSTRAINT `roles_uq_role_key`
        UNIQUE (`role_key`),

    CONSTRAINT `roles_ck_is_active`
        CHECK (`is_active` IN (0, 1))
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Catálogo de roles de acceso de los usuarios de HydroBox.';
