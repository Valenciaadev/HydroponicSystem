-- ============================================================
-- HydroBox DB v5
-- Trigger: sync_event_receipts_immutable
-- ============================================================
-- Los receipts Sync son terminales. Un retry devuelve el receipt original y
-- nunca cambia accepted/rejected, identidad, hash ni timestamp.
-- ============================================================

USE `hydrobox`;

DELIMITER $$

CREATE TRIGGER `sync_event_receipts_bu_immutable`
BEFORE UPDATE ON `sync_event_receipts`
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MYSQL_ERRNO = 1644,
            MESSAGE_TEXT = 'sync_event_receipts are immutable';
END$$

DELIMITER ;
