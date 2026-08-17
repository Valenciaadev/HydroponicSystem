-- ============================================================
-- HydroBox DB v2
-- Seed: versión inicial del esquema Core
-- ============================================================
--
-- Las versiones del esquema son históricas e inmutables.
-- Este INSERT es deliberadamente estricto: una versión ya
-- existente no debe actualizarse silenciosamente.
-- ============================================================

USE `hydrobox`;

INSERT INTO `schema_versions`
(
    `version_number`,
    `version_key`,
    `description`
)
VALUES
(
    1,
    'core-v2-initial',
    'Versión inicial del esquema Core de HydroBox v2.'
);
