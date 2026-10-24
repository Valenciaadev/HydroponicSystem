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
