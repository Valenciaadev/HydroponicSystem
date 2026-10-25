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
