-- ============================================================
-- HydroBox DB v2
-- Catálogo: roles
-- ============================================================

USE `hydrobox`;

INSERT INTO `roles`
(
    `role_key`,
    `name`,
    `description`
)
VALUES
(
    'administrator',
    'Administrador',
    'Usuario con permisos administrativos y de configuración del sistema.'
),
(
    'operator',
    'Operador',
    'Usuario operativo con acceso a las funciones autorizadas del sistema.'
)
ON DUPLICATE KEY UPDATE
    `name` = VALUES(`name`),
    `description` = VALUES(`description`);
