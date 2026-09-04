-- ============================================================
-- HydroBox DB v3
-- Tabla: automation_schedules
-- ============================================================
--
-- Define el calendario de una regla. next_run_at es un cursor UTC
-- durable; las recurrencias conservan hora local y timezone IANA.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `automation_schedules` (
    `automation_schedule_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `automation_rule_id` BIGINT UNSIGNED NOT NULL,

    `schedule_type` VARCHAR(16) NOT NULL,

    `once_at_utc` DATETIME(6) NULL,
    `time_of_day` TIME(0) NULL,
    `timezone_name` VARCHAR(64) NULL,

    `next_run_at` DATETIME(6) NULL,

    `misfire_grace_seconds` SMALLINT UNSIGNED NOT NULL,

    `created_at` DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    `updated_at` DATETIME(6) NULL
        DEFAULT NULL
        ON UPDATE CURRENT_TIMESTAMP(6),

    CONSTRAINT `automation_schedules_pk`
        PRIMARY KEY (`automation_schedule_id`),

    CONSTRAINT `automation_schedules_uq_rule`
        UNIQUE (`automation_rule_id`),

    CONSTRAINT `automation_schedules_fk_rule`
        FOREIGN KEY (`automation_rule_id`)
        REFERENCES `automation_rules` (`automation_rule_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `automation_schedules_ck_type_payload`
        CHECK (
            (
                `schedule_type` = 'once'
                AND `once_at_utc` IS NOT NULL
                AND `time_of_day` IS NULL
                AND `timezone_name` IS NULL
            )
            OR
            (
                `schedule_type` IN ('daily', 'weekdays')
                AND `once_at_utc` IS NULL
                AND `time_of_day` IS NOT NULL
                AND `timezone_name` IS NOT NULL
                AND CHAR_LENGTH(TRIM(`timezone_name`)) > 0
            )
        ),

    CONSTRAINT `automation_schedules_ck_misfire_grace`
        CHECK (
            `misfire_grace_seconds` BETWEEN 1 AND 3600
        ),

    KEY `automation_schedules_ix_next_run`
        (`next_run_at`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Calendarios y cursores durables de Automation.';
