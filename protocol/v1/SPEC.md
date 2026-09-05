# HydroBox Physical Protocol v1

Actualizado: **2026-09-05**

Estado: **ACCEPTED / HD-006 COMPLETADO / IMPLEMENTACIÓN EDGE+FIRMWARE PENDIENTE**

Esta especificación define el contrato serial Edge ↔ Arduino. No define pins,
wiring, calibraciones, MQTT ni API. No está implementada en producción ni
autoriza firmware, flash o hardware real.

## 1. Objetivos y no objetivos

Objetivos:

- framing acotado, resynchronizable y verificable en un MCU;
- versionado y capabilities antes de ejecutar;
- identidad de sesión y detección de reboot/reconnect;
- commands idempotentes con expiry y dedupe;
- separar `sent`, `accepted`, `completed` y estado reportado;
- errores explícitos y consultables;
- telemetría con missing/error diferente de cero;
- watchdog, safe boot y apagado global verificables;
- fixtures compartidos para implementaciones independientes.

No objetivos:

- no autenticar usuarios o dispositivos sobre serial;
- no transportar secretos;
- no decidir calendario/Automation en Arduino;
- no demostrar caudal, luz o movimiento si no existe feedback físico;
- no fijar valores de calibración, pinout ni límites eléctricos;
- no ser compatible byte a byte con `OK:<cmd>` y aliases legacy.

## 2. Roles y confianza

- `Edge`: único proceso autorizado a abrir el serial, owner del journal y
  coordinador de comandos.
- `Arduino`: owner de I/O, safe state y evidencia disponible en el controlador.
- CRC detecta corrupción accidental; **no es autenticación ni cifrado**.
- La seguridad del enlace local depende de permisos mínimos del device node,
  usuario de servicio y exclusión de otros procesos.
- Arduino rechaza commands antes de una sesión activa y nunca recibe
  credenciales/API/MQTT.

## 3. Framing canónico

Wire format:

```text
HBX|1|TYPE|seq=UINT32|field=value|field=value|crc=HHHH\n
```

Reglas exactas:

- ASCII imprimible; no UTF-8 multibyte;
- LF (`0x0A`) termina un frame; receptor puede aceptar CRLF, emisor usa LF;
- máximo 512 bytes incluido LF;
- marker literal `HBX`;
- versión major decimal `1`;
- `TYPE`: `[A-Z][A-Z0-9_]{0,31}`;
- `seq`: entero decimal 0–4294967295, local por emisor y con wrap;
- field name: `[a-z][a-z0-9_]{0,31}`;
- value: 1–160 caracteres de `[A-Za-z0-9._,:+/@-]`;
- `seq` es siempre el primer field; los demás fields se ordenan ASCII por name;
- fields duplicados, vacíos, fuera de orden o desconocidos son error;
- extensiones opcionales empiezan `x_`; un receptor v1 puede ignorarlas después
  de validar framing/CRC;
- `crc` es siempre el último field y no forma parte del mapa de payload.

CRC: CRC-16/CCITT-FALSE sobre todos los bytes desde `H` de `HBX` hasta el byte
anterior a `|crc=`. Parámetros: polynomial `0x1021`, init `0xFFFF`, refin=false,
refout=false, xorout `0x0000`; se codifica como cuatro hex uppercase. Vector de
control: `123456789` → `29B1`.

Al superar 512 bytes, el receptor descarta hasta LF y reporta localmente
`FRAME_TOO_LONG`. Un frame inválido nunca cambia actuadores. No se responde a un
`ERROR` inválido ni a basura sin `seq` confiable, para evitar loops.

## 4. Identificadores y tiempo

| Campo | Forma | Semántica |
|---|---|---|
| `seq` | uint32 decimal | diagnóstico de enlace; no idempotencia |
| `edge_session` | UUID RFC 4122 lowercase | nueva por cada sesión de Edge |
| `boot_id` | 16 hex lowercase | nueva por cada boot Arduino; generación TBD y probada |
| `command_uuid` | UUID RFC 4122 lowercase | identidad end-to-end de una orden |
| `batch_seq` | uint32 decimal | identidad de batch dentro de `boot_id` |
| `uptime_ms` | uint32 decimal | reloj monotónico Arduino, wrap-safe |
| `expires_uptime_ms` | uint32 decimal | deadline de aceptación en uptime Arduino |

Arduino no inventa UTC. Edge registra `received_at` UTC y relaciona
`uptime_ms` con la sesión. Un RTC futuro solo puede añadirse como extensión
versionada. El wrap de `uptime_ms` no crea un nuevo boot; un retroceso no
explicable por wrap obliga a renegociar.

Edge convierte el `expires_at` UTC central en `expires_uptime_ms` usando el
último heartbeat de la sesión y el tiempo restante justo antes del primer envío.
Solo crea deadlines entre 100 y 3600000 ms hacia el futuro y usa comparación
unsigned wrap-safe con horizonte menor a `2^31` ms. Así Arduino puede rechazar
una orden atrasada sin disponer de RTC.

La conversión debe ser conservadora: sumar al uptime observado el tiempo local
transcurrido, restar latencia/incertidumbre acotada y no enviar si el margen
restante no supera esa incertidumbre. Los retries conservan exactamente el mismo
deadline.

`boot_id` debe evitar reutilización práctica. Su generación concreta depende de
la placa elegida; el firmware no se implementa hasta probar random/contador
persistente y desgaste. Edge considera un `boot_id` cambiado como reset.

## 5. Tipos de mensaje

Direcciones:

| TYPE | Dirección | Propósito |
|---|---|---|
| `HELLO` | Edge → Arduino | proponer versión y parámetros de enlace |
| `READY` | Arduino → Edge | declarar boot/runtime y límites |
| `CAPABILITY` | Arduino → Edge | declarar un sensor o actuador |
| `CAPS_END` | Arduino → Edge | cerrar catálogo de capabilities |
| `SESSION` | Edge → Arduino | activar sesión validada |
| `HEARTBEAT` | ambas | presencia, safety y watchdog |
| `COMMAND` | Edge → Arduino | solicitar operación idempotente |
| `ACK` | Arduino → Edge | accepted o completed |
| `ERROR` | ambas | fallo de frame/link/command |
| `STATE` | Arduino → Edge | estado aplicado y basis de evidencia |
| `TELEMETRY` | Arduino → Edge | una lectura dentro de un batch |
| `QUERY` | Edge → Arduino | consultar resultado o snapshot de estados |

## 6. Handshake y capabilities

Flujo obligatorio:

```mermaid
sequenceDiagram
    participant E as Edge
    participant A as Arduino
    E->>A: HELLO(edge_session, versions, heartbeat_ms, max_frame)
    A-->>E: READY(boot_id, version, watchdog, dedupe, count)
    loop capability_count
        A-->>E: CAPABILITY(sensor o actuator)
    end
    A-->>E: CAPS_END(count)
    E->>E: validar keys, unidades y safety contra configuración
    E->>A: SESSION(action=activate, sesiones)
    A-->>E: HEARTBEAT(safety=safe/armed)
    A-->>E: STATE snapshot por actuador
```

`HELLO` required:

- `edge_session`, `versions=1`, `heartbeat_ms` 250–60000 y `max_frame`
  128–512.

`READY` required:

- `boot_id`, `device_id`, `firmware`, `version=1`, `max_frame`;
- `watchdog_ms` 1000–120000;
- `dedupe_capacity` 1–4096 y `dedupe_window_ms` 1000–86400000;
- `capability_count` 1–64.

Los valores 1000 ms heartbeat, 5000 ms watchdog, 64 entries y una hora de
dedupe usados en fixtures son **ejemplos interoperables**, no límites físicos
aceptados para HydroBox. La implementación selecciona valores tras presupuesto
de placa y failure tests; Edge exige `watchdog_ms >= 3 * heartbeat_ms`.

`CAPABILITY kind=sensor` required:

- `key`, `unit`, `min_period_ms`.

`CAPABILITY kind=actuator` required:

- `key`, `operations` CSV, `safe_state=0`, `max_on_ms`;
- `feedback=none|output|physical`.

Edge exige exactamente las seis sensor keys y seis actuator keys canónicas o
entra `DEGRADED_HARDWARE`; no auto-mapea aliases. Valores físicos de
`min_period_ms` y `max_on_ms` siguen TBD. `CAPS_END.count` debe coincidir con
READY, frames recibidos y keys únicas.

`SESSION action=activate` repite `edge_session` y `boot_id`. Hasta recibirla,
Arduino permanece safe y responde `NOT_READY` a COMMAND. Una sesión nueva
invalida frames operativos de la anterior, pero no autoriza reejecutar commands.

## 7. Heartbeat, reconnect y watchdog

Cada lado emite `HEARTBEAT` con `edge_session`, `boot_id`, `role`, `uptime_ms` y
`safety=safe|armed`; Arduino puede incluir `queue_depth`.

- Edge envía heartbeat al periodo negociado;
- Arduino arma watchdog solo después de `SESSION activate`;
- al perder heartbeat durante `watchdog_ms`, Arduino aplica safe state a todos
  los actuadores, cancela ejecuciones y deja de aceptar commands;
- el timeout produce evidencia `WATCHDOG_TIMEOUT` y estados safe cuando vuelva
  el enlace; no se retiene una orden para ejecutarla al reconectar;
- reconnect siempre repite handshake/capabilities/session;
- `boot_id` nuevo marca todo command en vuelo como resultado desconocido o
  interrumpido; Edge reconcilia y **no replay automático** de `run_for`;
- un `seq` duplicado/gap se registra, pero command dedupe depende de UUID.

## 8. Commands

Campos comunes required:

- `edge_session`, `boot_id`, `command_uuid`, `operation`,
  `expires_uptime_ms`.

Operaciones:

| `operation` | Fields adicionales | Semántica |
|---|---|---|
| `set_state` | `actuator_key`, `state=0|1` | aplicar estado lógico si capability/safety lo permite |
| `run_for` | `actuator_key`, `duration_ms` | activar y volver a safe state localmente |
| `all_off` | ninguno | preemptar y aplicar safe state a todos |

`expires_uptime_ms` es la fecha límite de **aceptación** en el boot indicado. Si
el deadline llegó, Arduino responde `COMMAND_EXPIRED` sin efectos. No ordena
truncar un `run_for` ya accepted. Edge conserva además el `expires_at` UTC
central, limita el horizonte a una hora y nunca envía/reintenta después de él.

`duration_ms` está limitado por la capability `max_on_ms`, aunque el framing
admite hasta 86400000. `set_state=1` solo se acepta si la capability y la policy
física permiten latch; bombas dosificadoras pueden declarar únicamente
`run_for`. `all_off` tiene prioridad, preempta comandos activos y produce un
resultado terminal `PREEMPTED` para cada uno antes de su propio completed.

## 9. Dedupe e idempotencia

Arduino mantiene una cache acotada de UUID, digest del payload canónico y último
resultado durante al menos `dedupe_window_ms` y `dedupe_capacity` entries.

- UUID nuevo + válido: validar/reservar y emitir accepted;
- mismo UUID + mismo payload: reemitir estados cached, nunca reejecutar;
- mismo UUID + payload distinto: terminal `IDEMPOTENCY_CONFLICT`;
- UUID evicted: `UNKNOWN_COMMAND`; Edge no reintenta fuera de la ventana;
- el retry serial usa el mismo UUID, mismo payload y mismo
  `expires_uptime_ms`; `seq` puede
  cambiar porque identifica transmisión, no command;
- cache en RAM puede perderse al reboot; `boot_id` evita asumir dedupe durable.

La implementación puede persistir dedupe solo si el presupuesto de escritura y
desgaste está probado; v1 no lo exige. Ante reboot, seguridad y no replay tienen
prioridad sobre intentar completar automáticamente una dosis ambigua.

## 10. ACK, ERROR y estado reportado

`ACK stage=accepted` significa únicamente:

- frame, versión, sesión, UUID, capability, argumentos, deadline y safety válidos;
- command reservado/encolado y dedupe registrado.

No significa relay aplicado ni bomba operando.

`ACK stage=completed` requiere `basis`:

- `output_applied`: el controlador aplicó el nivel/salida, sin feedback de carga;
- `feedback_verified`: un feedback físico independiente confirmó el resultado;
- `safe_state_applied`: el supervisor aplicó OFF/safe state.

Nunca etiquetar `output_applied` como confirmación de caudal, luz o movimiento.
Para `run_for`, completed ocurre después de aplicar ON, transcurrir el tiempo con
supervisión y aplicar OFF. Cada cambio genera `STATE` con `actuator_key`,
`state`, `basis`, `uptime_ms` y `command_uuid` cuando procede.

`ERROR` contiene `scope=frame|link|command`, `code`, `terminal=0|1`,
`uptime_ms` y, si se conocen, `ref_seq`, sesiones, `command_uuid` y `stage`.

Catálogo mínimo estable:

```text
BAD_CRC FRAME_TOO_LONG TRUNCATED_FRAME BAD_SYNTAX NON_ASCII
UNSUPPORTED_VERSION UNSUPPORTED_TYPE MISSING_FIELD UNEXPECTED_FIELD
DUPLICATE_FIELD NON_CANONICAL INVALID_VALUE NOT_READY SESSION_MISMATCH
UNKNOWN_SENSOR UNKNOWN_ACTUATOR UNSUPPORTED_OPERATION COMMAND_EXPIRED
BUSY IDEMPOTENCY_CONFLICT SAFETY_LIMIT HARDWARE_FAULT WATCHDOG_TIMEOUT
PREEMPTED UNKNOWN_COMMAND INTERNAL_ERROR
```

Un error antes de accepted no crea ejecución. Un error terminal después de
accepted cierra el command como failed/expired/preempted. Edge conserva la
diferencia y nunca promociona `sent` a ACK.

## 11. Retry, timeout y QUERY

Defaults propuestos para simulación, sujetos a validación de placa:

| Evento | Policy Edge |
|---|---|
| handshake sin READY/CAPS | timeout 3000 ms, hasta 3 intentos, luego degraded |
| COMMAND sin accepted | 750 ms, 2 retries del mismo UUID/payload si deadline vigente |
| accepted set_state/all_off sin terminal | QUERY a los 2000 ms; no command nuevo |
| accepted run_for sin terminal | QUERY tras `duration_ms + 2000`; no reejecutar |
| heartbeat perdido | Arduino watchdog negociado; Edge marca hardware offline |

`QUERY target=command` requiere `command_uuid`; Arduino reemite el ACK/ERROR
cached o `UNKNOWN_COMMAND`. `QUERY target=states` provoca snapshot STATE de las
capabilities actuales. Tras completion timeout, Edge consulta; no vuelve a
ordenar una dosis ya accepted.

## 12. Telemetría

Cada sensor produce un frame `TELEMETRY`. Los seis frames de un ciclo comparten
`batch_seq`, `batch_size=6` y usan `index` 0–5 único. Identidad de batch:
`(boot_id, batch_seq)`.

Required:

- sesiones, `batch_seq`, `batch_size`, `index`, `sensor_key`, `status`, `unit`,
  `uptime_ms` de captura.

Si `status=ok`, `value` numérico es required y `error_code` está prohibido. Si
`status=missing|error`, `error_code` es required y `value` está prohibido. Por
tanto `value=0` sigue siendo lectura real.

Tokens de unidad v1:

| sensor | unit |
|---|---|
| `ph` | `pH` |
| `orp` | `mV` |
| `water_temperature` | `degC` |
| `water_level` | `cm` |
| `air_temperature` | `degC` |
| `air_humidity` | `percent` |

Edge valida unit contra sensor key, agrupa hasta un timeout de batch y persiste
lecturas válidas sin inventar las faltantes. Un batch parcial es observable; no
arrastra indefinidamente el último valor ni le asigna un timestamp reciente.

## 13. Safety obligatorio

- todas las salidas se configuran en safe state antes de serial/sensores;
- reset, brownout, parser error o sesión ausente no activa actuadores;
- watchdog aplica safe state sin depender de Edge;
- `max_on_ms` se impone localmente incluso si Edge sigue conectado;
- `run_for` usa reloj monotónico y siempre agenda OFF antes de ACK completed;
- `all_off` tiene semántica única, no aliases por relay polarity;
- active-low vive solo en HAL/pin config, nunca en commands lógicos;
- unknown/invalid frame no recibe ACK exitoso;
- una falla al aplicar OFF es `HARDWARE_FAULT`, no completed;
- el estado de boot/reconnect se reporta antes de aceptar trabajo nuevo.

Los valores concretos de max-on, restricciones de simultaneidad y feedback
dependen de la auditoría eléctrica y permanecen HARDWARE GATE.

## 14. Compatibilidad y evolución

- v1 no acepta `ON`, `BAON`, `BON1`, `LAMPOFF`, `ALL_OFF` ni `OK:<cmd>` como
  frames válidos;
- cualquier adapter legacy temporal vive en Edge, deshabilitado por defecto y
  separado del parser v1; firmware final no autodetecta dialectos ambiguos;
- fields `x_` son extensiones opcionales; un nuevo field obligatorio necesita
  nueva major;
- cambios de semántica, CRC, framing, key o lifecycle requieren versión major y
  HARD GATE;
- Edge y firmware se implementan independientemente contra los mismos fixtures;
- durante rollout, mismatch de versión deja hardware safe/degraded; no fallback
  silencioso a legacy.

## 15. Fixtures y conformidad

`fixtures/golden_frames.json` incluye HELLO/READY/capabilities/session,
heartbeat, command, ACK por etapas, state, telemetría cero/missing, error y query,
además de casos CRC, truncado, versión, tipo, required fields, duplicados y orden.

`protocol/reference/hydrobox_protocol_v1.py` es una implementación de referencia
no productiva. Solo demuestra que la especificación es ejecutable. Conformidad
requiere:

1. codec Edge independiente pasa todos los golden y negativos;
2. codec firmware independiente pasa los mismos bytes en pruebas host/native;
3. property/fuzz tests nunca cambian salidas ante frame inválido;
4. simulator prueba lifecycle, retries, dedupe, reset y watchdog;
5. implementación real añade pruebas de target/recursos antes de flash.

Comando actual de referencia:

```text
.venv\Scripts\python.exe -m unittest -v \
  protocol.tests.test_protocol_v1 protocol.tests.test_protocol_v1_simulator
```

## 16. Decisiones aceptadas

- `DEC-039`: framing ASCII canónico, LF, 512 bytes y CRC16-CCITT-FALSE.
- `DEC-040`: handshake con sesiones, boot ID y catálogo de capabilities.
- `DEC-041`: ACK accepted/completed y basis honesto de evidencia.
- `DEC-042`: UUID + deadline monotónico + dedupe acotado; reboot nunca replay
  automático.
- `DEC-043`: safe boot, watchdog, max-on y `all_off` lógico preemptivo.

La aceptación de este paquete autoriza implementar el contrato en simuladores
Edge y firmware. No autoriza pinout, flash, wiring, cargas, deployment ni
secretos.

## 17. Checklist HD-006

- [x] framing/version/CRC/límites exactos;
- [x] IDs, sesiones, handshake y capabilities;
- [x] accepted/completed/error/reporting sin fake ACK;
- [x] timeout, retry, QUERY, dedupe, expiry y reboot;
- [x] heartbeat, watchdog, safe boot, max-on y all-off;
- [x] telemetría batch, unidades, zero/missing/error y freshness;
- [x] invalid frames y evolución/compatibilidad legacy;
- [x] fixtures golden + negativos y codec de referencia;
- [x] aceptación explícita de `DEC-039`–`DEC-043`;
- [ ] implementación Edge/Firmware, target tests y hardware (fuera de HD-006).
