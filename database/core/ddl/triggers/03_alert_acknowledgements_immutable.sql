USE `hydrobox`;
DELIMITER $$
CREATE TRIGGER `alert_acknowledgements_bu_immutable`
BEFORE UPDATE ON `alert_acknowledgements` FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644,
        MESSAGE_TEXT = 'alert_acknowledgements are immutable';
END$$
CREATE TRIGGER `alert_acknowledgements_bd_immutable`
BEFORE DELETE ON `alert_acknowledgements` FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 1644,
        MESSAGE_TEXT = 'alert_acknowledgements are immutable';
END$$
DELIMITER ;
