-- Una intención solo puede correlacionarse con el actuador de su nutriente.

USE `hydrobox`;
START TRANSACTION;

SET @nutrient_id = (
    SELECT `nutrient_id` FROM `nutrients`
    WHERE `nutrient_key` = 'flora_grow'
);
SET @dosing_actuator_id = (
    SELECT `dosing_actuator_id` FROM `nutrients`
    WHERE `nutrient_id` = @nutrient_id
);
SET @fan_id = (
    SELECT `actuator_id` FROM `actuators`
    WHERE `actuator_key` = 'fan'
);
SET @now = UTC_TIMESTAMP(6);
SET @wrong_command_uuid = UUID();

INSERT INTO `actuator_commands`
    (`command_uuid`, `actuator_id`, `command_key`, `duration_ms`,
     `requested_at`, `expires_at`)
VALUES
    (@wrong_command_uuid, @fan_id, 'run_for', 1000,
     @now, @now + INTERVAL 5 MINUTE);

SET @wrong_command_id = LAST_INSERT_ID();

INSERT INTO `dosing_requests`
    (`request_uuid`, `nutrient_id`, `actuator_id`, `amount_ml`,
     `status_key`, `command_uuid`, `actuator_command_id`, `requested_at`, `expires_at`,
     `correlated_at`)
VALUES
    (UUID(), @nutrient_id, @dosing_actuator_id, 5.000,
     'command_created', @wrong_command_uuid, @wrong_command_id, @now,
     @now + INTERVAL 5 MINUTE, @now);

ROLLBACK;
