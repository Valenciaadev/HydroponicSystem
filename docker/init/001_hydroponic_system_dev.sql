-- ==========================================================
-- HydroponicSystem - Base de datos local de DESARROLLO
-- ==========================================================
--
-- NO contiene usuarios ni históricos reales.
-- Generada desde el esquema recuperado actual.
-- Uso exclusivo para desarrollo local / Docker.
--
-- Credenciales de aplicación DEV:
--   Admin:   admin@hydrobox.com
--   Worker:  worker@hydrobox.com
--
-- Las contraseñas DEV se documentarán fuera del SQL.
-- ==========================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ==========================================================
-- usuarios
-- ==========================================================
CREATE TABLE `usuarios` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `perfil_image` varchar(255) NOT NULL DEFAULT 'empresa.png',
  `nombre` varchar(40) NOT NULL,
  `apellido_paterno` varchar(30) NOT NULL,
  `apellido_materno` varchar(30) NOT NULL,
  `email` varchar(100) NOT NULL,
  `clabe` int(10) unsigned NOT NULL,
  `password` varchar(80) DEFAULT NULL,
  `telefono` varchar(10) NOT NULL,
  `tipo_usuario` enum('trabajador','administrador') NOT NULL,
  `fecha_registro` timestamp NOT NULL DEFAULT current_timestamp(),
  `created_at` timestamp NULL DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `users_email_unique` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- actuadores
-- ==========================================================
CREATE TABLE `actuadores` (
  `id_actuador` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `nombre` varchar(40) NOT NULL,
  `tipo` enum('Bomba peristáltica','Bomba sumergible','Iluminación','Ventilación','Otro') NOT NULL,
  `bus` tinyint(3) unsigned DEFAULT NULL,
  `address` varchar(10) DEFAULT NULL,
  `modo_activacion` enum('Manual','Automático por sensor','Temporizador','Programado por horario','Control por temperatura','Otro') NOT NULL,
  `estado_inicial` tinyint(1) NOT NULL DEFAULT 0,
  `estado_actual` tinyint(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id_actuador`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- nutrientes
-- ==========================================================
CREATE TABLE `nutrientes` (
  `id_nutriente` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `nombre` varchar(60) NOT NULL,
  PRIMARY KEY (`id_nutriente`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- seleccion_hortalizas
-- ==========================================================
CREATE TABLE `seleccion_hortalizas` (
  `id_hortaliza` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `nombre` varchar(30) NOT NULL,
  `seleccion` tinyint(1) DEFAULT 0,
  `fecha` datetime NOT NULL,
  PRIMARY KEY (`id_hortaliza`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- sensores
-- ==========================================================
CREATE TABLE `sensores` (
  `id_sensor` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `nombre` varchar(60) NOT NULL,
  `bus` varchar(60) NOT NULL,
  `address` varchar(60) NOT NULL,
  `tasa_flujo` varchar(60) NOT NULL,
  `modo_salida` varchar(60) NOT NULL,
  `created_at` timestamp NULL DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`id_sensor`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- administradores
-- ==========================================================
CREATE TABLE `administradores` (
  `id_administrador` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `id_usuario` bigint(20) unsigned NOT NULL,
  `created_at` timestamp NULL DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`id_administrador`),
  KEY `trabajadores_id_user_foreign` (`id_usuario`),
  CONSTRAINT `administradores_id_usuario_foreign` FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- trabajadores
-- ==========================================================
CREATE TABLE `trabajadores` (
  `id_trabajador` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `id_usuario` bigint(20) unsigned NOT NULL,
  `created_at` timestamp NULL DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`id_trabajador`),
  KEY `trabajadores_id_user_foreign` (`id_usuario`),
  CONSTRAINT `trabajadores_id_usuario_foreign` FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- app_nutrientes
-- ==========================================================
CREATE TABLE `app_nutrientes` (
  `id_aplicacion` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `id_actuador` bigint(20) unsigned NOT NULL,
  `id_nutriente` bigint(20) unsigned NOT NULL,
  `cant_dosis_ml` bigint(20) NOT NULL DEFAULT 0,
  `fecha_aplicacion` timestamp NOT NULL DEFAULT current_timestamp(),
  `created_at` timestamp NULL DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`id_aplicacion`),
  KEY `app_nutrientes_id_actuador_foreign` (`id_actuador`),
  KEY `app_nutrientes_id_nutriente_foreign` (`id_nutriente`),
  CONSTRAINT `app_nutrientes_id_actuador_foreign` FOREIGN KEY (`id_actuador`) REFERENCES `actuadores` (`id_actuador`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `app_nutrientes_id_nutriente_foreign` FOREIGN KEY (`id_nutriente`) REFERENCES `nutrientes` (`id_nutriente`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- config_sensores
-- ==========================================================
CREATE TABLE `config_sensores` (
  `id_config` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `id_hortaliza` bigint(20) unsigned NOT NULL,
  `id_sensor` bigint(20) unsigned NOT NULL,
  `valor_min_acept` decimal(10,2) NOT NULL DEFAULT 0.00,
  `valor_max_acept` decimal(10,2) NOT NULL DEFAULT 0.00,
  PRIMARY KEY (`id_config`),
  KEY `config_sensores_id_sensor_foreign` (`id_sensor`),
  KEY `config_sensores_id_hortaliza_foreign` (`id_hortaliza`),
  CONSTRAINT `config_sensores_id_hortaliza_foreign` FOREIGN KEY (`id_hortaliza`) REFERENCES `seleccion_hortalizas` (`id_hortaliza`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `config_sensores_id_sensor_foreign` FOREIGN KEY (`id_sensor`) REFERENCES `sensores` (`id_sensor`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- mediciones
-- ==========================================================
CREATE TABLE `mediciones` (
  `id_medicion` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `id_sensor` bigint(20) unsigned NOT NULL,
  `valor` bigint(20) NOT NULL DEFAULT 0,
  `fecha` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id_medicion`),
  KEY `mediciones_id_sensor_foreign` (`id_sensor`),
  CONSTRAINT `mediciones_id_sensor_foreign` FOREIGN KEY (`id_sensor`) REFERENCES `sensores` (`id_sensor`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- registro_actuador
-- ==========================================================
CREATE TABLE `registro_actuador` (
  `id_registro` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `id_actuador` bigint(20) unsigned NOT NULL,
  `estado_anterior` tinyint(1) NOT NULL,
  `estado_actual` tinyint(1) NOT NULL,
  `fecha_cambio` timestamp NOT NULL DEFAULT current_timestamp(),
  `created_at` timestamp NULL DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`id_registro`),
  KEY `actuadores_id_actuador_foreign` (`id_actuador`),
  CONSTRAINT `registro_actuador_id_actuador_foreign` FOREIGN KEY (`id_actuador`) REFERENCES `actuadores` (`id_actuador`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==========================================================
-- registro_mediciones
-- ==========================================================
CREATE TABLE `registro_mediciones` (
  `id_regis_med` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `ph_value` decimal(5,2) NOT NULL,
  `ce_value` decimal(5,2) NOT NULL,
  `tagua_value` decimal(5,2) NOT NULL,
  `us_value` decimal(5,2) NOT NULL,
  `tam_value` decimal(5,2) NOT NULL,
  `hum_value` decimal(5,2) NOT NULL,
  `fecha` datetime NOT NULL,
  PRIMARY KEY (`id_regis_med`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET FOREIGN_KEY_CHECKS = 1;

-- Datos DEV: usuarios
INSERT INTO `usuarios` (`id`, `perfil_image`, `nombre`, `apellido_paterno`, `apellido_materno`, `email`, `clabe`, `password`, `telefono`, `tipo_usuario`) VALUES
  (1, 'empresa.png', 'Administrador', 'HydroBox', 'Dev', 'admin@hydrobox.com', 1000000001, '$2b$12$.LXo1HByuBQ9zRbPB3tpnu3yY05fIhBTR18t.nfRazsQqzRngDKL2', '0000000000', 'administrador'),
  (2, 'empresa.png', 'Trabajador', 'HydroBox', 'Dev', 'worker@hydrobox.com', 1000000002, '$2b$12$msD.UegWA7mnCY4w7qSBu.V.BW5JPZ1rCKgVHvmcHPd0N8r8EO/u6', '1111111111', 'trabajador');

-- Datos DEV: administradores
INSERT INTO `administradores` (`id_administrador`, `id_usuario`) VALUES
  (1, 1);

-- Datos DEV: trabajadores
INSERT INTO `trabajadores` (`id_trabajador`, `id_usuario`) VALUES
  (1, 2);

-- Datos DEV: actuadores
INSERT INTO `actuadores` (`id_actuador`, `nombre`, `tipo`, `bus`, `address`, `modo_activacion`, `estado_inicial`, `estado_actual`) VALUES
  (1, 'Bomba FloraGro', 'Bomba peristáltica', 1, '0x10', 'Automático por sensor', 0, 0),
  (2, 'Bomba FloraMicro', 'Bomba peristáltica', 1, '0x11', 'Automático por sensor', 0, 0),
  (3, 'Bomba FloraBloom', 'Bomba peristáltica', 1, '0x12', 'Automático por sensor', 0, 0),
  (4, 'Bomba de Agua', 'Bomba sumergible', 2, '0x20', 'Temporizador', 0, 0),
  (5, 'Lámpara LED', 'Iluminación', 3, '0x30', 'Programado por horario', 0, 0),
  (6, 'Ventilador', 'Ventilación', 3, '0x31', 'Control por temperatura', 0, 0);

-- Datos DEV: sensores
INSERT INTO `sensores` (`id_sensor`, `nombre`, `bus`, `address`, `tasa_flujo`, `modo_salida`) VALUES
  (1, 'Sensor PH', 'I2C', '0x3C', '0.5 L/min', 'Digital'),
  (2, 'Temperatura en el aire', 'SPI', '0x1A', '0.0 L/min', 'Analógico'),
  (3, 'Temperatura en el agua', 'I2C', '0x2B', '0.3 L/min', 'Digital'),
  (4, 'Sensor de Humedad', 'UART', '0x4D', '0.2 L/min', 'Digital'),
  (5, 'Sensor de ORP', 'I2C', '0x5E', '0.8 L/min', 'Analógico'),
  (6, 'Sensor Ultrasónico', 'I2C', '0x5E', '0.8 L/min', 'Analógico');

-- Datos DEV: seleccion_hortalizas
INSERT INTO `seleccion_hortalizas` (`id_hortaliza`, `nombre`, `seleccion`, `fecha`) VALUES
  (1, 'Lechuga', 0, NOW()),
  (2, 'Espinaca', 0, NOW()),
  (3, 'Acelga', 1, NOW()),
  (4, 'Rúcula', 0, NOW()),
  (5, 'Albahaca', 0, NOW()),
  (6, 'Mostaza', 0, NOW());

-- Datos DEV: config_sensores
INSERT INTO `config_sensores` (`id_config`, `id_hortaliza`, `id_sensor`, `valor_min_acept`, `valor_max_acept`) VALUES
  (1, 1, 2, 18.00, 22.00),
  (2, 1, 3, 18.00, 24.00),
  (3, 1, 1, 5.50, 6.50),
  (4, 1, 5, 300.00, 400.00),
  (5, 1, 6, 5.00, 25.00),
  (6, 1, 4, 50.00, 70.00),
  (7, 2, 2, 16.00, 20.00),
  (8, 2, 3, 15.00, 21.00),
  (9, 2, 1, 5.50, 6.60),
  (10, 2, 5, 300.00, 400.00),
  (11, 2, 6, 5.00, 25.00),
  (12, 2, 4, 60.00, 80.00),
  (13, 3, 2, 18.00, 22.00),
  (14, 3, 3, 18.00, 24.00),
  (15, 3, 1, 6.00, 6.50),
  (16, 3, 5, 300.00, 400.00),
  (17, 3, 6, 5.00, 25.00),
  (18, 3, 4, 60.00, 80.00),
  (19, 4, 2, 18.00, 22.00),
  (20, 4, 3, 17.00, 23.00),
  (21, 4, 1, 6.00, 7.00),
  (22, 4, 5, 300.00, 400.00),
  (23, 4, 6, 5.00, 25.00),
  (24, 4, 4, 60.00, 75.00),
  (25, 5, 2, 20.00, 24.00),
  (26, 5, 3, 20.00, 26.00),
  (27, 5, 1, 6.00, 6.20),
  (28, 5, 5, 300.00, 400.00),
  (29, 5, 6, 5.00, 25.00),
  (30, 5, 4, 60.00, 70.00),
  (31, 6, 2, 18.00, 22.00),
  (32, 6, 3, 20.00, 24.00),
  (33, 6, 1, 6.00, 6.50),
  (34, 6, 5, 300.00, 400.00),
  (35, 6, 6, 5.00, 25.00),
  (36, 6, 4, 50.00, 70.00);

-- ==========================================================
-- Mediciones SINTÉTICAS de desarrollo
-- ==========================================================
INSERT INTO `registro_mediciones` (`ph_value`, `ce_value`, `tagua_value`, `us_value`, `tam_value`, `hum_value`, `fecha`) VALUES
  (6.10, 340.00, 20.50, 14.00, 19.00, 64.00, NOW() - INTERVAL 27 DAY),
  (6.15, 345.00, 20.90, 14.50, 19.40, 66.00, NOW() - INTERVAL 26 DAY),
  (6.20, 350.00, 21.30, 15.00, 19.80, 68.00, NOW() - INTERVAL 25 DAY),
  (6.25, 355.00, 21.70, 15.50, 20.20, 70.00, NOW() - INTERVAL 24 DAY),
  (6.30, 360.00, 20.50, 16.00, 20.60, 72.00, NOW() - INTERVAL 23 DAY),
  (6.10, 365.00, 20.90, 14.00, 21.00, 74.00, NOW() - INTERVAL 22 DAY),
  (6.15, 370.00, 21.30, 14.50, 19.00, 64.00, NOW() - INTERVAL 21 DAY),
  (6.20, 340.00, 21.70, 15.00, 19.40, 66.00, NOW() - INTERVAL 20 DAY),
  (6.25, 345.00, 20.50, 15.50, 19.80, 68.00, NOW() - INTERVAL 19 DAY),
  (6.30, 350.00, 20.90, 16.00, 20.20, 70.00, NOW() - INTERVAL 18 DAY),
  (6.10, 355.00, 21.30, 14.00, 20.60, 72.00, NOW() - INTERVAL 17 DAY),
  (6.15, 360.00, 21.70, 14.50, 21.00, 74.00, NOW() - INTERVAL 16 DAY),
  (6.20, 365.00, 20.50, 15.00, 19.00, 64.00, NOW() - INTERVAL 15 DAY),
  (6.25, 370.00, 20.90, 15.50, 19.40, 66.00, NOW() - INTERVAL 14 DAY),
  (6.30, 340.00, 21.30, 16.00, 19.80, 68.00, NOW() - INTERVAL 13 DAY),
  (6.10, 345.00, 21.70, 14.00, 20.20, 70.00, NOW() - INTERVAL 12 DAY),
  (6.15, 350.00, 20.50, 14.50, 20.60, 72.00, NOW() - INTERVAL 11 DAY),
  (6.20, 355.00, 20.90, 15.00, 21.00, 74.00, NOW() - INTERVAL 10 DAY),
  (6.25, 360.00, 21.30, 15.50, 19.00, 64.00, NOW() - INTERVAL 9 DAY),
  (6.30, 365.00, 21.70, 16.00, 19.40, 66.00, NOW() - INTERVAL 8 DAY),
  (6.10, 370.00, 20.50, 14.00, 19.80, 68.00, NOW() - INTERVAL 7 DAY),
  (6.15, 340.00, 20.90, 14.50, 20.20, 70.00, NOW() - INTERVAL 6 DAY),
  (6.20, 345.00, 21.30, 15.00, 20.60, 72.00, NOW() - INTERVAL 5 DAY),
  (6.25, 350.00, 21.70, 15.50, 21.00, 74.00, NOW() - INTERVAL 4 DAY),
  (6.30, 355.00, 20.50, 16.00, 19.00, 64.00, NOW() - INTERVAL 3 DAY),
  (6.10, 360.00, 20.90, 14.00, 19.40, 66.00, NOW() - INTERVAL 2 DAY),
  (6.15, 365.00, 21.30, 14.50, 19.80, 68.00, NOW() - INTERVAL 1 DAY),
  (6.20, 370.00, 21.70, 15.00, 20.20, 70.00, NOW() - INTERVAL 0 DAY);
