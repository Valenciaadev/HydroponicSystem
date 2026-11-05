-- ============================================================
-- HydroBox DB v2
-- Seed: historial de versiones del esquema Core
-- ============================================================
--
-- Las versiones del esquema son históricas e inmutables.
--
-- Una instalación fresca del esquema actual registra todas
-- las versiones Core que ya forman parte de dicha instalación.
--
-- Este INSERT es deliberadamente estricto: las versiones ya
-- existentes no deben actualizarse silenciosamente.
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
),
(
    2,
    'core-v2-single-active-cycle',
    'Garantiza un único ciclo de cultivo activo en HydroBox.'
),
(
    3,
    'core-v3-automation-scheduling',
    'Agrega reglas, calendarios y ejecuciones de Automation.'
),
(
    4,
    'core-v4-api-control-intents',
    'Agrega versionado Automation e intenciones durables de dosificación.'
),
(
    5,
    'core-v5-sync-ingest',
    'Agrega batches, event log y receipts durables para Sync v1.'
),
(
    6,
    'core-v6-alerts-notifications',
    'Agrega incidentes, eventos, ACK humano e intentos de notificación.'
),
(
    7,
    'core-v7-smart-rules',
    'Agrega definiciones versionadas de Smart Rules deterministas.'
),
(
    8,
    'core-v8-local-command-receipts',
    'Separa origen de órdenes y conserva registro local inmutable sin despacho.'
),
(
    9,
    'core-v9-control-authority',
    'Conserva autoridad causal y precondiciones originales sin activar despacho v2.'
),
(
    10,
    'core-v10-command-rejections',
    'Admite rechazos previos al despacho en Sync sin inventar evidencia física.'
),
(
    11,
    'core-v11-automation-omissions',
    'Admite Sync v2 e historial lógico de omisiones sin órdenes ni ACK físicos.'
),
(
    12,
    'core-v12-timed-omissions',
    'Admite historial temporizado de omisiones y conflictos sin crear evidencia física.'
);
