# HydroBox — Auditoría I/O y plan del Arduino único

Actualizado: **2026-09-05**

Estado: **HD-005 AUDIT/DESIGN COMPLETADO / HARDWARE SIN VERIFICAR**

Este documento reconstruye capacidades físicas a partir de código y referencias.
No confirma el modelo de placa, el binario flasheado, el wiring, las tensiones ni
el estado de ningún dispositivo real. No modifica ni compila firmware, no abre
puertos, no activa actuadores y no autoriza conexiones físicas.

## 1. Evidencia revisada

- `Firmware/arduino/README.md`;
- `Firmware/arduino/current-candidate/Arduino_junto.ino`;
- `Firmware/arduino/legacy/atlas-poolkit/probe_code_default_sanitized.ino`;
- Desktop `models/hardware_thread.py` y `main.py`;
- `Legacy-Reference/hydrobox-edge/hydrobox_sensors_publisher.py`;
- `Legacy-Reference/hydrobox-edge/hydro_actuators_gateway.py`;
- `EDGE_LEGACY_AUDIT.md`, `CONTRACTS.md`, `ARCHITECTURE.md` y decisiones
  `DEC-006`, `DEC-009`–`DEC-011`, `DEC-033`.

`Arduino_junto.ino` sigue siendo **CURRENT CANDIDATE / BASELINE**. El sketch
Atlas/PoolKit y todo `Legacy-Reference/` siguen siendo **LEGACY / READ-ONLY**.
Ninguno demuestra qué firmware está actualmente cargado.

## 2. Etiquetas de certeza

- **OBSERVADO EN CÓDIGO:** existe literalmente en una fuente revisada.
- **ACCEPTED TARGET:** dirección ya aceptada en `DECISIONS.md`, aún no
  necesariamente implementada.
- **PROPOSED:** recomendación de diseño que debe validarse antes de implementar.
- **TBD / HARDWARE GATE:** requiere inventario, datasheet, medición o prueba
  física autorizada.
- **LEGACY:** evidencia histórica; no se copia como contrato objetivo.

Los números de pin de este documento son evidencia de sketches recuperados, no
un pinout definitivo.

## 3. Arquitectura física reconstruida

### Histórica / transicional

```mermaid
flowchart LR
    Host[Desktop o Edge legacy] -->|serial 9600| Candidate[Arduino candidate]
    Candidate --> Env[HUM + TEMP ambiente]
    Candidate --> Relays[6 relés]
    Host -->|otro serial| Pool[ESP/PoolKit legacy]
    Pool --> Atlas[pH + ORP + RTD + PMPL]
    Host -->|GPIO BOARD 8/10| Ultra[Ultrasónico]
```

### Objetivo aceptado

```mermaid
flowchart LR
    Jetson[Jetson / Edge] -->|protocolo versionado, HD-006| Arduino[Arduino único]
    Arduino --> S[pH · ORP · temperatura agua<br/>nivel · temperatura aire · humedad]
    Arduino --> A[3 bombas nutrientes · bomba agua<br/>lámpara · ventilador]
```

PoolKit/ESP y GPIO directo de Raspberry/Jetson quedan excluidos del objetivo.
Edge será el único owner del enlace Arduino. La forma exacta del enlace, placa,
wiring y protocolo permanece pendiente.

## 4. Candidate: recursos y pines observados

### 4.1 Enlaces

| Enlace | Evidencia | Parámetros observados | Estado |
|---|---|---|---|
| Host ↔ candidate | `Serial` | 9600 baud, líneas terminadas en `\n` | OBSERVADO EN CÓDIGO |
| Candidate ↔ humedad | `SoftwareSerial humSerial` | RX 2, TX 3, 9600 baud; comando `R\r` | OBSERVADO EN CÓDIGO |
| Candidate ↔ temperatura | `SoftwareSerial tempSerial` | RX A4, TX A5, 9600 baud; comando `R\r` | OBSERVADO EN CÓDIGO |
| Atlas objetivo | I²C histórico | direcciones recuperadas, bus/pines finales TBD | LEGACY INPUT / TBD |
| Ultrasónico objetivo | GPIO Arduino | modelo, TRIG/ECHO y pins TBD | ACCEPTED TARGET / TBD |

Solo un `SoftwareSerial` escucha a la vez. El ciclo alterna humedad y
temperatura, con timeout de 1200 ms por lectura y sin periodo explícito entre
ciclos. Rendimiento, pérdida de bytes y coexistencia con comandos no están
medidos.

### 4.2 Actuadores candidate

| Capacidad | Pin observado | Nivel activo | Arranque observado | Comandos candidate |
|---|---:|---|---|---|
| lámpara | 8 | LOW | HIGH / apagada | `ON`, `OFF` |
| ventilador | 9 | LOW | HIGH / apagado | `EN`, `AP` |
| FloraMicro / B1 | 7 | LOW | HIGH / apagada | `BON1`, `BOFF1` |
| FloraGro(w) / B2 | 6 | LOW | HIGH / apagada | `BON2`, `BOFF2` |
| FloraBloom / B3 | 5 | LOW | HIGH / apagada | `BON3`, `BOFF3` |
| bomba de agua | 4 | LOW | HIGH / apagada | `BAON`, `BAOFF` |

El comentario y los `digitalWrite` del candidate son coherentes internamente:
LOW activa y HIGH desactiva todos los relés. No existe evidencia de readback,
feedback de caudal/corriente ni restricciones de simultaneidad.

### 4.3 Telemetría candidate

| Salida | Interpretación transicional Desktop | Validación firmware observada |
|---|---|---|
| `HUM:<valor>` | `air_humidity` | toma el primer campo separado por coma |
| `TEMP:<valor>` | `air_temperature` | `String.toFloat()`; emite además `high`/`low` en ciertos umbrales |
| `HUM:TIMEOUT` | error de lectura | no incluye sensor ID, timestamp ni código estructurado |
| `TEMP:TIMEOUT` | error de lectura | no incluye sensor ID, timestamp ni código estructurado |
| `OK:<cmd>` | ACK legacy primitivo | se emite incluso si `cmd` no coincide con ningún comando |

`OK:<cmd>` no demuestra ejecución ni estado físico. Una orden desconocida recibe
el mismo texto que una conocida. `toFloat()` puede convertir texto inválido a
cero, por lo que el protocolo nuevo debe validar números explícitamente y no
confundir invalid/missing con una lectura real `0`.

## 5. PoolKit/Atlas legacy: capacidades recuperables

| Capacidad histórica | Objeto/dirección observada | Enable observado | Tratamiento objetivo |
|---|---:|---:|---|
| pH | EZO `PH`, I²C 99 | GPIO 12 | driver nuevo bajo Arduino único; calibración TBD |
| ORP | EZO `ORP`, I²C 98 | GPIO 13 | driver nuevo bajo Arduino único; calibración TBD |
| temperatura de agua | EZO `RTD`, I²C 102 | GPIO 14 | driver nuevo bajo Arduino único; sonda/config TBD |
| bomba Atlas | EZO `PMPL`, I²C 109 | auxiliar GPIO 5 | no asumir que sustituye bombas canónicas; LEGACY |

El sketch contiene Wi-Fi, ThingSpeak, polling y dosificación automática por
umbral. Esas responsabilidades no pasan al firmware objetivo: red/sync viven en
Edge y calendario/reglas viven en dominio/Automation. La copia sanitizada solo
contiene placeholders; no se restauran credenciales históricas.

Observaciones estáticas:

- `poll_delay = 2000 - reading_delay * 2 - 300` produce un valor negativo antes
  de asignarlo a un entero sin signo; su duración real depende de plataforma y
  no es un periodo confiable para reutilizar;
- ante RTD inválido, el sketch usa 25 °C para compensar pH y publicar el campo de
  temperatura; el objetivo no debe presentar ese fallback como medición real;
- `EN_RTD` inicia HIGH mientras otros enables inician LOW; polaridad y circuitos
  deben verificarse físicamente;
- `Wire.begin()` usa el mapeo I²C de la placa legacy, que no prueba el mapeo de
  la placa Arduino objetivo.

## 6. Matriz canónica sensor por sensor

| `sensor_key` | Fuente histórica/candidate | Interfaz observada | Gap para Arduino único |
|---|---|---|---|
| `ph` | EZO PH PoolKit | I²C 99 | placa/circuito presente, aislamiento, calibración, compensación y driver TBD |
| `orp` | EZO ORP PoolKit | I²C 98 | placa/circuito presente, aislamiento, calibración y driver TBD |
| `water_temperature` | EZO RTD PoolKit | I²C 102 | tipo de sonda, rango, calibración y driver TBD |
| `water_level` | GPIO host histórico | TRIG BOARD 8, ECHO BOARD 10, tanque 45 cm transicional | modelo, voltajes, montaje, geometría, zona muerta, pins y conversión TBD |
| `air_temperature` | candidate `TEMP:` | SoftwareSerial A4/A5 | modelo real del sensor y precisión/calibración TBD |
| `air_humidity` | candidate `HUM:` | SoftwareSerial 2/3 | modelo real del sensor y precisión/calibración TBD |

Las seis keys están cubiertas por alguna evidencia histórica, pero solo las dos
ambientales están presentes en el candidate. Ninguna interfaz física final está
verificada. Cada lectura objetivo necesita valor, unidad, timestamp de captura,
calidad/error y freshness; ausencia no se convierte en cero.

## 7. Matriz canónica actuador por actuador

| `actuator_key` | Candidate | Alias físico histórico | Safe state lógico | Gap |
|---|---|---|---:|---|
| `flora_micro_pump` | pin 7 | B1, `BON1`/`BOFF1` | 0 | relay/canal, caudal y max-on TBD |
| `flora_grow_pump` | pin 6 | B2, `BON2`/`BOFF2` | 0 | relay/canal, caudal y max-on TBD |
| `flora_bloom_pump` | pin 5 | B3, `BON3`/`BOFF3` | 0 | relay/canal, caudal y max-on TBD |
| `water_pump` | pin 4 | `BAON`/`BAOFF` | 0 | semántica legacy contradictoria, potencia/interlock TBD |
| `led_lamp` | pin 8 | `ON`/`OFF` | 0 | driver/relay y potencia TBD |
| `fan` | pin 9 | `EN`/`AP` | 0 | driver/relay y potencia TBD |

Las keys canónicas nunca se sustituyen por pins o aliases. El firmware objetivo
debe aplicar safe state antes de aceptar comandos, limitar duración cuando
corresponda y reportar el estado realmente aplicado.

## 8. Contradicciones confirmadas

| Superficie | Intención | Texto enviado | Candidate interpreta | Riesgo |
|---|---|---|---|---|
| candidate | bomba agua ON | `BAON` | activa LOW | baseline interno |
| Desktop `HardwareThread` | bomba agua ON | `BAOFF` | apaga HIGH | intención invertida |
| Edge legacy gateway | bomba agua ON | `BAOFF` | apaga HIGH | intención invertida |
| Desktop shutdown | apagar lámpara | `LAMPOFF` | comando desconocido + `OK:LAMPOFF` | falso ACK, no apaga |
| Desktop shutdown | apagar fan | `FANOFF` | comando desconocido + `OK:FANOFF` | falso ACK, no apaga |
| Desktop shutdown | apagar B1/B2/B3 | `B1OFF`/`B2OFF`/`B3OFF` | comandos desconocidos + `OK` | falso ACK, no apaga |
| Desktop shutdown | apagado global | `ALL_OFF` | comando desconocido + `OK:ALL_OFF` | falsa seguridad global |

También coexisten dos vocabularios para lámpara/fan/bombas dentro de Desktop:
`HardwareThread` usa los comandos candidate para operación normal, mientras
`main.py` usa aliases diferentes en shutdown. No se corrige durante HD-005 y no
se debe probar con cargas reales. `HD-006` eliminará la ambigüedad mediante un
contrato versionado y simuladores; `HD-010` retirará el acceso físico Desktop.

## 9. Capacidad de la placa: evaluación sin asumir modelo

Recursos lógicos mínimos del controlador objetivo:

- un enlace confiable y bidireccional con Edge;
- bus(es) para pH, ORP y temperatura de agua;
- enlaces para humedad y temperatura ambientales, según los sensores reales;
- dos GPIO para ultrasónico;
- seis salidas de actuadores con arranque seguro;
- temporizadores/memoria para parser, IDs, dedupe acotado, watchdog, telemetry y
  control no bloqueante.

El candidate consume pins 2–9 y A4/A5 además del `Serial` principal. Si la placa
objetivo fuera una familia Uno/Nano basada en ATmega328P, A4/A5 suelen compartir
SDA/SCL: mantener allí `SoftwareSerial` podría entrar en conflicto con los EZO
I²C. Esto es una **inferencia condicionada**, no confirmación del hardware.

Antes de elegir placa/pinout se debe confirmar:

- modelo/revisión de placa y MCU, flash, SRAM y EEPROM disponibles;
- número de UART hardware, I²C y timers utilizables;
- bootloader y efecto de USB/reset sobre actuadores;
- disponibilidad real de pins, PWM/interrupts y restricciones por bus;
- compatibilidad de niveles lógicos y alimentación de cada módulo;
- consumo, aislamiento, tierra, ruido de relés/bombas y protección inductiva;
- disponibilidad/mantenimiento de librerías en la plataforma elegida.

El uso intensivo de `String`, `readStringUntil()` y múltiples `SoftwareSerial`
del candidate no se acepta automáticamente. El firmware nuevo debe preferir
buffers acotados, parser no bloqueante y puertos hardware cuando la placa lo
permita.

## 10. Calibraciones y parámetros pendientes

| Elemento | Evidencia disponible | Estado objetivo |
|---|---|---|
| pH | comandos legacy low/mid/high/clear; compensación por RTD | procedimiento, soluciones, timestamps y validación TBD |
| ORP | comandos legacy 225 mV/clear | solución/procedimiento y validación TBD |
| RTD | comandos legacy valor/clear | tipo de sonda, referencia y validación TBD |
| bombas nutrientes | tiempos Desktop 3452/3452/1708 ms y factor Edge 0.7 s/ml, ambos transicionales | curva ml↔tiempo por bomba, repetibilidad y límites TBD |
| nivel | altura transicional 45 cm y fórmula `altura - distancia` | geometría útil, cero/lleno, zona muerta y filtrado TBD |
| ambiente | umbrales candidate 24 y 18.999 sin procedencia | rangos, offsets y calibración TBD; no controlan fan por sí solos |

No se migra ningún número transicional a configuración definitiva sin una prueba
física autorizada y trazable.

## 11. Plan propuesto del firmware consolidado

### 11.1 Capas

```text
protocol parser + encoder (versionado, buffers acotados)
    ↓
command dispatcher (keys/capabilities, dedupe, expiry)
    ↓
safety supervisor (boot safe, watchdog, max-on, emergency stop)
    ↓
actuator drivers / sensor drivers
    ↓
HAL de pins, buses y reloj
```

El calendario y las reglas permanecen fuera del Arduino. Arduino valida y
ejecuta órdenes físicas, aplica límites locales de seguridad y genera evidencia.

### 11.2 Orden de trabajo

1. **Inventario físico GATED:** fotografiar/etiquetar placa, shields, circuitos,
   sensores, relés, fuentes, conectores y cableado sin energizar cambios.
2. **Datasheets y presupuesto:** verificar niveles, alimentación, interfaces,
   pins, memoria, buses, timers y ruido; seleccionar placa solo con evidencia.
3. **Contrato HD-006:** fixtures seriales y state machines host/firmware antes de
   tocar actuadores.
4. **Scaffolding y HAL:** compilar contra fakes, parser y drivers simulados;
   ningún valor físico hardcodeado como key de dominio.
5. **Sensores en banco GATED:** validar uno por uno, errores, timeout,
   calibración y freshness.
6. **Actuadores en banco GATED:** cargas seguras/desconectadas primero; validar
   boot, polarity, OFF, max-on y watchdog por canal.
7. **Integración GATED:** pruebas de corte de serial/energía, duplicados,
   expiración y emergency stop antes de plantas/nutrientes reales.

## 12. Requisitos que HD-006 debe convertir en contrato

Sin fijar todavía encoding ni nombres finales, el protocolo debe cubrir:

- versión y negociación de capacidades;
- sesión de hardware y reboot detectables;
- identidad lógica por `sensor_key`/`actuator_key`, nunca por pin;
- `command_uuid`, correlation, expiry y dedupe acotado;
- separación inequívoca entre recepción/aceptación y ejecución/completado;
- `ERROR` estructurado para comando desconocido, inválido, expirado, busy o
  hardware fault;
- `reported_state` emitido desde evidencia Arduino;
- telemetría con unidad, timestamp/freshness y error/missing explícitos;
- heartbeat y watchdog de pérdida de host;
- safe boot, max-on por actuador y semántica verificable de apagado global;
- framing, longitud máxima, checksum/integridad, timeout y recovery ante basura o
  frames parciales;
- tests de duplicado, reorder, reconnect, reset, buffer overflow y pérdida de
  ACK/respuesta.

La selección concreta de frames, campos, timeouts, encoding y compatibilidad es
un **HARD GATE de contrato** en HD-006.

## 13. Plan de validación física segura

Antes de cualquier conexión, flash o activación se requiere aprobación expresa
y este checklist completo:

- [ ] modelo exacto y datasheet de placa/controlador;
- [ ] modelos exactos y datasheets de sensores, EZO/carriers, relés y cargas;
- [ ] diagrama de wiring revisado pin por pin y versionado;
- [ ] alimentación, niveles lógicos, tierra, aislamiento y protecciones
      revisados por persona competente;
- [ ] safe state eléctrico confirmado con controlador apagado, arrancando y
      reseteando;
- [ ] relés/cargas etiquetados y medios de corte físico disponibles;
- [ ] banco seco/seguro, sin nutrientes ni bombas conectadas al sistema real;
- [ ] límites de tiempo/corriente/caudal definidos;
- [ ] procedimiento de emergencia y observador presentes;
- [ ] tests simulados del protocolo y failure injection en verde;
- [ ] autorización explícita para flash y prueba física.

## 14. Riesgos y TBD abiertos

| Severidad | Riesgo/TBD | Tratamiento |
|---|---|---|
| CRÍTICA | semántica `BAON`/`BAOFF` contradictoria | no operar; resolver con contrato/fixtures HD-006 |
| CRÍTICA | shutdown Desktop recibe ACK falso para aliases desconocidos | no confiar en legacy; safe protocol + watchdog |
| ALTA | no existe watchdog/max-on firmware | diseñar y probar antes de bombas reales |
| ALTA | placa, wiring, voltajes y binario cargado desconocidos | HARDWARE GATE, inventario/datasheets |
| ALTA | energización/ruido de seis relés y bombas no auditados | diseño eléctrico y banco autorizado |
| ALTA | dosificación temporizada por host puede dejar bomba activa tras crash | límite y watchdog locales + completed real |
| MEDIA | posible conflicto A4/A5 SoftwareSerial con I²C | seleccionar placa/pinout tras inventario |
| MEDIA | loops/buffers legacy pueden bloquear o fragmentar memoria | parser/buffers acotados y soak tests |
| MEDIA | no hay freshness/calidad por sensor | contrato telemetry y health por sensor |
| MEDIA | restricciones de simultaneidad desconocidas | medir fuente/cargas y definir policy |
| MEDIA | calibraciones transicionales sin trazabilidad | campaña de calibración posterior |

## 15. Verificación HD-005

- [x] seis `sensor_key` canónicas cubiertas o marcadas como gap;
- [x] seis `actuator_key` canónicas cubiertas y safe state lógico preservado;
- [x] pins, buses, comandos, frecuencias y calibraciones observados inventariados;
- [x] contradicciones candidate/Desktop/Edge legacy documentadas sin corregir;
- [x] PoolKit/ESP y GPIO Raspberry/Jetson excluidos del objetivo;
- [x] recursos de placa y conflicto potencial de interfaces registrados como TBD;
- [x] plan de firmware y validación física segura preparado;
- [x] inputs y HARD GATE de contrato para HD-006 delimitados;
- [x] cero cambios en `.ino`, `Firmware/` y `Legacy-Reference/`;
- [x] cero puertos, hardware, servicios o credenciales utilizados.

Siguiente: especificar y simular el protocolo físico v1 en `HD-006`. Antes de
implementar firmware o probar hardware se debe resolver su HARD GATE de contrato;
flash, wiring y cargas reales permanecen además bajo HARD GATE de hardware.
