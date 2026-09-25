USE `hydrobox`;
DELIMITER $$
CREATE TRIGGER `alert_events_bu_immutable`
BEFORE UPDATE ON `alert_events` FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644,
        MESSAGE_TEXT = 'alert_events are immutable';
END$$
CREATE TRIGGER `alert_events_bd_immutable`
BEFORE DELETE ON `alert_events` FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644,
        MESSAGE_TEXT = 'alert_events are immutable';
END$$
DELIMITER ;
