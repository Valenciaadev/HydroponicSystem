-- Integrity Test: batch_uuid is an idempotency identity

USE `hydrobox`;
START TRANSACTION;

INSERT INTO `sync_ingest_batches`
    (`batch_uuid`, `site_key`, `device_key`, `payload_version`,
     `event_count`, `request_hash`)
VALUES
    ('50000000-0000-4000-8000-000000000011', 'site_main', 'edge_main', 1,
     1, REPEAT('a', 64));

INSERT INTO `sync_ingest_batches`
    (`batch_uuid`, `site_key`, `device_key`, `payload_version`,
     `event_count`, `request_hash`)
VALUES
    ('50000000-0000-4000-8000-000000000011', 'site_main', 'edge_main', 1,
     1, REPEAT('b', 64));
