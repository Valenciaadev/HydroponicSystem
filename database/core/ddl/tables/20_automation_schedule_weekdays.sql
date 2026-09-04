-- ============================================================
-- HydroBox DB v3
-- Tabla: automation_schedule_weekdays
-- ============================================================
--
-- Días ISO de un schedule weekdays: 1=lunes ... 7=domingo.
-- La capa Service garantiza que solo schedules weekdays tengan filas
-- y que cuenten con al menos un día.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `automation_schedule_weekdays` (
    `automation_schedule_id` BIGINT UNSIGNED NOT NULL,
    `iso_weekday` TINYINT UNSIGNED NOT NULL,

    CONSTRAINT `automation_schedule_weekdays_pk`
        PRIMARY KEY (`automation_schedule_id`, `iso_weekday`),

    CONSTRAINT `automation_schedule_weekdays_fk_schedule`
        FOREIGN KEY (`automation_schedule_id`)
        REFERENCES `automation_schedules` (`automation_schedule_id`)
        ON UPDATE RESTRICT
        ON DELETE CASCADE,

    CONSTRAINT `automation_schedule_weekdays_ck_iso_weekday`
        CHECK (`iso_weekday` BETWEEN 1 AND 7)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Días ISO seleccionados para calendarios weekdays.';
