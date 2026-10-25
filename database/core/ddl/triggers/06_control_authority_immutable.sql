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
