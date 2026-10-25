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
