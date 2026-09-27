-- ============================================================
-- HydroBox Core v7
-- Tabla: smart_rules
-- ============================================================
--
-- Define reglas deterministas de umbral. La ejecución física pertenece a Edge;
-- esta tabla no contiene serial, pines, calibración ni estados inferidos.
-- V1 solo admite set_state reversible y excluye bombas dosificadoras.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `smart_rules` (
    `smart_rule_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `rule_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `version` INT UNSIGNED NOT NULL DEFAULT 1,
    `name` VARCHAR(100) NOT NULL,

    `sensor_id` INT UNSIGNED NOT NULL,
    `direction_key` VARCHAR(8) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `threshold_value` DECIMAL(12,4) NOT NULL,
    `hysteresis` DECIMAL(12,4) NOT NULL DEFAULT 0,
    `debounce_seconds` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    `cooldown_seconds` INT UNSIGNED NOT NULL DEFAULT 0,
    `freshness_seconds` SMALLINT UNSIGNED NOT NULL DEFAULT 300,
    `priority` TINYINT UNSIGNED NOT NULL DEFAULT 50,

    `actuator_id` SMALLINT UNSIGNED NOT NULL,
    `actuator_type` VARCHAR(32) NOT NULL,
    `active_state` TINYINT UNSIGNED NOT NULL,
    `inactive_state` TINYINT UNSIGNED NOT NULL,

    `created_by_user_id` BIGINT UNSIGNED NULL,
    `is_enabled` TINYINT UNSIGNED NOT NULL DEFAULT 0,
    `deleted_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP(6),

    CONSTRAINT `smart_rules_pk` PRIMARY KEY (`smart_rule_id`),
    CONSTRAINT `smart_rules_uq_rule_uuid` UNIQUE (`rule_uuid`),

    CONSTRAINT `smart_rules_fk_sensor`
        FOREIGN KEY (`sensor_id`) REFERENCES `sensors` (`sensor_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `smart_rules_fk_actuator_type`
        FOREIGN KEY (`actuator_id`, `actuator_type`)
        REFERENCES `actuators` (`actuator_id`, `actuator_type`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `smart_rules_fk_created_by_user`
        FOREIGN KEY (`created_by_user_id`) REFERENCES `users` (`id`)
        ON UPDATE RESTRICT ON DELETE SET NULL,

    CONSTRAINT `smart_rules_ck_uuid`
        CHECK (`rule_uuid` REGEXP '^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$'),
    CONSTRAINT `smart_rules_ck_version` CHECK (`version` > 0),
    CONSTRAINT `smart_rules_ck_name`
        CHECK (CHAR_LENGTH(TRIM(`name`)) BETWEEN 1 AND 100),
    CONSTRAINT `smart_rules_ck_direction`
        CHECK (`direction_key` IN ('above', 'below')),
    CONSTRAINT `smart_rules_ck_hysteresis` CHECK (`hysteresis` >= 0),
    CONSTRAINT `smart_rules_ck_debounce` CHECK (`debounce_seconds` <= 3600),
    CONSTRAINT `smart_rules_ck_cooldown` CHECK (`cooldown_seconds` <= 86400),
    CONSTRAINT `smart_rules_ck_freshness`
        CHECK (`freshness_seconds` BETWEEN 1 AND 3600),
    CONSTRAINT `smart_rules_ck_priority` CHECK (`priority` <= 100),
    CONSTRAINT `smart_rules_ck_actuator_type`
        CHECK (`actuator_type` IN ('water_pump', 'light', 'fan')),
    CONSTRAINT `smart_rules_ck_states`
        CHECK (
            `active_state` IN (0, 1)
            AND `inactive_state` IN (0, 1)
            AND `active_state` <> `inactive_state`
        ),
    CONSTRAINT `smart_rules_ck_enabled` CHECK (`is_enabled` IN (0, 1)),
    CONSTRAINT `smart_rules_ck_deleted_disabled`
        CHECK (`deleted_at` IS NULL OR `is_enabled` = 0),

    KEY `smart_rules_ix_enabled_sensor`
        (`is_enabled`, `deleted_at`, `sensor_id`),
    KEY `smart_rules_ix_actuator_priority`
        (`actuator_id`, `priority`),
    KEY `smart_rules_ix_created_by_user` (`created_by_user_id`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Definiciones centrales versionadas de Smart Rules deterministas.';
