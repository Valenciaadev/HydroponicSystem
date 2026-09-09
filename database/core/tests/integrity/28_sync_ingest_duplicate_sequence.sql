-- Integrity Test: source_sequence is unique per site/device

USE `hydrobox`;
START TRANSACTION;

INSERT INTO `sync_ingest_batches`
    (`batch_uuid`, `site_key`, `device_key`, `payload_version`,
     `event_count`, `request_hash`)
VALUES
    ('50000000-0000-4000-8000-000000000021', 'site_main', 'edge_main', 1,
     2, REPEAT('a', 64));

SET @sync_batch_id = LAST_INSERT_ID();

INSERT INTO `sync_ingest_events`
    (`sync_ingest_batch_id`, `event_uuid`, `site_key`, `device_key`,
     `source_sequence`, `event_type`, `payload_version`, `occurred_at`,
     `aggregate_type`, `aggregate_key`, `event_payload`, `event_hash`)
VALUES
    (@sync_batch_id, '50000000-0000-4000-8000-000000000022',
     'site_main', 'edge_main', 7, 'device.health_reported', 1,
     '2026-09-09 10:00:00.000000', 'device', 'edge_main', '{}',
     REPEAT('a', 64)),
    (@sync_batch_id, '50000000-0000-4000-8000-000000000023',
     'site_main', 'edge_main', 7, 'device.health_reported', 1,
     '2026-09-09 10:00:01.000000', 'device', 'edge_main', '{}',
     REPEAT('b', 64));
