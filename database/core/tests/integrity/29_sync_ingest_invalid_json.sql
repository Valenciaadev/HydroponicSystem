-- Integrity Test: accepted event payload must be valid JSON

USE `hydrobox`;
START TRANSACTION;

INSERT INTO `sync_ingest_batches`
    (`batch_uuid`, `site_key`, `device_key`, `payload_version`,
     `event_count`, `request_hash`)
VALUES
    ('50000000-0000-4000-8000-000000000031', 'site_main', 'edge_main', 1,
     1, REPEAT('a', 64));

INSERT INTO `sync_ingest_events`
    (`sync_ingest_batch_id`, `event_uuid`, `site_key`, `device_key`,
     `source_sequence`, `event_type`, `payload_version`, `occurred_at`,
     `aggregate_type`, `aggregate_key`, `event_payload`, `event_hash`)
VALUES
    (LAST_INSERT_ID(), '50000000-0000-4000-8000-000000000032',
     'site_main', 'edge_main', 8, 'device.health_reported', 1,
     '2026-09-09 10:00:00.000000', 'device', 'edge_main', '{invalid',
     REPEAT('a', 64));
