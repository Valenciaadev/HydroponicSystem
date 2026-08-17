-- ============================================================
-- HydroBox DB v2
-- Tabla: actuator_states
-- ============================================================
--
-- Estado operacional actual de cada actuador.
--
-- desired_state:
--   Estado lógico solicitado por HydroBox.
--
-- reported_state:
--   Último estado confirmado por la capa Edge/hardware.
--   NULL significa que todavía no existe confirmación física.
--
-- availability_key:
--   unknown = todavía no se conoce disponibilidad
--   online  = actuador/hardware disponible
--   offline = actuador/hardware no disponible
--
-- La tabla mantiene una sola fila por actuador.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `actuator_states` (
    `actuator_id` SMALLINT UNSIGNED NOT NULL,

    `desired_state` TINYINT UNSIGNED NOT NULL DEFAULT 0,
    `reported_state` TINYINT UNSIGNED NULL,

    `availability_key` VARCHAR(16) NOT NULL DEFAULT 'unknown',

    `desired_changed_at` DATETIME(6) NULL,
    `reported_at` DATETIME(6) NULL,
    `last_seen_at` DATETIME(6) NULL,

    `updated_at` DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),

    CONSTRAINT `actuator_states_pk`
        PRIMARY KEY (`actuator_id`),

    CONSTRAINT `actuator_states_fk_actuator`
        FOREIGN KEY (`actuator_id`)
        REFERENCES `actuators` (`actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE CASCADE,

    CONSTRAINT `actuator_states_ck_desired_state`
        CHECK (`desired_state` IN (0, 1)),

    CONSTRAINT `actuator_states_ck_reported_state`
        CHECK (
            `reported_state` IS NULL
            OR `reported_state` IN (0, 1)
        ),

    CONSTRAINT `actuator_states_ck_availability`
        CHECK (
            `availability_key`
            IN ('unknown', 'online', 'offline')
        ),

    CONSTRAINT `actuator_states_ck_reported_at`
        CHECK (
            `reported_at` IS NULL
            OR `last_seen_at` IS NULL
            OR `reported_at` <= `last_seen_at`
        )
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Estado operacional actual de los actuadores de HydroBox.';
