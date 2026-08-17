-- ============================================================
-- HydroBox DB v2
-- Tabla: users
-- ============================================================
--
-- Tabla canónica de identidad compartida por HydroBox.
--
-- También conserva las columnas de compatibilidad que Chatify
-- necesita directamente sobre el modelo User de Laravel.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `users` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `role_id` SMALLINT UNSIGNED NOT NULL,
    `user_status_id` SMALLINT UNSIGNED NOT NULL,

    `name` VARCHAR(255) NOT NULL,
    `email` VARCHAR(255) NOT NULL,
    `email_verified_at` DATETIME(6) NULL,
    `password` VARCHAR(255) NOT NULL,
    `remember_token` VARCHAR(100) NULL,

    -- Compatibilidad con Chatify
    `avatar` VARCHAR(255) NOT NULL DEFAULT 'avatar.png',
    `active_status` TINYINT(1) UNSIGNED NOT NULL DEFAULT 0,
    `dark_mode` TINYINT(1) UNSIGNED NOT NULL DEFAULT 0,
    `messenger_color` VARCHAR(255) NULL,

    `created_at` DATETIME(6) NULL,
    `updated_at` DATETIME(6) NULL,

    CONSTRAINT `users_pk`
        PRIMARY KEY (`id`),

    CONSTRAINT `users_uq_email`
        UNIQUE (`email`),

    CONSTRAINT `users_fk_role`
        FOREIGN KEY (`role_id`)
        REFERENCES `roles` (`role_id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT `users_fk_user_status`
        FOREIGN KEY (`user_status_id`)
        REFERENCES `user_statuses` (`user_status_id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT `users_ck_active_status`
        CHECK (`active_status` IN (0, 1)),

    CONSTRAINT `users_ck_dark_mode`
        CHECK (`dark_mode` IN (0, 1)),

    KEY `users_ix_role_id` (`role_id`),
    KEY `users_ix_user_status_id` (`user_status_id`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Identidad canónica compartida por Desktop, Web y demás clientes HydroBox.';
