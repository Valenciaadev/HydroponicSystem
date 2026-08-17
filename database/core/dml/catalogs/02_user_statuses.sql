-- ============================================================
-- HydroBox DB v2
-- Catálogo: user_statuses
-- ============================================================

USE `hydrobox`;

INSERT INTO `user_statuses`
(
    `status_key`,
    `name`,
    `description`
)
VALUES
(
    'requested',
    'Solicitado',
    'Cuenta registrada que permanece pendiente de aprobación.'
),
(
    'active',
    'Activo',
    'Cuenta aprobada y habilitada para utilizar el sistema.'
),
(
    'inactive',
    'Inactivo',
    'Cuenta deshabilitada temporal o administrativamente.'
)
ON DUPLICATE KEY UPDATE
    `name` = VALUES(`name`),
    `description` = VALUES(`description`);
