-- Core v7 -> v8. Additive; existing commands stay central, no inferred actors.
-- Explicit deployment only. MariaDB DDL is not transactionally rollbackable.
USE `hydrobox`;
ALTER TABLE `actuator_commands`
    ADD COLUMN `origin_key` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin
        NOT NULL DEFAULT 'central',
    ADD CONSTRAINT `actuator_commands_uq_id_origin`
        UNIQUE (`actuator_command_id`, `origin_key`),
    ADD CONSTRAINT `actuator_commands_ck_origin`
        CHECK (`origin_key` IN ('central', 'edge_local'));

-- Core v8: one immutable provenance + successful registration receipt per command.
-- No execution status here: registered is NOT sent/ACK. Actor stays in the
-- canonical, contract-validated body; no invented Core user or credential.
USE `hydrobox`;

CREATE TABLE `local_command_registrations` (
    `actuator_command_id` BIGINT UNSIGNED NOT NULL,
    `origin_key` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin
        NOT NULL DEFAULT 'edge_local',
    `site_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `device_key` VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `intent_hash` CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `intent_payload` TEXT CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    `registered_at` DATETIME(3) NOT NULL,
    CONSTRAINT `local_command_registrations_pk` PRIMARY KEY (`actuator_command_id`),
    CONSTRAINT `local_command_registrations_fk_origin`
        FOREIGN KEY (`actuator_command_id`, `origin_key`)
        REFERENCES `actuator_commands` (`actuator_command_id`, `origin_key`)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT `local_command_registrations_ck_origin`
        CHECK (`origin_key` = 'edge_local'),
    CONSTRAINT `local_command_registrations_ck_site`
        CHECK (`site_key` REGEXP '^[a-z][a-z0-9_-]{2,63}$' AND `site_key` NOT REGEXP '[^a-z0-9_-]'),
    CONSTRAINT `local_command_registrations_ck_device`
        CHECK (`device_key` REGEXP '^[a-z][a-z0-9_-]{2,63}$' AND `device_key` NOT REGEXP '[^a-z0-9_-]'),
    CONSTRAINT `local_command_registrations_ck_payload`
        CHECK (OCTET_LENGTH(`intent_payload`) BETWEEN 2 AND 4096
            AND JSON_VALID(`intent_payload`)
            AND JSON_TYPE(`intent_payload`) = 'OBJECT'),
    CONSTRAINT `local_command_registrations_ck_hash`
        CHECK (BINARY `intent_hash` = BINARY SHA2(`intent_payload`, 256)),
    KEY `local_command_registrations_ix_device_registered`
        (`site_key`, `device_key`, `registered_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='Immutable local intent provenance and registration receipt; never a dispatch queue.';

USE `hydrobox`;
DELIMITER $$
CREATE TRIGGER `local_command_registrations_bu_immutable`
BEFORE UPDATE ON `local_command_registrations`
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644,
        MESSAGE_TEXT = 'local_command_registrations are immutable';
END$$
CREATE TRIGGER `local_command_registrations_bd_immutable`
BEFORE DELETE ON `local_command_registrations`
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644,
        MESSAGE_TEXT = 'local_command_registrations are immutable';
END$$
CREATE TRIGGER `actuator_commands_bu_origin`
BEFORE UPDATE ON `actuator_commands`
FOR EACH ROW
BEGIN
    IF NOT (NEW.`origin_key` <=> OLD.`origin_key`) THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644,
            MESSAGE_TEXT = 'actuator_commands origin is immutable';
    END IF;
    -- Evidence may advance status, but cannot rewrite the admitted local intent.
    IF OLD.`origin_key` = 'edge_local' AND (
        NOT (NEW.`command_uuid` <=> OLD.`command_uuid`)
        OR NOT (NEW.`actuator_id` <=> OLD.`actuator_id`)
        OR NOT (NEW.`requested_by_user_id` <=> OLD.`requested_by_user_id`)
        OR NOT (NEW.`command_key` <=> OLD.`command_key`)
        OR NOT (NEW.`target_state` <=> OLD.`target_state`)
        OR NOT (NEW.`duration_ms` <=> OLD.`duration_ms`)
        OR NOT (NEW.`requested_at` <=> OLD.`requested_at`)
        OR NOT (NEW.`expires_at` <=> OLD.`expires_at`)
    ) THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644,
            MESSAGE_TEXT = 'local command intent is immutable';
    END IF;
END$$
DELIMITER ;


INSERT INTO `schema_versions` (`version_number`, `version_key`, `description`)
VALUES (8, 'core-v8-local-command-receipts',
    'Separa origen de órdenes y conserva registro local inmutable sin despacho.');
