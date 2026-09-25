USE `hydrobox`;
INSERT INTO `alerts`
    (`alert_uuid`, `alert_key`, `severity_key`, `subject_type`, `subject_key`,
     `dedupe_key`, `active_dedupe_key`, `status_key`, `summary`, `detail`,
     `first_occurred_at`, `last_occurred_at`, `last_evaluated_at`)
VALUES
    ('60000000-0000-4000-8000-000000000021', 'actuator_offline', 'warning',
     'actuator', 'fan', 'actuator_offline:actuator:fan', NULL,
     'open', 'Actuador offline', 'Disponibilidad explícita offline.',
     NOW(6), NOW(6), NOW(6));
