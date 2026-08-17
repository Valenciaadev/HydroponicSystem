-- ============================================================
-- HydroBox DB v2
-- Integrity Test: synced status requires synced_at
-- ============================================================
--
-- ESTE TEST DEBE SER RECHAZADO POR MARIADB.
--
-- sync_outbox exige coherencia entre:
--
--   status_key = 'synced'
--   synced_at IS NOT NULL
--
-- Este test intenta registrar deliberadamente:
--
--   status_key = 'synced'
--   synced_at  = NULL
--
-- Se espera ERROR 4025.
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
    `next_attempt_at`,
    `last_attempt_at`,
    `synced_at`,
    `last_error`
)
VALUES
(
    '00000000-0000-4000-8000-000000000704',
    'measurement.captured',
    'measurement_batch',
    'test-measurement-704',
    'integrity_test',
    1,
    '{"measurement_batch_id":704}',
    '2026-08-10 22:10:00.000000',
    'synced',
    1,
    '2026-08-10 22:10:00.000000',
    '2026-08-10 22:10:01.000000',
    NULL,
    NULL
);

ROLLBACK;
