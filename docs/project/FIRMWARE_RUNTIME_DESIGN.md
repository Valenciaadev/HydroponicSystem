# HydroBox — Diseño del firmware consolidado

Actualizado: **2026-09-06**

Estado: **HD-008 HOST-SIMULATED IMPLEMENTADO / ADAPTACIÓN FÍSICA GATED**

Actualización12nov2026: implementación local del perfil Nano autorizada por el
dueño, conservando sin confirmar pines, polaridades y límites. Nuevo candidato
`firmware/arduino/HydroBoxNano`, con almacenamiento fijo y mismo protocolo v1;
el núcleo STL host se conserva. Compilación ATmega328P verificada por separado
de identificación de chip, drivers físicos, flash y HIL. Ver
`DESKTOP_NANO_CANDIDATE.md` para alcance/evidencia/pendientes. La solicitud no
autoriza acceso a Jetson (apagada), wiring ni activación de cargas.

Este documento define el límite implementable antes de conocer la placa, el
pinout y el wiring reales. No autoriza conexiones, flash ni energización. El
material recuperado en `../Firmware/` continúa como referencia de solo lectura;
el firmware nuevo vive en `firmware/`, conforme a `DEC-031`.

## 1. Alcance del bloque simulado

Se implementará un núcleo C++ portable e independiente de Arduino APIs que
pueda validarse en host:

- codec propio del protocolo físico v1 y conformidad con los fixtures golden;
- parser incremental con frame máximo de 512 bytes y recuperación tras basura;
- handshake, capabilities y activación de sesión;
- comandos idempotentes `set_state`, `run_for` y `all_off`;
- separación `accepted` / `completed` / `ERROR` / `STATE`;
- expiry monotónico, dedupe acotado, `QUERY` y reset de sesión;
- supervisor de safe boot, watchdog y max-on configurables;
- adquisición no bloqueante de las seis keys, con `ok`, `missing` y `error`;
- HAL de reloj, sensores y actuadores sustituible por fakes.

Los límites físicos no se codifican como hechos. Capabilities, periodos,
operaciones, feedback y `max_on_ms` son datos inyectados por la composición de
placa futura. Los tests pueden usar valores explícitamente simulados.

## 2. Fuera de alcance hasta el HARDWARE GATE

Este listado registra el límite original del bloque host. La solicitud12nov
habilitó el candidato local/compilación del perfil Nano, no su selección como
placa definitiva ni las operaciones físicas. Ese avance se documenta arriba;
los valores reales y las pruebas de banco siguientes permanecen pendientes.

- selección de placa/MCU o FQBN;
- asignación de pins, buses, UART, I2C, interrupciones o timers;
- polaridad eléctrica de relés y niveles lógicos;
- drivers concretos de EZO, sensores ambientales o ultrasónico;
- restricciones de simultaneidad, potencia y feedback físico;
- generación persistente de `boot_id` y presupuesto de desgaste;
- calibraciones y límites reales;
- compilación para una placa objetivo, flash y HIL.

La ausencia de toolchain Arduino/C++ local fue confirmada el 2026-09-06. La
verificación host se ejecutará en un contenedor efímero con compilador fijado;
esto no equivale a elegir ni validar una placa.

## 3. Capas y dependencias

```text
framing / codec v1
        ↓
controller + command state machine
        ↓
safety supervisor + scheduler monotónico
        ↓
interfaces HAL
        ↓
fake host (ahora) | adapter Arduino real (GATED)
```

El núcleo no conoce pins, aliases legacy, MQTT, API, calendario ni reglas. Edge
es el único peer serial autorizado y entrega commands ya arbitrados. Arduino
aplica safety local y produce la evidencia física disponible.

## 4. Estado de boot y sesión

1. La composición crea reloj, HAL, `boot_id` y capabilities.
2. `initialize()` exige aplicar safe state a todas las salidas antes de aceptar
   bytes del enlace. Si una salida no puede quedar segura, el runtime permanece
   desarmado y emite `HARDWARE_FAULT` cuando exista enlace.
3. `HELLO` válido produce `READY`, exactamente doce `CAPABILITY` y `CAPS_END`.
4. `SESSION activate` válida reemplaza la sesión anterior, vuelve a imponer
   safe state, arma el watchdog y produce heartbeat más snapshot de estados.
5. Solo una sesión activa y vigente puede ejecutar commands.
6. Timeout de watchdog aplica safe state, termina ejecuciones activas con
   `WATCHDOG_TIMEOUT`, invalida la sesión y nunca conserva trabajo para replay.

## 5. Commands e idempotencia

Cada UUID nuevo se valida completamente antes del primer `ACK accepted`. El
registro conserva el payload canónico y el resultado observable:

- mismo UUID y payload: reemite el resultado sin ejecutar;
- mismo UUID y payload distinto: `IDEMPOTENCY_CONFLICT` terminal;
- deadline alcanzado: `COMMAND_EXPIRED` sin efectos;
- `run_for`: ON, `STATE`, espera no bloqueante, OFF, `STATE`, completed;
- `set_state`: aplica salida, `STATE`, completed;
- `all_off`: preempta activos, aplica safe state y después completa;
- fallo HAL: `HARDWARE_FAULT`, nunca un completed falso.

La cache es RAM acotada e inyectable. Un reboot cambia `boot_id`; no se promete
dedupe durable ni se reanuda una dosis ambigua.

## 6. Sensores y telemetría

La composición registra exactamente estas keys y unidades:

| Key | Unidad |
|---|---|
| `ph` | `pH` |
| `orp` | `mV` |
| `water_temperature` | `degC` |
| `water_level` | `cm` |
| `air_temperature` | `degC` |
| `air_humidity` | `percent` |

El scheduler solicita cada driver cuando vence su periodo y nunca sustituye una
lectura inválida por cero. Cada ciclo publica seis frames con identidad
`(boot_id, batch_seq)`: `value` solo para `ok`; `error_code` para `missing` o
`error`. El adapter de placa futuro será responsable de evitar I/O bloqueante y
de entregar timestamps de captura monotónicos.

## 7. Parser y memoria

- buffer de entrada limitado a 512 bytes más LF;
- overflow descarta hasta el siguiente LF y emite un único `FRAME_TOO_LONG`;
- ASCII estricto, CRC-16/CCITT-FALSE y orden canónico;
- valores y campos acotados según `protocol/v1/SPEC.md`;
- ningún frame inválido cambia estado de salida;
- colas, commands y respuestas tienen capacidad finita y fallo observable.

La huella final de SRAM/flash se medirá al seleccionar MCU. Pasar pruebas host
no prueba que la implementación quepa en una placa concreta.

## 8. Estrategia de verificación

### Automática en host

- codec contra los 15 frames válidos y 7 inválidos golden;
- fragmentación, concatenación, overflow y recuperación del parser;
- safe boot y fallo al apagar;
- handshake y exactamente doce capabilities;
- sesión incorrecta, expiry y operación/key desconocida;
- retry, conflicto UUID, eviction y `QUERY`;
- `run_for`, max-on, watchdog, `all_off` y fallo HAL;
- telemetría zero/missing/error, batches y wrap de `uint32`;
- soak determinista sin crecimiento no acotado.

### Pendiente con hardware

- build de la placa elegida con warnings tratados;
- presupuesto de flash/SRAM y stack;
- reset/brownout/USB y safe state eléctrico;
- pérdida serial, watchdog y recovery;
- cada sensor, relay y carga primero en banco seguro;
- HIL Edge↔Arduino y evidencia de ACK/reported state.

## 9. Criterio de cierre

El bloque host-simulated quedó implementado con build GCC aislado, warnings
fatales, tres ejecutables de prueba, 15 fixtures válidos, 7 errores golden, un
trace de 39 frames validado por el oráculo Python y un soak de 256 commands. No
depende del hardware legacy y no contiene pins.

`HD-008` no se considera físicamente terminado ni listo para flash hasta cerrar
todos los ítems GATED. Cualquier pinout o decisión eléctrica nueva requiere
evidencia y aprobación explícita.
