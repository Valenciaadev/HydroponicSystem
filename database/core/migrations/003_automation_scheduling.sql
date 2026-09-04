-- HydroBox DB v3 - Migration 003: Automation & Scheduling
-- Applies to an existing Core schema version 2.

USE `hydrobox`;

CREATE TABLE `automation_rules` (
    `automation_rule_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `rule_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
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
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT `automation_rules_pk` PRIMARY KEY (`automation_rule_id`),
    CONSTRAINT `automation_rules_uq_rule_uuid` UNIQUE (`rule_uuid`),
    CONSTRAINT `automation_rules_fk_actuator`
        FOREIGN KEY (`actuator_id`) REFERENCES `actuators` (`actuator_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `automation_rules_fk_nutrient_actuator`
        FOREIGN KEY (`nutrient_id`, `actuator_id`)
        REFERENCES `nutrients` (`nutrient_id`, `dosing_actuator_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `automation_rules_fk_created_by_user`
        FOREIGN KEY (`created_by_user_id`) REFERENCES `users` (`id`)
        ON UPDATE RESTRICT ON DELETE SET NULL,
    CONSTRAINT `automation_rules_ck_name`
        CHECK (CHAR_LENGTH(TRIM(`name`)) > 0),
    CONSTRAINT `automation_rules_ck_action`
        CHECK (
            (`action_key` = 'set_state' AND `target_state` IN (0, 1)
             AND `duration_seconds` IS NULL AND `nutrient_id` IS NULL
             AND `amount_ml` IS NULL)
            OR
            (`action_key` = 'run_for' AND `target_state` IS NULL
             AND `duration_seconds` IS NOT NULL AND `duration_seconds` > 0
             AND `nutrient_id` IS NULL AND `amount_ml` IS NULL)
            OR
            (`action_key` = 'nutrient_dose' AND `target_state` IS NULL
             AND `duration_seconds` IS NULL AND `nutrient_id` IS NOT NULL
             AND `amount_ml` IS NOT NULL AND `amount_ml` > 0)
        ),
    CONSTRAINT `automation_rules_ck_is_enabled`
        CHECK (`is_enabled` IN (0, 1)),
    CONSTRAINT `automation_rules_ck_deleted_disabled`
        CHECK (`deleted_at` IS NULL OR `is_enabled` = 0),
    KEY `automation_rules_ix_enabled_deleted` (`is_enabled`, `deleted_at`),
    KEY `automation_rules_ix_actuator` (`actuator_id`),
    KEY `automation_rules_ix_nutrient_actuator` (`nutrient_id`, `actuator_id`),
    KEY `automation_rules_ix_created_by_user` (`created_by_user_id`)
)
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Definiciones lógicas de Automation & Scheduling.';

CREATE TABLE `automation_schedules` (
    `automation_schedule_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `automation_rule_id` BIGINT UNSIGNED NOT NULL,
    `schedule_type` VARCHAR(16) NOT NULL,
    `once_at_utc` DATETIME(6) NULL,
    `time_of_day` TIME(0) NULL,
    `timezone_name` VARCHAR(64) NULL,
    `next_run_at` DATETIME(6) NULL,
    `misfire_grace_seconds` SMALLINT UNSIGNED NOT NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT `automation_schedules_pk` PRIMARY KEY (`automation_schedule_id`),
    CONSTRAINT `automation_schedules_uq_rule` UNIQUE (`automation_rule_id`),
    CONSTRAINT `automation_schedules_fk_rule`
        FOREIGN KEY (`automation_rule_id`)
        REFERENCES `automation_rules` (`automation_rule_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `automation_schedules_ck_type_payload`
        CHECK (
            (`schedule_type` = 'once' AND `once_at_utc` IS NOT NULL
             AND `time_of_day` IS NULL AND `timezone_name` IS NULL)
            OR
            (`schedule_type` IN ('daily', 'weekdays')
             AND `once_at_utc` IS NULL AND `time_of_day` IS NOT NULL
             AND `timezone_name` IS NOT NULL
             AND CHAR_LENGTH(TRIM(`timezone_name`)) > 0)
        ),
    CONSTRAINT `automation_schedules_ck_misfire_grace`
        CHECK (`misfire_grace_seconds` BETWEEN 1 AND 3600),
    KEY `automation_schedules_ix_next_run` (`next_run_at`)
)
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Calendarios y cursores durables de Automation.';

CREATE TABLE `automation_schedule_weekdays` (
    `automation_schedule_id` BIGINT UNSIGNED NOT NULL,
    `iso_weekday` TINYINT UNSIGNED NOT NULL,
    CONSTRAINT `automation_schedule_weekdays_pk`
        PRIMARY KEY (`automation_schedule_id`, `iso_weekday`),
    CONSTRAINT `automation_schedule_weekdays_fk_schedule`
        FOREIGN KEY (`automation_schedule_id`)
        REFERENCES `automation_schedules` (`automation_schedule_id`)
        ON UPDATE RESTRICT ON DELETE CASCADE,
    CONSTRAINT `automation_schedule_weekdays_ck_iso_weekday`
        CHECK (`iso_weekday` BETWEEN 1 AND 7)
)
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Días ISO seleccionados para calendarios weekdays.';

CREATE TABLE `automation_executions` (
    `automation_execution_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `execution_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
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
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT `automation_executions_pk` PRIMARY KEY (`automation_execution_id`),
    CONSTRAINT `automation_executions_uq_execution_uuid` UNIQUE (`execution_uuid`),
    CONSTRAINT `automation_executions_uq_rule_occurrence`
        UNIQUE (`automation_rule_id`, `scheduled_for`),
    CONSTRAINT `automation_executions_uq_actuator_command`
        UNIQUE (`actuator_command_id`),
    CONSTRAINT `automation_executions_fk_rule`
        FOREIGN KEY (`automation_rule_id`)
        REFERENCES `automation_rules` (`automation_rule_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `automation_executions_fk_actuator`
        FOREIGN KEY (`actuator_id`) REFERENCES `actuators` (`actuator_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `automation_executions_fk_nutrient_actuator`
        FOREIGN KEY (`nutrient_id`, `actuator_id`)
        REFERENCES `nutrients` (`nutrient_id`, `dosing_actuator_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `automation_executions_fk_actuator_command`
        FOREIGN KEY (`actuator_command_id`)
        REFERENCES `actuator_commands` (`actuator_command_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `automation_executions_ck_action`
        CHECK (
            (`action_key` = 'set_state' AND `target_state` IN (0, 1)
             AND `duration_seconds` IS NULL AND `nutrient_id` IS NULL
             AND `amount_ml` IS NULL)
            OR
            (`action_key` = 'run_for' AND `target_state` IS NULL
             AND `duration_seconds` IS NOT NULL AND `duration_seconds` > 0
             AND `nutrient_id` IS NULL AND `amount_ml` IS NULL)
            OR
            (`action_key` = 'nutrient_dose' AND `target_state` IS NULL
             AND `duration_seconds` IS NULL AND `nutrient_id` IS NOT NULL
             AND `amount_ml` IS NOT NULL AND `amount_ml` > 0)
        ),
    CONSTRAINT `automation_executions_ck_status_lifecycle`
        CHECK (
            (`status_key` = 'running' AND `actuator_command_id` IS NULL
             AND `error_message` IS NULL AND `started_at` IS NOT NULL
             AND `finished_at` IS NULL)
            OR
            (`status_key` = 'dispatched' AND `actuator_command_id` IS NOT NULL
             AND `error_message` IS NULL AND `started_at` IS NOT NULL
             AND `finished_at` IS NOT NULL)
            OR
            (`status_key` = 'skipped' AND `actuator_command_id` IS NULL
             AND `error_message` IS NOT NULL
             AND CHAR_LENGTH(TRIM(`error_message`)) > 0
             AND `started_at` IS NULL AND `finished_at` IS NOT NULL)
            OR
            (`status_key` = 'failed' AND `error_message` IS NOT NULL
             AND CHAR_LENGTH(TRIM(`error_message`)) > 0
             AND `finished_at` IS NOT NULL)
        ),
    CONSTRAINT `automation_executions_ck_finished_at`
        CHECK (`finished_at` IS NULL OR `started_at` IS NULL
               OR `finished_at` >= `started_at`),
    KEY `automation_executions_ix_status_scheduled`
        (`status_key`, `scheduled_for`),
    KEY `automation_executions_ix_actuator_scheduled`
        (`actuator_id`, `scheduled_for`),
    KEY `automation_executions_ix_nutrient_actuator`
        (`nutrient_id`, `actuator_id`)
)
ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Historial de ocurrencias de Automation & Scheduling.';

INSERT INTO `schema_versions`
    (`version_number`, `version_key`, `description`)
VALUES
    (3, 'core-v3-automation-scheduling',
     'Agrega reglas, calendarios y ejecuciones de Automation.');
