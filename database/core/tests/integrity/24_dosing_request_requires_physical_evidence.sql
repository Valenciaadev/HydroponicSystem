-- completed nunca puede existir sin command ni nutrient_application reales.

USE `hydrobox`;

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
     `status_key`, `requested_at`, `expires_at`, `completed_at`)
VALUES
    (UUID(), @nutrient_id, @actuator_id, 5.000,
     'completed', UTC_TIMESTAMP(6), UTC_TIMESTAMP(6) + INTERVAL 5 MINUTE,
     UTC_TIMESTAMP(6));
