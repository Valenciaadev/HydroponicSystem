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
