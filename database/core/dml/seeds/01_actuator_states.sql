-- ============================================================
-- HydroBox DB v2
-- Seed: estado inicial de actuadores
-- ============================================================
--
-- Cada actuador comienza solicitando su safe_state.
--
-- reported_state permanece NULL porque al instalar la DB
-- todavía no existe confirmación física del dispositivo.
--
-- availability_key permanece 'unknown' hasta recibir contacto
-- desde la capa Edge.
-- ============================================================

USE `hydrobox`;

INSERT INTO `actuator_states`
(
    `actuator_id`,
    `desired_state`,
    `reported_state`,
    `availability_key`
)
SELECT
    `actuator_id`,
    `safe_state`,
    NULL,
    'unknown'
FROM `actuators`
ON DUPLICATE KEY UPDATE
    `desired_state` = VALUES(`desired_state`);
