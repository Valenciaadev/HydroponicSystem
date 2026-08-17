-- ============================================================
-- HydroBox DB v2
-- Vista: measurement_snapshots
-- ============================================================
--
-- Proyección de lectura de los eventos de telemetría.
--
-- Reconstruye las seis magnitudes principales de HydroBox en
-- una sola fila por batch sin duplicar físicamente los datos.
--
-- La ausencia de una lectura se representa como NULL.
-- ============================================================

USE `hydrobox`;

CREATE
    ALGORITHM = UNDEFINED
    SQL SECURITY INVOKER
VIEW `measurement_snapshots` AS
SELECT
    mb.`measurement_batch_id`,
    mb.`event_uuid`,

    mb.`crop_id`,
    c.`crop_key`,
    c.`name` AS `crop_name`,

    mb.`crop_cycle_id`,

    mb.`source_key`,
    mb.`source_record_key`,

    mb.`captured_at`,
    mb.`ingested_at`,

    MAX(
        CASE
            WHEN s.`sensor_key` = 'ph'
            THEN mv.`value`
        END
    ) AS `ph`,

    MAX(
        CASE
            WHEN s.`sensor_key` = 'orp'
            THEN mv.`value`
        END
    ) AS `orp`,

    MAX(
        CASE
            WHEN s.`sensor_key` = 'water_temperature'
            THEN mv.`value`
        END
    ) AS `water_temperature`,

    MAX(
        CASE
            WHEN s.`sensor_key` = 'water_level'
            THEN mv.`value`
        END
    ) AS `water_level`,

    MAX(
        CASE
            WHEN s.`sensor_key` = 'air_temperature'
            THEN mv.`value`
        END
    ) AS `air_temperature`,

    MAX(
        CASE
            WHEN s.`sensor_key` = 'air_humidity'
            THEN mv.`value`
        END
    ) AS `air_humidity`

FROM `measurement_batches` mb

LEFT JOIN `crops` c
    ON c.`crop_id` = mb.`crop_id`

LEFT JOIN `measurement_values` mv
    ON mv.`measurement_batch_id` = mb.`measurement_batch_id`

LEFT JOIN `sensors` s
    ON s.`sensor_id` = mv.`sensor_id`

GROUP BY
    mb.`measurement_batch_id`,
    mb.`event_uuid`,
    mb.`crop_id`,
    c.`crop_key`,
    c.`name`,
    mb.`crop_cycle_id`,
    mb.`source_key`,
    mb.`source_record_key`,
    mb.`captured_at`,
    mb.`ingested_at`;
