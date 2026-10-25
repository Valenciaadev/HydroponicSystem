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
