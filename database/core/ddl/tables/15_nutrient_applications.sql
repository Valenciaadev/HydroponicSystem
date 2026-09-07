-- ============================================================
-- HydroBox DB v2
-- Tabla: nutrient_applications
-- ============================================================
--
-- Registro histórico de aplicaciones reales de nutrientes.
--
-- application_uuid:
--   Identificador estable del evento para idempotencia y
--   futura sincronización offline.
--
-- nutrient_id + actuator_id:
--   La FK compuesta garantiza que el nutriente solamente pueda
--   ser registrado utilizando su actuador de dosificación
--   asignado.
--
-- crop_cycle_id:
--   Puede ser NULL cuando no exista un ciclo activo asociado.
--
-- requested_by_user_id:
--   Puede ser NULL para aplicaciones automáticas.
--
-- applied_at:
--   Momento real de aplicación del nutriente.
--
-- recorded_at:
--   Momento en el que la DB recibió el registro.
-- ============================================================

USE `hydrobox`;

CREATE TABLE `nutrient_applications` (
    `nutrient_application_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    `application_uuid` CHAR(36)
        CHARACTER SET ascii
        COLLATE ascii_bin
        NOT NULL,

    `nutrient_id` SMALLINT UNSIGNED NOT NULL,
    `actuator_id` SMALLINT UNSIGNED NOT NULL,

    `crop_cycle_id` BIGINT UNSIGNED NULL,

    `requested_by_user_id` BIGINT UNSIGNED NULL,

    `amount_ml` DECIMAL(10,3) NOT NULL,

    `evidence_basis` VARCHAR(32) NULL,

    `applied_at` DATETIME(6) NOT NULL,

    `recorded_at` DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    `notes` VARCHAR(500) NULL,

    CONSTRAINT `nutrient_applications_pk`
        PRIMARY KEY (`nutrient_application_id`),

    CONSTRAINT `nutrient_applications_uq_application_uuid`
        UNIQUE (`application_uuid`),

    CONSTRAINT `nutrient_applications_uq_id_nutrient_actuator`
        UNIQUE (
            `nutrient_application_id`,
            `nutrient_id`,
            `actuator_id`
        ),

    CONSTRAINT `nutrient_applications_fk_nutrient_actuator`
        FOREIGN KEY (`nutrient_id`, `actuator_id`)
        REFERENCES `nutrients`
            (`nutrient_id`, `dosing_actuator_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `nutrient_applications_fk_crop_cycle`
        FOREIGN KEY (`crop_cycle_id`)
        REFERENCES `crop_cycles` (`crop_cycle_id`)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT `nutrient_applications_fk_requested_by_user`
        FOREIGN KEY (`requested_by_user_id`)
        REFERENCES `users` (`id`)
        ON UPDATE RESTRICT
        ON DELETE SET NULL,

    CONSTRAINT `nutrient_applications_ck_amount_ml`
        CHECK (`amount_ml` > 0),

    CONSTRAINT `nutrient_applications_ck_evidence_basis`
        CHECK (
            `evidence_basis` IS NULL
            OR `evidence_basis` IN ('output_applied', 'feedback_verified')
        ),

    KEY `nutrient_applications_ix_applied_at`
        (`applied_at`),

    KEY `nutrient_applications_ix_nutrient_applied`
        (`nutrient_id`, `applied_at`),

    KEY `nutrient_applications_ix_actuator_applied`
        (`actuator_id`, `applied_at`),

    KEY `nutrient_applications_ix_cycle_applied`
        (`crop_cycle_id`, `applied_at`),

    KEY `nutrient_applications_ix_user_applied`
        (`requested_by_user_id`, `applied_at`)
)
ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Historial de aplicaciones de nutrientes de HydroBox.';
