-- ============================================================
-- HydroBox DB v2
-- Tabla: sync_outbox
-- ============================================================
--
-- Cola durable de eventos pendientes de sincronización.
--
-- Esta tabla implementa el patrón Transactional Outbox:
-- una operación de dominio y su evento de sincronización podrán
-- guardarse dentro de la misma transacción local.
--
-- event_uuid:
--   Identificador estable del evento. Permite idempotencia
--   durante reintentos de sincronización.
--
-- event_type:
--   Tipo lógico de evento.
--   Ejemplos futuros:
--     telemetry.measurement_captured
--     actuator.command_requested
--     nutrient.applied
--
-- aggregate_type / aggregate_key:
--   Identifican el recurso de dominio al que pertenece el evento.
--
-- source_key:
--   Productor lógico del evento.
--   Ejemplos futuros:
--     desktop
--     edge
--     web
--
-- payload:
--   Representación JSON del evento.
--
-- payload_version:
--   Versión del contrato del payload, independiente de la
--   versión general del esquema de base de datos.
--
-- status_key:
--   pending     = esperando procesamiento
--   processing  = siendo procesado
--   synced      = confirmado durablemente por destino
--   error       = último intento falló; puede reintentarse
--
-- Los registros sincronizados NO se eliminan inmediatamente.
-- La política de retención se definirá posteriormente.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `sync_outbox` (
    `sync_outbox_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `event_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `event_type` VARCHAR(64) NOT NULL,

    `aggregate_type` VARCHAR(64) NOT NULL,
    `aggregate_key` VARCHAR(100) NOT NULL,

    `source_key` VARCHAR(32) NOT NULL,

    `payload_version` SMALLINT UNSIGNED NOT NULL DEFAULT 1,

    `payload` LONGTEXT NOT NULL,

    `occurred_at` DATETIME(6) NOT NULL,

    `status_key` VARCHAR(16) NOT NULL DEFAULT 'pending',

    `attempt_count` INT UNSIGNED NOT NULL DEFAULT 0,

    `next_attempt_at` DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    `last_attempt_at` DATETIME(6) NULL,

    `synced_at` DATETIME(6) NULL,

    `last_error` VARCHAR(1000) NULL,

    `created_at` DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    `updated_at` DATETIME(6) NULL
        DEFAULT NULL
        ON UPDATE CURRENT_TIMESTAMP(6),

    CONSTRAINT `sync_outbox_pk`
        PRIMARY KEY (`sync_outbox_id`),

    CONSTRAINT `sync_outbox_uq_event_uuid`
        UNIQUE (`event_uuid`),

    CONSTRAINT `sync_outbox_ck_event_type`
        CHECK (
            CHAR_LENGTH(TRIM(`event_type`)) > 0
        ),

    CONSTRAINT `sync_outbox_ck_aggregate_type`
        CHECK (
            CHAR_LENGTH(TRIM(`aggregate_type`)) > 0
        ),

    CONSTRAINT `sync_outbox_ck_aggregate_key`
        CHECK (
            CHAR_LENGTH(TRIM(`aggregate_key`)) > 0
        ),

    CONSTRAINT `sync_outbox_ck_source_key`
        CHECK (
            CHAR_LENGTH(TRIM(`source_key`)) > 0
        ),

    CONSTRAINT `sync_outbox_ck_payload_version`
        CHECK (`payload_version` > 0),

    CONSTRAINT `sync_outbox_ck_payload_json`
        CHECK (JSON_VALID(`payload`)),

    CONSTRAINT `sync_outbox_ck_status`
        CHECK (
            `status_key`
            IN (
                'pending',
                'processing',
                'synced',
                'error'
            )
        ),

    CONSTRAINT `sync_outbox_ck_synced_state`
        CHECK (
            (
                `status_key` = 'synced'
                AND `synced_at` IS NOT NULL
            )
            OR
            (
                `status_key` <> 'synced'
                AND `synced_at` IS NULL
            )
        ),

    KEY `sync_outbox_ix_status_next_attempt`
        (`status_key`, `next_attempt_at`, `sync_outbox_id`),

    KEY `sync_outbox_ix_aggregate`
        (`aggregate_type`, `aggregate_key`),

    KEY `sync_outbox_ix_event_type_occurred`
        (`event_type`, `occurred_at`),

    KEY `sync_outbox_ix_source_occurred`
        (`source_key`, `occurred_at`),

    KEY `sync_outbox_ix_occurred_at`
        (`occurred_at`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Cola durable de eventos para sincronización de HydroBox.';
