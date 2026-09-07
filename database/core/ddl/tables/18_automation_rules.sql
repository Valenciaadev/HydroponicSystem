-- ============================================================
-- HydroBox DB v3
-- Tabla: automation_rules
-- ============================================================
--
-- Define la acción lógica de una automatización. El calendario se
-- almacena por separado en automation_schedules.
--
-- La configuración física no pertenece a esta tabla. En particular,
-- Automation nunca almacena comandos seriales, pines ni calibración.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `automation_rules` (
    `automation_rule_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `rule_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `version` INT UNSIGNED NOT NULL DEFAULT 1,

    `name` VARCHAR(100) NOT NULL,

    `actuator_id` SMALLINT UNSIGNED NOT NULL,
    `nutrient_id` SMALLINT UNSIGNED NULL,

    `action_key` VARCHAR(32) NOT NULL,

    `target_state` TINYINT UNSIGNED NULL,
    `duration_seconds` INT UNSIGNED NULL,
    `amount_ml` DECIMAL(10,3) NULL,

    `created_by_user_id` BIGINT UNSIGNED NULL,

    `is_enabled` TINYINT UNSIGNED NOT NULL DEFAULT 0,
    `deleted_at` DATETIME(6) NULL,

    `created_at` DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    `updated_at` DATETIME(6) NULL
        DEFAULT NULL
        ON UPDATE CURRENT_TIMESTAMP(6),

    CONSTRAINT `automation_rules_pk`
        PRIMARY KEY (`automation_rule_id`),

    CONSTRAINT `automation_rules_uq_rule_uuid`
        UNIQUE (`rule_uuid`),

    CONSTRAINT `automation_rules_fk_actuator`
        FOREIGN KEY (`actuator_id`)
        REFERENCES `actuators` (`actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `automation_rules_fk_nutrient_actuator`
        FOREIGN KEY (`nutrient_id`, `actuator_id`)
        REFERENCES `nutrients`
            (`nutrient_id`, `dosing_actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `automation_rules_fk_created_by_user`
        FOREIGN KEY (`created_by_user_id`)
        REFERENCES `users` (`id`)
        ON UPDATE RESTRICT
        ON DELETE SET NULL,

    CONSTRAINT `automation_rules_ck_name`
        CHECK (CHAR_LENGTH(TRIM(`name`)) > 0),

    CONSTRAINT `automation_rules_ck_version`
        CHECK (`version` > 0),

    CONSTRAINT `automation_rules_ck_action`
        CHECK (
            (
                `action_key` = 'set_state'
                AND `target_state` IN (0, 1)
                AND `duration_seconds` IS NULL
                AND `nutrient_id` IS NULL
                AND `amount_ml` IS NULL
            )
            OR
            (
                `action_key` = 'run_for'
                AND `target_state` IS NULL
                AND `duration_seconds` IS NOT NULL
                AND `duration_seconds` > 0
                AND `nutrient_id` IS NULL
                AND `amount_ml` IS NULL
            )
            OR
            (
                `action_key` = 'nutrient_dose'
                AND `target_state` IS NULL
                AND `duration_seconds` IS NULL
                AND `nutrient_id` IS NOT NULL
                AND `amount_ml` IS NOT NULL
                AND `amount_ml` > 0
            )
        ),

    CONSTRAINT `automation_rules_ck_is_enabled`
        CHECK (`is_enabled` IN (0, 1)),

    CONSTRAINT `automation_rules_ck_deleted_disabled`
        CHECK (`deleted_at` IS NULL OR `is_enabled` = 0),

    KEY `automation_rules_ix_enabled_deleted`
        (`is_enabled`, `deleted_at`),

    KEY `automation_rules_ix_actuator`
        (`actuator_id`),

    KEY `automation_rules_ix_nutrient_actuator`
        (`nutrient_id`, `actuator_id`),

    KEY `automation_rules_ix_created_by_user`
        (`created_by_user_id`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Definiciones lógicas de Automation & Scheduling.';
