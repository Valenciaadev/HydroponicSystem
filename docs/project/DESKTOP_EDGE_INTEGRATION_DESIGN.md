# HD-010 — Integración Desktop ↔ Edge

Estado: **AUDIT COMPLETA / IMPLEMENTACIÓN EN PROCESO / SIMULATION ONLY**
Fecha: 2026-09-06

## Inventario transicional

- `main.py`: importa `serial`, carga `HydroBoxHardwareThread`, contiene fallback
  serial directo, aliases legacy, autoencendido de bomba y shutdown físico.
- `models/hardware_thread.py`: es owner simultáneo de Arduino, PoolKit, GPIO,
  dosing timers, telemetría, persistencia periódica y lifecycle.
- `ActuatorCommandService` y `DosingService`: reciben el hilo concreto y pierden
  `command_uuid` al llamar métodos/aliases físicos.
- `AutomationEngine`: obtiene el mismo hilo mediante provider.
- `ActuatorView` y `ActuatorManagementDialog`: consultan `hardware_available` y
  pasan `hardware_thread` a Services.
- `SummaryView` e `HistoryView`: consumen señales `sensor_data`/`db_saved` del
  hilo. Cámara permanece como track independiente y no se migra en HD-010.
- Los puertos `/dev/ttyUSB0` y `/dev/ttyUSB99` de `main.py` eran temporales y
  solo pertenecen al flujo que debe retirarse.

## Diseño incremental

1. Services dependen de `EdgeCommandGateway`, no de QThread/serial.
2. El gateway recibe el registro Core completo y conserva `command_uuid`,
   `actuator_key`, operación y payload.
3. Aceptación del gateway significa ingreso al Edge, nunca ACK Arduino.
4. DEV usa un gateway simulado, explícito y sin evidencia fabricada.
5. Production queda fail-closed hasta implementar el transporte autenticado;
   HD-010 no decide prematuramente HTTP/MQTT ni source of truth.
6. Luego `main.py` y Views se conectan al gateway y a un port de telemetría.
7. Solo tras la regresión se desactiva el import/arranque de HardwareThread y se
   retiran serial/PoolKit/GPIO del flujo activo. El archivo podrá conservarse
   temporalmente como LEGACY, sin ejecutarse.

## Gates preservados

- No abrir serial, GPIO, cámara ni hardware real.
- No cambiar keys, protocolo v1 o contratos distribuidos.
- No crear ACK/STATE desde el gateway Desktop.
- No deducir cantidad aplicada desde duración temporal.
- Deployment, transporte productivo y HIL permanecen pendientes.
