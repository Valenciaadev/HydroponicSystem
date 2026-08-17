-- ============================================================
-- HydroBox DB v2
-- Integrity Test: sync outbox valid workflow
-- ============================================================
--
-- Verifica:
--   1. Un evento con JSON válido pueda registrarse.
--   2. El estado inicial sea pending.
--   3. Pueda pasar por:
--        pending
--        -> processing
--        -> error
--        -> processing
--        -> synced
--   4. attempt_count refleje los dos intentos.
--   5. synced_at exista únicamente cuando status_key = synced.
--   6. El ROLLBACK elimine completamente el evento.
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
    '00000000-0000-4000-8000-000000000701',
    'actuator.command.requested',
    'actuator_command',
    'test-command-701',
    'integrity_test',
    1,
    '{"command":"set_state","target_state":1}',
    '2026-08-10 21:50:00.000000',
    'pending',
    0,
    '2026-08-10 21:50:00.000000'
);

SET @test_outbox_id = LAST_INSERT_ID();

SELECT
    CASE
        WHEN EXISTS
        (
            SELECT 1
            FROM `sync_outbox`
            WHERE `sync_outbox_id` = @test_outbox_id
              AND `status_key` = 'pending'
              AND `attempt_count` = 0
              AND `synced_at` IS NULL
              AND JSON_VALID(`payload`) = 1
        )
        THEN 'PASS'
        ELSE 'FAIL'
    END AS `pending_test`;

UPDATE `sync_outbox`
SET
    `status_key` = 'processing',
    `attempt_count` = 1,
    `last_attempt_at` = '2026-08-10 21:50:01.000000'
WHERE `sync_outbox_id` = @test_outbox_id;

UPDATE `sync_outbox`
SET
    `status_key` = 'error',
    `next_attempt_at` = '2026-08-10 21:55:00.000000',
    `last_error` = 'Simulated synchronization failure'
WHERE `sync_outbox_id` = @test_outbox_id;

SELECT
    CASE
        WHEN EXISTS
        (
            SELECT 1
            FROM `sync_outbox`
            WHERE `sync_outbox_id` = @test_outbox_id
              AND `status_key` = 'error'
              AND `attempt_count` = 1
              AND `last_attempt_at` =
                    '2026-08-10 21:50:01.000000'
              AND `next_attempt_at` =
                    '2026-08-10 21:55:00.000000'
              AND `last_error` IS NOT NULL
              AND `synced_at` IS NULL
        )
        THEN 'PASS'
        ELSE 'FAIL'
    END AS `retry_error_test`;

UPDATE `sync_outbox`
SET
    `status_key` = 'processing',
    `attempt_count` = 2,
    `last_attempt_at` = '2026-08-10 21:55:00.000000'
WHERE `sync_outbox_id` = @test_outbox_id;

UPDATE `sync_outbox`
SET
    `status_key` = 'synced',
    `synced_at` = '2026-08-10 21:55:02.000000',
    `last_error` = NULL
WHERE `sync_outbox_id` = @test_outbox_id;

SELECT
    CASE
        WHEN EXISTS
        (
            SELECT 1
            FROM `sync_outbox`
            WHERE `sync_outbox_id` = @test_outbox_id
              AND `status_key` = 'synced'
              AND `attempt_count` = 2
              AND `last_attempt_at` =
                    '2026-08-10 21:55:00.000000'
              AND `synced_at` =
                    '2026-08-10 21:55:02.000000'
              AND `last_error` IS NULL
              AND JSON_VALID(`payload`) = 1
        )
        THEN 'PASS'
        ELSE 'FAIL'
    END AS `synced_test`;

ROLLBACK;

SELECT
    CASE
        WHEN NOT EXISTS
        (
            SELECT 1
            FROM `sync_outbox`
            WHERE `event_uuid` =
                '00000000-0000-4000-8000-000000000701'
        )
        THEN 'PASS'
        ELSE 'FAIL'
    END AS `rollback_test`;
