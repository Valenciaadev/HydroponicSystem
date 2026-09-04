-- ============================================================
-- HydroBox DB v3
-- Tabla: automation_executions
-- ============================================================
--
-- Historial durable de ocurrencias. El snapshot conserva la acción
-- que correspondía cuando se reclamó la ocurrencia.
--
-- dispatched significa que el adaptador aceptó la orden. NO equivale
-- a ACK físico, que permanece en actuator_commands.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `automation_executions` (
    `automation_execution_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `execution_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `automation_rule_id` BIGINT UNSIGNED NOT NULL,
    `scheduled_for` DATETIME(6) NOT NULL,

    `actuator_id` SMALLINT UNSIGNED NOT NULL,
    `nutrient_id` SMALLINT UNSIGNED NULL,

    `action_key` VARCHAR(32) NOT NULL,
    `target_state` TINYINT UNSIGNED NULL,
    `duration_seconds` INT UNSIGNED NULL,
    `amount_ml` DECIMAL(10,3) NULL,

    `status_key` VARCHAR(16) NOT NULL,
    `actuator_command_id` BIGINT UNSIGNED NULL,

    `error_message` VARCHAR(500) NULL,

    `started_at` DATETIME(6) NULL,
    `finished_at` DATETIME(6) NULL,

    `created_at` DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    CONSTRAINT `automation_executions_pk`
        PRIMARY KEY (`automation_execution_id`),

    CONSTRAINT `automation_executions_uq_execution_uuid`
        UNIQUE (`execution_uuid`),

    CONSTRAINT `automation_executions_uq_rule_occurrence`
        UNIQUE (`automation_rule_id`, `scheduled_for`),

    CONSTRAINT `automation_executions_uq_actuator_command`
        UNIQUE (`actuator_command_id`),

    CONSTRAINT `automation_executions_fk_rule`
        FOREIGN KEY (`automation_rule_id`)
        REFERENCES `automation_rules` (`automation_rule_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `automation_executions_fk_actuator`
        FOREIGN KEY (`actuator_id`)
        REFERENCES `actuators` (`actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `automation_executions_fk_nutrient_actuator`
        FOREIGN KEY (`nutrient_id`, `actuator_id`)
        REFERENCES `nutrients`
            (`nutrient_id`, `dosing_actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `automation_executions_fk_actuator_command`
        FOREIGN KEY (`actuator_command_id`)
        REFERENCES `actuator_commands` (`actuator_command_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `automation_executions_ck_action`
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

    CONSTRAINT `automation_executions_ck_status_lifecycle`
        CHECK (
            (
                `status_key` = 'running'
                AND `actuator_command_id` IS NULL
                AND `error_message` IS NULL
                AND `started_at` IS NOT NULL
                AND `finished_at` IS NULL
            )
            OR
            (
                `status_key` = 'dispatched'
                AND `actuator_command_id` IS NOT NULL
                AND `error_message` IS NULL
                AND `started_at` IS NOT NULL
                AND `finished_at` IS NOT NULL
            )
            OR
            (
                `status_key` = 'skipped'
                AND `actuator_command_id` IS NULL
                AND `error_message` IS NOT NULL
                AND CHAR_LENGTH(TRIM(`error_message`)) > 0
                AND `started_at` IS NULL
                AND `finished_at` IS NOT NULL
            )
            OR
            (
                `status_key` = 'failed'
                AND `error_message` IS NOT NULL
                AND CHAR_LENGTH(TRIM(`error_message`)) > 0
                AND `finished_at` IS NOT NULL
            )
        ),

    CONSTRAINT `automation_executions_ck_finished_at`
        CHECK (
            `finished_at` IS NULL
            OR `started_at` IS NULL
            OR `finished_at` >= `started_at`
        ),

    KEY `automation_executions_ix_status_scheduled`
        (`status_key`, `scheduled_for`),

    KEY `automation_executions_ix_actuator_scheduled`
        (`actuator_id`, `scheduled_for`),

    KEY `automation_executions_ix_nutrient_actuator`
        (`nutrient_id`, `actuator_id`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Historial de ocurrencias de Automation & Scheduling.';
