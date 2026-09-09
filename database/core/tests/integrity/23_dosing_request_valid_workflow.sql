-- Intención ml -> comando calibrado -> aplicación con evidencia.
-- Este test no calcula calibración: simula la correlación que hará Edge.

USE `hydrobox`;
START TRANSACTION;

SET @request_uuid = UUID();
SET @command_uuid = UUID();
SET @application_uuid = UUID();
SET @now = UTC_TIMESTAMP(6);
SET @nutrient_id = (
    SELECT `nutrient_id` FROM `nutrients`
    WHERE `nutrient_key` = 'flora_grow'
);
SET @actuator_id = (
    SELECT `dosing_actuator_id` FROM `nutrients`
    WHERE `nutrient_id` = @nutrient_id
);

INSERT INTO `dosing_requests`
    (`request_uuid`, `nutrient_id`, `actuator_id`, `amount_ml`,
     `requested_at`, `expires_at`)
VALUES
    (@request_uuid, @nutrient_id, @actuator_id, 12.500,
     @now, @now + INTERVAL 5 MINUTE);

SELECT IF(
    EXISTS(
        SELECT 1 FROM `dosing_requests`
        WHERE `request_uuid` = @request_uuid
          AND `status_key` = 'pending'
          AND `actuator_command_id` IS NULL
    ),
    'PASS', 'FAIL'
);

INSERT INTO `actuator_commands`
    (`command_uuid`, `actuator_id`, `command_key`, `duration_ms`,
     `status_key`, `requested_at`, `expires_at`)
VALUES
    (@command_uuid, @actuator_id, 'run_for', 2500,
     'pending', @now + INTERVAL 1 SECOND, @now + INTERVAL 5 MINUTE);

SET @command_id = LAST_INSERT_ID();

UPDATE `dosing_requests`
SET `status_key` = 'command_created',
    `command_uuid` = @command_uuid,
    `actuator_command_id` = @command_id,
    `correlated_at` = @now + INTERVAL 1 SECOND
WHERE `request_uuid` = @request_uuid;

SELECT IF(
    EXISTS(
        SELECT 1 FROM `dosing_requests`
        WHERE `request_uuid` = @request_uuid
          AND `status_key` = 'command_created'
          AND `command_uuid` = @command_uuid
          AND `actuator_command_id` = @command_id
    ),
    'PASS', 'FAIL'
);

INSERT INTO `nutrient_applications`
    (`application_uuid`, `nutrient_id`, `actuator_id`, `amount_ml`,
     `evidence_basis`, `applied_at`)
VALUES
    (@application_uuid, @nutrient_id, @actuator_id, 12.500,
     'output_applied',
     @now + INTERVAL 3 SECOND);

SET @application_id = LAST_INSERT_ID();

UPDATE `dosing_requests`
SET `status_key` = 'completed',
    `nutrient_application_id` = @application_id,
    `completed_at` = @now + INTERVAL 3 SECOND
WHERE `request_uuid` = @request_uuid;

SELECT IF(
    EXISTS(
        SELECT 1 FROM `dosing_requests`
        WHERE `request_uuid` = @request_uuid
          AND `status_key` = 'completed'
          AND `nutrient_application_id` = @application_id
    ),
    'PASS', 'FAIL'
);

ROLLBACK;
