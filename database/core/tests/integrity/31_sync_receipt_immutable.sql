-- Integrity Test: terminal receipts cannot be updated

USE `hydrobox`;
START TRANSACTION;

INSERT INTO `sync_ingest_batches`
    (`batch_uuid`, `site_key`, `device_key`, `payload_version`,
     `event_count`, `request_hash`)
VALUES
    ('50000000-0000-4000-8000-000000000051', 'site_main', 'edge_main', 1,
     1, REPEAT('a', 64));

SET @sync_batch_id = LAST_INSERT_ID();

INSERT INTO `sync_event_receipts`
    (`sync_ingest_batch_id`, `sync_ingest_event_id`, `event_uuid`,
     `site_key`, `device_key`, `event_hash`, `status_key`, `error_code`)
VALUES
    (@sync_batch_id, NULL, '50000000-0000-4000-8000-000000000052',
     'site_main', 'edge_main', REPEAT('a', 64), 'rejected',
     'sync.payload_invalid');

UPDATE `sync_event_receipts`
SET `error_code` = 'sync.identity_mismatch'
WHERE `event_uuid` = '50000000-0000-4000-8000-000000000052';
