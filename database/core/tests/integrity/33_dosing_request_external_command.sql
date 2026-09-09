-- Edge may correlate a calibrated physical command UUID without fabricating
-- an incomplete actuator_commands row in Core.

USE `hydrobox`;
START TRANSACTION;

SET @request_uuid = UUID();
SET @physical_command_uuid = UUID();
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
    (@request_uuid, @nutrient_id, @actuator_id, 7.500,
     @now, @now + INTERVAL 5 MINUTE);

INSERT INTO `nutrient_applications`
    (`application_uuid`, `nutrient_id`, `actuator_id`, `amount_ml`,
     `evidence_basis`, `applied_at`)
VALUES
    (@application_uuid, @nutrient_id, @actuator_id, 7.500,
     'feedback_verified', @now + INTERVAL 2 SECOND);

SET @application_id = LAST_INSERT_ID();

UPDATE `dosing_requests`
SET `status_key` = 'completed',
    `command_uuid` = @physical_command_uuid,
    `nutrient_application_id` = @application_id,
    `correlated_at` = @now + INTERVAL 1 SECOND,
    `completed_at` = @now + INTERVAL 2 SECOND
WHERE `request_uuid` = @request_uuid;

SELECT IF(
    EXISTS(
        SELECT 1 FROM `dosing_requests`
        WHERE `request_uuid` = @request_uuid
          AND `status_key` = 'completed'
          AND `command_uuid` = @physical_command_uuid
          AND `actuator_command_id` IS NULL
          AND `nutrient_application_id` = @application_id
    ),
    'PASS', 'FAIL'
);

ROLLBACK;
