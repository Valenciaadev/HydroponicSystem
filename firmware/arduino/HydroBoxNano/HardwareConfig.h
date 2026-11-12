#pragma once
#include <stdint.h>

// EDITAR AQUI. -1 = SIN CONFIRMAR. No se deducen pines por el color del cable.
// Numeracion Arduino Nano clasico: D2=2 ... D13=13, A0=14 ... A7=21.
// D0/D1 quedan reservados al enlace USB/serial. A6/A7 solo entrada analogica.
static const int8_t PIN_BOMBA_AGUA = -1;
static const int8_t PIN_VENTILADOR = -1;
static const int8_t PIN_LAMPARA_LED = -1;
static const int8_t PIN_BOMBA_FLORA_MICRO = -1;  // BD1
static const int8_t PIN_BOMBA_FLORA_BLOOM = -1;  // BD2
static const int8_t PIN_BOMBA_FLORA_GROW = -1;   // BD3
static const int8_t PIN_SENSOR_PH_ANALOGICO = -1;
static const int8_t PIN_SENSOR_ORP_ANALOGICO = -1;
static const int8_t PIN_SENSOR_TEMPERATURA_AGUA = -1;
static const int8_t PIN_SENSOR_TEMPERATURA_HUMEDAD_AIRE = -1;
static const int8_t PIN_SENSOR_NIVEL_TRIG = -1;
static const int8_t PIN_SENSOR_NIVEL_ECHO = -1;

// -1=desconocida, 0=se activa con LOW, 1=se activa con HIGH.
static const int8_t NIVEL_ACTIVO_BOMBA_AGUA = -1;
static const int8_t NIVEL_ACTIVO_VENTILADOR = -1;
static const int8_t NIVEL_ACTIVO_LAMPARA_LED = -1;
static const int8_t NIVEL_ACTIVO_BOMBA_FLORA_MICRO = -1;
static const int8_t NIVEL_ACTIVO_BOMBA_FLORA_BLOOM = -1;
static const int8_t NIVEL_ACTIVO_BOMBA_FLORA_GROW = -1;

// Maximo continuo, NO dosis ni calibracion; 0=pendiente, bloquea la placa.
static const uint32_t MAX_ENCENDIDO_BOMBA_AGUA_MS = 0;
static const uint32_t MAX_ENCENDIDO_VENTILADOR_MS = 0;
static const uint32_t MAX_ENCENDIDO_LAMPARA_LED_MS = 0;
static const uint32_t MAX_ENCENDIDO_BOMBA_FLORA_MICRO_MS = 0;
static const uint32_t MAX_ENCENDIDO_BOMBA_FLORA_BLOOM_MS = 0;
static const uint32_t MAX_ENCENDIDO_BOMBA_FLORA_GROW_MS = 0;
static const bool CABLEADO_Y_NIVELES_CONFIRMADOS = false;

// Debe coincidir con SERIAL_BAUD de Edge. No cambiar un equipo remoto ahora.
static const uint32_t VELOCIDAD_SERIAL = 115200;
static const uint32_t PERIODO_TELEMETRIA_MS = 15000;

// Conversion en unidades por cuenta ADC y offset, determinados en calibracion.
// No copiar pendientes/offsets de otra sonda. false -> missing, nunca valor falso.
static const bool PH_ANALOGICO_CONFIRMADO_Y_CALIBRADO = false;
static const bool ORP_ANALOGICO_CONFIRMADO_Y_CALIBRADO = false;
static const float PH_PENDIENTE_POR_CUENTA_ADC = 0.0f;
static const float PH_OFFSET = 0.0f;
static const float ORP_MV_POR_CUENTA_ADC = 0.0f;
static const float ORP_OFFSET_MV = 0.0f;

// Los otros cuatro canales necesitan modelo/interfaz confirmados. Los pines
// declarados arriba NO seleccionan automaticamente DS18B20, DHT, UART o TRIG/ECHO.
// Implementar sus lecturas en readSensor() solo con el modelo verificado.

// Identificador de espacio de boots por placa (no es secreto). Cambiar al
// reemplazar placa o borrar EEPROM. 0=sin provisionar; no se anuncia boot falso.
static const uint32_t IDENTIFICADOR_PLACA_PARA_BOOTS = 0;
