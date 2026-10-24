-- ============================================================
-- HydroBox DB v2
-- Tabla: actuator_commands
-- ============================================================
--
-- Historial durable de órdenes enviadas a los actuadores.
--
-- command_key:
--
--   set_state
--      Solicita establecer un estado lógico permanente.
--      Requiere target_state.
--
--   run_for
--      Solicita ejecutar temporalmente un actuador.
--      Requiere duration_ms.
--
-- status_key:
--
--   pending       Orden registrada, todavía no enviada.
--   sent          Orden transmitida al Edge/hardware.
--   acknowledged  Ejecución confirmada.
--   failed        Falló la ejecución.
--   expired       La orden perdió vigencia antes de ejecutarse.
--
-- requested_by_user_id puede ser NULL para órdenes automáticas.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `actuator_commands` (
    `actuator_command_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `command_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `actuator_id` SMALLINT UNSIGNED NOT NULL,

    `requested_by_user_id` BIGINT UNSIGNED NULL,

    `command_key` VARCHAR(32) NOT NULL,

    `target_state` TINYINT UNSIGNED NULL,
    `duration_ms` INT UNSIGNED NULL,

    `status_key` VARCHAR(20) NOT NULL DEFAULT 'pending',

    -- edge_local is historical evidence, NEVER a central dispatch candidate.
    `origin_key` VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin
        NOT NULL DEFAULT 'central',

    `requested_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `sent_at` DATETIME(6) NULL,
    `acknowledged_at` DATETIME(6) NULL,
    `failed_at` DATETIME(6) NULL,
    `expires_at` DATETIME(6) NULL,

    `error_message` VARCHAR(500) NULL,

    CONSTRAINT `actuator_commands_pk`
        PRIMARY KEY (`actuator_command_id`),

    CONSTRAINT `actuator_commands_uq_command_uuid`
        UNIQUE (`command_uuid`),

    CONSTRAINT `actuator_commands_uq_id_actuator`
        UNIQUE (`actuator_command_id`, `actuator_id`),

    CONSTRAINT `actuator_commands_uq_id_origin`
        UNIQUE (`actuator_command_id`, `origin_key`),

    CONSTRAINT `actuator_commands_uq_id_uuid_actuator`
        UNIQUE (`actuator_command_id`, `command_uuid`, `actuator_id`),

    CONSTRAINT `actuator_commands_fk_actuator`
        FOREIGN KEY (`actuator_id`)
        REFERENCES `actuators` (`actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `actuator_commands_fk_requested_by_user`
        FOREIGN KEY (`requested_by_user_id`)
        REFERENCES `users` (`id`)
        ON UPDATE RESTRICT
        ON DELETE SET NULL,

    CONSTRAINT `actuator_commands_ck_command`
        CHECK (
            (
                `command_key` = 'set_state'
                AND `target_state` IN (0, 1)
                AND `duration_ms` IS NULL
            )
            OR
            (
                `command_key` = 'run_for'
                AND `target_state` IS NULL
                AND `duration_ms` IS NOT NULL
                AND `duration_ms` > 0
            )
        ),

    CONSTRAINT `actuator_commands_ck_status`
        CHECK (
            `status_key`
            IN (
                'pending',
                'sent',
                'acknowledged',
                'failed',
                'expired'
            )
        ),

    CONSTRAINT `actuator_commands_ck_origin`
        CHECK (`origin_key` IN ('central', 'edge_local')),

    CONSTRAINT `actuator_commands_ck_sent_at`
        CHECK (
            `sent_at` IS NULL
            OR `sent_at` >= `requested_at`
        ),

    CONSTRAINT `actuator_commands_ck_acknowledged_at`
        CHECK (
            `acknowledged_at` IS NULL
            OR `acknowledged_at` >= `requested_at`
        ),

    CONSTRAINT `actuator_commands_ck_failed_at`
        CHECK (
            `failed_at` IS NULL
            OR `failed_at` >= `requested_at`
        ),

    CONSTRAINT `actuator_commands_ck_expires_at`
        CHECK (
            `expires_at` IS NULL
            OR `expires_at` >= `requested_at`
        ),

    KEY `actuator_commands_ix_actuator_requested`
        (`actuator_id`, `requested_at`),

    KEY `actuator_commands_ix_status_requested`
        (`status_key`, `requested_at`),

    KEY `actuator_commands_ix_user_requested`
        (`requested_by_user_id`, `requested_at`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Órdenes de control enviadas a los actuadores de HydroBox.';
