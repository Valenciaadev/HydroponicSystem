-- Integrity Test: accepted receipt requires its accepted event

USE `hydrobox`;
START TRANSACTION;

INSERT INTO `sync_ingest_batches`
    (`batch_uuid`, `site_key`, `device_key`, `payload_version`,
     `event_count`, `request_hash`)
VALUES
    ('50000000-0000-4000-8000-000000000041', 'site_main', 'edge_main', 1,
     1, REPEAT('a', 64));

INSERT INTO `sync_event_receipts`
    (`sync_ingest_batch_id`, `sync_ingest_event_id`, `event_uuid`,
     `site_key`, `device_key`, `event_hash`, `status_key`, `error_code`)
VALUES
    (LAST_INSERT_ID(), NULL, '50000000-0000-4000-8000-000000000042',
     'site_main', 'edge_main', REPEAT('a', 64), 'accepted', NULL);
