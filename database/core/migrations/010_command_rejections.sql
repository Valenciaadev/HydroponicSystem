-- Core v9 -> v10. Explicit migration only; no dispatch or domain-row changes.
-- MariaDB DDL is not transactionally reversible. Verify on an isolated DB first.
USE `hydrobox`;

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
    );

INSERT INTO `schema_versions` (`version_number`, `version_key`, `description`)
VALUES (10, 'core-v10-command-rejections', 'Admite rechazos previos al despacho en Sync sin inventar evidencia física.');
