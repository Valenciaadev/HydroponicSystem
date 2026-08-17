-- ============================================================
-- HydroBox DB v2
-- Tabla: user_profiles
-- ============================================================

USE `hydrobox`;

CREATE TABLE `user_profiles` (
    `user_id` BIGINT UNSIGNED NOT NULL,

    `first_name` VARCHAR(80) NULL,
    `paternal_last_name` VARCHAR(80) NULL,
    `maternal_last_name` VARCHAR(80) NULL,
    `phone` VARCHAR(20) NULL,

    `created_at` DATETIME(6) NULL,
    `updated_at` DATETIME(6) NULL,

    CONSTRAINT `user_profiles_pk`
        PRIMARY KEY (`user_id`),

    CONSTRAINT `user_profiles_fk_user`
        FOREIGN KEY (`user_id`)
        REFERENCES `users` (`id`)
        ON UPDATE CASCADE
        ON DELETE CASCADE
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Información personal extendida asociada a una cuenta HydroBox.';
