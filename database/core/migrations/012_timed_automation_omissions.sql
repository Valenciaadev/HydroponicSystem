-- Core v11 -> v12. Explicit timed omission payload, no physical command or ACK.
-- Apply only through an authorized deployment; test on isolated MariaDB first.
USE `hydrobox`;

ALTER TABLE `sync_ingest_events`
    DROP CONSTRAINT `sync_ingest_events_ck_payload_version`,
    ADD CONSTRAINT `sync_ingest_events_ck_payload_version` CHECK (
        `payload_version` = 1
        OR (`payload_version` = 2 AND `event_type` = 'automation.occurrence_omitted')
    );

INSERT INTO `schema_versions` (`version_number`, `version_key`, `description`)
VALUES (12, 'core-v12-timed-omissions',
    'Admite historial temporizado de omisiones y conflictos sin crear evidencia física.');
