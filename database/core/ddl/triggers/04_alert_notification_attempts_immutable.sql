USE `hydrobox`;
DELIMITER $$
CREATE TRIGGER `alert_notification_attempts_bu_immutable`
BEFORE UPDATE ON `alert_notification_attempts` FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644,
        MESSAGE_TEXT = 'alert_notification_attempts are immutable';
END$$
CREATE TRIGGER `alert_notification_attempts_bd_immutable`
BEFORE DELETE ON `alert_notification_attempts` FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644,
        MESSAGE_TEXT = 'alert_notification_attempts are immutable';
END$$
DELIMITER ;
