-- Integrity Test: accepted and rejected Sync v1 receipts

USE `hydrobox`;
START TRANSACTION;

INSERT INTO `sync_ingest_batches`
    (`batch_uuid`, `site_key`, `device_key`, `payload_version`,
     `event_count`, `request_hash`, `received_at`)
VALUES
    ('50000000-0000-4000-8000-000000000001', 'site_main', 'edge_main', 1,
     2, REPEAT('a', 64), '2026-09-09 10:00:00.000000');

SET @sync_batch_id = LAST_INSERT_ID();

INSERT INTO `sync_ingest_events`
    (`sync_ingest_batch_id`, `event_uuid`, `site_key`, `device_key`,
     `source_sequence`, `event_type`, `payload_version`, `occurred_at`,
     `aggregate_type`, `aggregate_key`, `correlation_uuid`,
     `causation_uuid`, `event_payload`, `event_hash`, `received_at`)
VALUES
    (@sync_batch_id, '50000000-0000-4000-8000-000000000002',
     'site_main', 'edge_main', 42, 'command.completed', 1,
     '2026-09-09 09:59:59.000000', 'command',
     '50000000-0000-4000-8000-000000000003',
     '50000000-0000-4000-8000-000000000003', NULL,
     '{"command_uuid":"50000000-0000-4000-8000-000000000003"}',
     REPEAT('b', 64), '2026-09-09 10:00:00.000000');

SET @sync_event_id = LAST_INSERT_ID();

INSERT INTO `sync_event_receipts`
    (`sync_ingest_batch_id`, `sync_ingest_event_id`, `event_uuid`,
     `site_key`, `device_key`, `event_hash`, `status_key`, `error_code`,
     `received_at`)
VALUES
    (@sync_batch_id, @sync_event_id,
     '50000000-0000-4000-8000-000000000002',
     'site_main', 'edge_main', REPEAT('b', 64), 'accepted', NULL,
     '2026-09-09 10:00:00.000000'),
    (@sync_batch_id, NULL,
     '50000000-0000-4000-8000-000000000004',
     'site_main', 'edge_main', REPEAT('c', 64), 'rejected',
     'sync.payload_invalid', '2026-09-09 10:00:00.000000');

SELECT CASE WHEN (SELECT COUNT(*) FROM `sync_ingest_batches`
                  WHERE `sync_ingest_batch_id` = @sync_batch_id) = 1
            THEN 'PASS' ELSE 'FAIL' END;

SELECT CASE WHEN (SELECT COUNT(*) FROM `sync_ingest_events`
                  WHERE `sync_ingest_event_id` = @sync_event_id
                    AND `source_sequence` = 42) = 1
            THEN 'PASS' ELSE 'FAIL' END;

SELECT CASE WHEN (SELECT COUNT(*) FROM `sync_event_receipts`
                  WHERE `sync_ingest_batch_id` = @sync_batch_id
                    AND `status_key` = 'accepted'
                    AND `sync_ingest_event_id` = @sync_event_id) = 1
            THEN 'PASS' ELSE 'FAIL' END;

SELECT CASE WHEN (SELECT COUNT(*) FROM `sync_event_receipts`
                  WHERE `sync_ingest_batch_id` = @sync_batch_id
                    AND `status_key` = 'rejected'
                    AND `sync_ingest_event_id` IS NULL
                    AND `error_code` = 'sync.payload_invalid') = 1
            THEN 'PASS' ELSE 'FAIL' END;

ROLLBACK;

SELECT CASE WHEN (SELECT COUNT(*) FROM `sync_ingest_batches`
                  WHERE `batch_uuid` =
                    '50000000-0000-4000-8000-000000000001') = 0
            THEN 'PASS' ELSE 'FAIL' END;
