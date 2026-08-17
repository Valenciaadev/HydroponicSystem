-- ============================================================
-- HydroBox DB v2
-- Integrity Test: sync outbox invalid JSON
-- ============================================================
--
-- ESTE TEST DEBE SER RECHAZADO POR MARIADB.
--
-- sync_outbox exige:
--   JSON_VALID(payload) = 1
--
-- Este evento contiene deliberadamente un payload inválido.
-- ============================================================

USE `hydrobox`;

START TRANSACTION;

INSERT INTO `sync_outbox`
(
    `event_uuid`,
    `event_type`,
    `aggregate_type`,
    `aggregate_key`,
    `source_key`,
    `payload_version`,
    `payload`,
    `occurred_at`,
    `status_key`,
    `attempt_count`,
    `next_attempt_at`
)
VALUES
(
    '00000000-0000-4000-8000-000000000702',
    'actuator.command.requested',
    'actuator_command',
    'test-command-702',
    'integrity_test',
    1,
    '{"command":"set_state","target_state":}',
    '2026-08-10 22:00:00.000000',
    'pending',
    0,
    '2026-08-10 22:00:00.000000'
);

ROLLBACK;
