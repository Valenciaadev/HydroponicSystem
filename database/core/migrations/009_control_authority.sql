-- Core v8 -> v9. Additive storage only; no activation, backfill, reset or dispatch.
-- Run explicitly after v8. MariaDB DDL cannot be rolled back transactionally.
-- Core v9: immutable authority facts and durable receipts, not actuator commands.
USE `hydrobox`;
CREATE TABLE `control_authority_changes` (
    `change_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `site_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `device_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `actuator_id` SMALLINT UNSIGNED NOT NULL,
    `previous_change_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL,
    `mode_key` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `local_command_id` BIGINT UNSIGNED NULL,
    `change_hash` CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `change_payload` TEXT CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `registered_at` DATETIME(3) NOT NULL,
    PRIMARY KEY (`change_uuid`),
    UNIQUE KEY `authority_change_uq_scope` (`change_uuid`, `site_key`, `device_key`, `actuator_id`),
    UNIQUE KEY `authority_change_uq_mode` (`change_uuid`, `site_key`, `device_key`, `actuator_id`, `mode_key`),
    UNIQUE KEY `authority_change_uq_child` (`site_key`, `device_key`, `actuator_id`, `previous_change_uuid`),
    UNIQUE KEY `authority_change_uq_command` (`local_command_id`),
    CONSTRAINT `authority_change_fk_actuator` FOREIGN KEY (`actuator_id`)
        REFERENCES `actuators` (`actuator_id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `authority_change_fk_previous` FOREIGN KEY
        (`previous_change_uuid`, `site_key`, `device_key`, `actuator_id`)
        REFERENCES `control_authority_changes` (`change_uuid`, `site_key`, `device_key`, `actuator_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `authority_change_fk_registration` FOREIGN KEY (`local_command_id`)
        REFERENCES `local_command_registrations` (`actuator_command_id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `authority_change_fk_command_actuator` FOREIGN KEY (`local_command_id`, `actuator_id`)
        REFERENCES `actuator_commands` (`actuator_command_id`, `actuator_id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `authority_change_ck_mode` CHECK (
        (`mode_key` = 'local' AND `local_command_id` IS NOT NULL AND `previous_change_uuid` IS NOT NULL)
        OR (`mode_key` = 'automatic' AND `local_command_id` IS NULL)),
    CONSTRAINT `authority_change_ck_uuid` CHECK (
        `change_uuid` REGEXP '^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$'
        AND `change_uuid` NOT REGEXP '[^0-9a-f-]'
        AND (`previous_change_uuid` IS NULL OR `previous_change_uuid` <> `change_uuid`)),
    CONSTRAINT `authority_change_ck_site` CHECK (
        `site_key` REGEXP '^[a-z][a-z0-9_-]{2,63}$' AND `site_key` NOT REGEXP '[^a-z0-9_-]'),
    CONSTRAINT `authority_change_ck_device` CHECK (
        `device_key` REGEXP '^[a-z][a-z0-9_-]{2,63}$' AND `device_key` NOT REGEXP '[^a-z0-9_-]'),
    CONSTRAINT `authority_change_ck_payload` CHECK (
        OCTET_LENGTH(`change_payload`) BETWEEN 2 AND 4096
        AND JSON_VALID(`change_payload`) AND JSON_TYPE(`change_payload`) = 'OBJECT'),
    CONSTRAINT `authority_change_ck_hash` CHECK (BINARY `change_hash` = BINARY SHA2(`change_payload`, 256))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Immutable causal facts and original receipts. No dispatch or physical ACK.';

-- Heads are projections of facts; repository serializes even the first admission.
USE `hydrobox`;
CREATE TABLE `control_authority_heads` (
    `site_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `device_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `actuator_id` SMALLINT UNSIGNED NOT NULL,
    `change_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    PRIMARY KEY (`site_key`, `device_key`, `actuator_id`),
    CONSTRAINT `authority_head_fk_change` FOREIGN KEY
        (`change_uuid`, `site_key`, `device_key`, `actuator_id`)
        REFERENCES `control_authority_changes` (`change_uuid`, `site_key`, `device_key`, `actuator_id`)
        ON UPDATE RESTRICT ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Original command precondition, saved at creation even when MQTT is disabled.
-- Legacy v1 commands have NO row; never backfill them with today's head.
USE `hydrobox`;
CREATE TABLE `command_authority_preconditions` (
    `actuator_command_id` BIGINT UNSIGNED NOT NULL,
    `actuator_id` SMALLINT UNSIGNED NOT NULL,
    `site_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `device_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `change_uuid` CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `mode_key` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL DEFAULT 'automatic',
    PRIMARY KEY (`actuator_command_id`),
    CONSTRAINT `command_authority_fk_command` FOREIGN KEY (`actuator_command_id`, `actuator_id`)
        REFERENCES `actuator_commands` (`actuator_command_id`, `actuator_id`) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `command_authority_fk_change` FOREIGN KEY
        (`change_uuid`, `site_key`, `device_key`, `actuator_id`, `mode_key`)
        REFERENCES `control_authority_changes` (`change_uuid`, `site_key`, `device_key`, `actuator_id`, `mode_key`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `command_authority_ck_automatic` CHECK (`mode_key` = 'automatic')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Immutable original precondition; never recompute while publishing or reading.';

USE `hydrobox`;
DELIMITER $$
CREATE TRIGGER `authority_changes_bu_immutable` BEFORE UPDATE ON `control_authority_changes`
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'authority changes are immutable';
END$$
CREATE TRIGGER `authority_changes_bd_immutable` BEFORE DELETE ON `control_authority_changes`
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'authority changes are immutable';
END$$
CREATE TRIGGER `command_authority_bu_immutable` BEFORE UPDATE ON `command_authority_preconditions`
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'command preconditions are immutable';
END$$
CREATE TRIGGER `command_authority_bd_immutable` BEFORE DELETE ON `command_authority_preconditions`
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'command preconditions are immutable';
END$$
CREATE TRIGGER `command_authority_bi_central` BEFORE INSERT ON `command_authority_preconditions`
FOR EACH ROW BEGIN
    IF NOT EXISTS (SELECT 1 FROM actuator_commands WHERE actuator_command_id = NEW.actuator_command_id
        AND origin_key = 'central' AND command_key = 'set_state') THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'preconditions require a central set_state command';
    END IF;
END$$
CREATE TRIGGER `actuator_commands_bu_authority` BEFORE UPDATE ON `actuator_commands`
FOR EACH ROW BEGIN
    IF EXISTS (SELECT 1 FROM command_authority_preconditions WHERE actuator_command_id = OLD.actuator_command_id)
        AND (NOT (NEW.command_uuid <=> OLD.command_uuid)
        OR NOT (NEW.actuator_id <=> OLD.actuator_id)
        OR NOT (NEW.requested_by_user_id <=> OLD.requested_by_user_id)
        OR NOT (NEW.command_key <=> OLD.command_key)
        OR NOT (NEW.target_state <=> OLD.target_state)
        OR NOT (NEW.duration_ms <=> OLD.duration_ms)
        OR NOT (NEW.requested_at <=> OLD.requested_at)
        OR NOT (NEW.expires_at <=> OLD.expires_at)) THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644, MESSAGE_TEXT = 'fenced command intent is immutable';
    END IF;
END$$
DELIMITER ;

INSERT INTO schema_versions (version_number, version_key, description)
VALUES (9, 'core-v9-control-authority', 'Conserva autoridad causal y precondiciones originales sin activar despacho v2.');
