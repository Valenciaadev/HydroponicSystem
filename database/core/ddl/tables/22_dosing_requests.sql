-- ============================================================
-- HydroBox DB v4
-- Tabla: dosing_requests
-- ============================================================
--
-- Intenciones lógicas y durables de dosificación expresadas en ml.
-- Edge es el único responsable de aplicar la calibración física y crear
-- el actuator_command ejecutable. Una nutrient_application solo se enlaza
-- después de existir evidencia física real.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `dosing_requests` (
    `dosing_request_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `request_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `nutrient_id` SMALLINT UNSIGNED NOT NULL,
    `actuator_id` SMALLINT UNSIGNED NOT NULL,
    `requested_by_user_id` BIGINT UNSIGNED NULL,

    `amount_ml` DECIMAL(10,3) NOT NULL,
    `status_key` VARCHAR(24) NOT NULL DEFAULT 'pending',

    `command_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NULL,

    `actuator_command_id` BIGINT UNSIGNED NULL,
    `nutrient_application_id` BIGINT UNSIGNED NULL,

    `requested_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `expires_at` DATETIME(6) NOT NULL,
    `correlated_at` DATETIME(6) NULL,
    `completed_at` DATETIME(6) NULL,
    `failed_at` DATETIME(6) NULL,

    `error_message` VARCHAR(500) NULL,

    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL
        DEFAULT NULL
        ON UPDATE CURRENT_TIMESTAMP(6),

    CONSTRAINT `dosing_requests_pk`
        PRIMARY KEY (`dosing_request_id`),

    CONSTRAINT `dosing_requests_uq_request_uuid`
        UNIQUE (`request_uuid`),

    CONSTRAINT `dosing_requests_uq_actuator_command`
        UNIQUE (`actuator_command_id`),

    CONSTRAINT `dosing_requests_uq_command_uuid`
        UNIQUE (`command_uuid`),

    CONSTRAINT `dosing_requests_uq_nutrient_application`
        UNIQUE (`nutrient_application_id`),

    CONSTRAINT `dosing_requests_fk_nutrient_actuator`
        FOREIGN KEY (`nutrient_id`, `actuator_id`)
        REFERENCES `nutrients` (`nutrient_id`, `dosing_actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `dosing_requests_fk_requested_by_user`
        FOREIGN KEY (`requested_by_user_id`)
        REFERENCES `users` (`id`)
        ON UPDATE RESTRICT
        ON DELETE SET NULL,

    CONSTRAINT `dosing_requests_fk_actuator_command`
        FOREIGN KEY (`actuator_command_id`, `actuator_id`)
        REFERENCES `actuator_commands`
            (`actuator_command_id`, `actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `dosing_requests_fk_command_identity`
        FOREIGN KEY (`actuator_command_id`, `command_uuid`, `actuator_id`)
        REFERENCES `actuator_commands`
            (`actuator_command_id`, `command_uuid`, `actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `dosing_requests_fk_nutrient_application`
        FOREIGN KEY (
            `nutrient_application_id`,
            `nutrient_id`,
            `actuator_id`
        )
        REFERENCES `nutrient_applications` (
            `nutrient_application_id`,
            `nutrient_id`,
            `actuator_id`
        )
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `dosing_requests_ck_amount_ml`
        CHECK (`amount_ml` > 0),

    CONSTRAINT `dosing_requests_ck_status_key`
        CHECK (
            `status_key` IN (
                'pending',
                'command_created',
                'completed',
                'failed',
                'expired'
            )
        ),

    CONSTRAINT `dosing_requests_ck_expires_at`
        CHECK (`expires_at` >= `requested_at`),

    CONSTRAINT `dosing_requests_ck_correlation_pair`
        CHECK (
            (`actuator_command_id` IS NULL AND `command_uuid` IS NULL
             AND `correlated_at` IS NULL)
            OR
            (`command_uuid` IS NOT NULL AND `correlated_at` IS NOT NULL)
        ),

    CONSTRAINT `dosing_requests_ck_status_lifecycle`
        CHECK (
            (
                `status_key` = 'pending'
                AND `actuator_command_id` IS NULL
                AND `command_uuid` IS NULL
                AND `nutrient_application_id` IS NULL
                AND `completed_at` IS NULL
                AND `failed_at` IS NULL
                AND `error_message` IS NULL
            )
            OR
            (
                `status_key` = 'command_created'
                AND `command_uuid` IS NOT NULL
                AND `nutrient_application_id` IS NULL
                AND `completed_at` IS NULL
                AND `failed_at` IS NULL
                AND `error_message` IS NULL
            )
            OR
            (
                `status_key` = 'completed'
                AND `command_uuid` IS NOT NULL
                AND `nutrient_application_id` IS NOT NULL
                AND `completed_at` IS NOT NULL
                AND `failed_at` IS NULL
                AND `error_message` IS NULL
            )
            OR
            (
                `status_key` = 'failed'
                AND `nutrient_application_id` IS NULL
                AND `completed_at` IS NULL
                AND `failed_at` IS NOT NULL
                AND CHAR_LENGTH(TRIM(`error_message`)) > 0
            )
            OR
            (
                `status_key` = 'expired'
                AND `actuator_command_id` IS NULL
                AND `command_uuid` IS NULL
                AND `nutrient_application_id` IS NULL
                AND `completed_at` IS NULL
                AND `failed_at` IS NULL
                AND `error_message` IS NULL
            )
        ),

    CONSTRAINT `dosing_requests_ck_correlated_at`
        CHECK (
            `correlated_at` IS NULL
            OR `correlated_at` >= `requested_at`
        ),

    CONSTRAINT `dosing_requests_ck_completed_at`
        CHECK (
            `completed_at` IS NULL
            OR (
                `correlated_at` IS NOT NULL
                AND `completed_at` >= `correlated_at`
            )
        ),

    CONSTRAINT `dosing_requests_ck_failed_at`
        CHECK (
            `failed_at` IS NULL
            OR `failed_at` >= `requested_at`
        ),

    KEY `dosing_requests_ix_status_requested`
        (`status_key`, `requested_at`),

    KEY `dosing_requests_ix_nutrient_requested`
        (`nutrient_id`, `requested_at`),

    KEY `dosing_requests_ix_expires_status`
        (`expires_at`, `status_key`),

    KEY `dosing_requests_ix_requested_by_user`
        (`requested_by_user_id`, `requested_at`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Intenciones durables de dosificación pendientes de calibración Edge.';
