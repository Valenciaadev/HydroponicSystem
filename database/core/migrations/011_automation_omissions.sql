-- Core v10 -> v11. Additive Sync v2 envelope and logical omission history only.
-- Explicit migration; test on an isolated DB. MariaDB DDL is not transactional.
USE `hydrobox`;

ALTER TABLE `sync_ingest_batches`
    DROP CONSTRAINT `sync_ingest_batches_ck_payload_version`,
    ADD CONSTRAINT `sync_ingest_batches_ck_payload_version` CHECK (`payload_version` IN (1, 2));

ALTER TABLE `sync_ingest_events`
    DROP CONSTRAINT `sync_ingest_events_ck_event_type_aggregate`,
    ADD CONSTRAINT `sync_ingest_events_ck_event_type_aggregate` CHECK (
        (`event_type` = 'telemetry.measurement_captured' AND `aggregate_type` = 'measurement')
        OR (`event_type` IN (
            'command.received', 'command.accepted', 'command.completed',
            'command.failed', 'command.rejected'
        ) AND `aggregate_type` = 'command')
        OR (`event_type` = 'actuator.state_reported' AND `aggregate_type` = 'actuator')
        OR (`event_type` = 'dosing_request.received' AND `aggregate_type` = 'dosing_request')
        OR (`event_type` = 'nutrient.applied' AND `aggregate_type` = 'nutrient_application')
        OR (`event_type` = 'device.health_reported' AND `aggregate_type` = 'device')
        OR (`event_type` = 'automation.occurrence_omitted' AND `aggregate_type` = 'automation_execution')
    );

INSERT INTO `schema_versions` (`version_number`, `version_key`, `description`)
VALUES (11, 'core-v11-automation-omissions', 'Admite Sync v2 e historial lógico de omisiones sin órdenes ni ACK físicos.');
