-- ============================================================
-- HydroBox DB v2
-- Integrity Test: sync outbox duplicate event UUID
-- ============================================================
--
-- ESTE TEST DEBE SER RECHAZADO POR MARIADB.
--
-- event_uuid debe ser único.
--
-- El primer INSERT es válido.
-- El segundo reutiliza deliberadamente el mismo UUID.
--
-- Se espera ERROR 1062.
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
    '00000000-0000-4000-8000-000000000703',
    'measurement.captured',
    'measurement_batch',
    'test-measurement-703',
    'integrity_test',
    1,
    '{"measurement_batch_id":703}',
    '2026-08-10 22:05:00.000000',
    'pending',
    0,
    '2026-08-10 22:05:00.000000'
);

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
    '00000000-0000-4000-8000-000000000703',
    'measurement.captured',
    'measurement_batch',
    'test-measurement-703-duplicate',
    'integrity_test',
    1,
    '{"measurement_batch_id":704}',
    '2026-08-10 22:05:01.000000',
    'pending',
    0,
    '2026-08-10 22:05:01.000000'
);

ROLLBACK;
