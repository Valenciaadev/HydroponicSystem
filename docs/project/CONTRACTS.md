# HydroBox — Contratos canónicos y compatibilidad

## Lectura local de políticas instaladas — 2026-11-10

Extensión compatible y explícita V4 del IPC de recuperación en el mismo Edge:
`policy_page`, permiso `policies.installed.read`, ocho definiciones por página,
cursor UUID y revisión instalada. V1–V3 no cambian. No escribe políticas ni
ejecuta acciones. Ver [contrato y límites](DESKTOP_LOCAL_POLICY_READS.md).
Productor y cliente Desktop V4 explícito en verificación local; no conexión de
GUI ni despliegue real todavía. Los clientes seleccionados por GUI siguen V2/V3.

Actualizado: **2026-09-16**

Estado: **FASE 8A — CONSOLIDADO**

Este documento registra los contratos que existen realmente en los tres
repositorios y separa el Core canónico de los adaptadores legacy. No define
todavía el protocolo MQTT, serial ni la API central definitivos.

Fuentes auditadas:

- Desktop `feature/db-v2` hasta `8dbd67d`, incluyendo SQL Core v4, repositories,
  services y tests;
- Web/Backend `feature-valencia` hasta `50e4248`; funcional `b0b2b4a`;
- Mobile `feature-valencia` publicado hasta `0b7f10c`;
- `DECISIONS.md`, `ARCHITECTURE.md` y `AUTOMATION_DESIGN.md`.

## 1. Clasificación

- **CANONICAL / IMPLEMENTED:** existe en Desktop DB v2/Core v4 y está respaldado
  por código/tests.
- **TRANSITIONAL:** existe y opera localmente, pero no es el contrato objetivo.
- **LEGACY:** pertenece al Web/Mobile/Edge recuperado y solo sirve como entrada
  para una migración diseñada.
- **PLANNED:** dirección aceptada, aún no implementada.
- **PROPOSED:** requiere una decisión posterior antes de implementarse.

Regla de precedencia para describir el presente:

```text
código/SQL/tests reales
→ decisiones aceptadas
→ documentación canónica
→ referencias legacy
```

Una discrepancia no autoriza a cambiar un identificador compartido. Los cambios
incompatibles de contrato son HARD GATE.

## 2. Identidades lógicas canónicas

Los IDs autoincrementales son detalles internos de persistencia. Los contratos
entre capas/repositorios deben utilizar keys lógicas y, para ocurrencias, UUIDs
estables.

### 2.1 Sensores

| `sensor_key` | Nombre | Unidad | Estado |
|---|---|---|---|
| `ph` | pH del agua | `pH` | CANONICAL / IMPLEMENTED |
| `water_temperature` | Temperatura del agua | `°C` | CANONICAL / IMPLEMENTED |
| `orp` | Potencial ORP | `mV` | CANONICAL / IMPLEMENTED |
| `water_level` | Nivel del agua | `cm` | CANONICAL / IMPLEMENTED |
| `air_temperature` | Temperatura del aire | `°C` | CANONICAL / IMPLEMENTED |
| `air_humidity` | Humedad del aire | `%` | CANONICAL / IMPLEMENTED |

`sensor_key` identifica una magnitud lógica, no un pin, bus o dispositivo.

### 2.2 Actuadores

| `actuator_key` | `actuator_type` | `safe_state` | Estado |
|---|---|---:|---|
| `flora_grow_pump` | `dosing_pump` | 0 | CANONICAL / IMPLEMENTED |
| `flora_micro_pump` | `dosing_pump` | 0 | CANONICAL / IMPLEMENTED |
| `flora_bloom_pump` | `dosing_pump` | 0 | CANONICAL / IMPLEMENTED |
| `water_pump` | `water_pump` | 0 | CANONICAL / IMPLEMENTED |
| `led_lamp` | `light` | 0 | CANONICAL / IMPLEMENTED |
| `fan` | `fan` | 0 | CANONICAL / IMPLEMENTED |

Todos los estados son lógicos: `0=off`, `1=on`. Active-low, B1/B2/B3, GPIO,
serial y tiempos de calibración no forman parte de este contrato.

### 2.3 Nutrientes

| `nutrient_key` | Actuador lógico asignado | Estado |
|---|---|---|
| `flora_grow` | `flora_grow_pump` | CANONICAL / IMPLEMENTED |
| `flora_micro` | `flora_micro_pump` | CANONICAL / IMPLEMENTED |
| `flora_bloom` | `flora_bloom_pump` | CANONICAL / IMPLEMENTED |

La relación nutriente↔actuador está protegida por FK compuesta. No se debe
inferir a partir de nombres de UI ni aliases físicos.

### 2.4 Cultivos

| `crop_key` | Nombre | Duración Core |
|---|---|---|
| `lettuce` | Lechuga | `NULL` |
| `spinach` | Espinaca | `NULL` |
| `chard` | Acelga | `NULL` |
| `arugula` | Rúcula | `NULL` |
| `basil` | Albahaca | `NULL` |
| `mustard` | Mostaza | `NULL` |

Las duraciones hardcodeadas en clientes legacy no son datos oficiales. Existe
como máximo un `crop_cycle` activo global, protegido por DB.

### 2.5 Usuarios

Roles canónicos: `administrator`, `operator`.

Estados canónicos de cuenta: `requested`, `active`, `inactive`.

Web usa actualmente otra representación de roles/estado. Su equivalencia debe
diseñarse durante la migración de API y no asumirse por nombre.

## 3. Identificadores estables

| Dominio | Identificador estable implementado | ID numérico interno |
|---|---|---|
| Medición/batch | `event_uuid` | `measurement_batch_id` |
| Ciclo | `cycle_uuid` | `crop_cycle_id` |
| Comando | `command_uuid` | `actuator_command_id` |
| Aplicación de nutriente | `application_uuid` | `nutrient_application_id` |
| Regla Automation | `rule_uuid` | `automation_rule_id` |
| Ejecución Automation | `execution_uuid` | `automation_execution_id` |
| Evento outbox | `event_uuid` | `sync_outbox_id` |

Los IDs numéricos pueden aparecer dentro de una transacción/DB local, pero no
deben convertirse en identidad compartida de API, MQTT o Mobile.

## 4. Telemetría canónica

### 4.1 Persistencia

Un evento se divide en:

```text
measurement_batches
  event_uuid
  crop/cycle opcionales
  source_key + source_record_key opcional
  captured_at + ingested_at

measurement_values
  sensor_key (resuelto internamente a sensor_id)
  value
```

Invariantes:

- ausencia de fila = sensor sin lectura válida;
- `value=0` = lectura real y no missing;
- `event_uuid` aporta idempotencia;
- `(source_key, source_record_key)` puede aportar idempotencia del origen;
- Desktop usa actualmente `source_key=desktop`;
- no existe todavía un productor Python operativo de `sync_outbox`.

Mobile MB-005 aplica de forma publicada estas invariantes en presentación: unidad y
rango provienen de catálogos, `0` no se colapsa con missing, las series se
ordenan por `captured_at` y la zona local solo se aplica al render. El umbral UX
de antigüedad de 5 minutos es local/injectable y no sustituye health de sensor.

### 4.2 Tiempo

- Los `DATETIME(6)` Core representan UTC sin offset almacenado (`UTC naive`).
- Cada sesión DB v2 ejecuta `SET time_zone = '+00:00'`.
- Entrada externa de telemetría debe llegar timezone-aware y convertirse a UTC.
- La UI convierte UTC a hora local solo en la frontera de presentación.
- Un payload futuro de API/MQTT debe transportar timestamps inequívocos con
  zona/offset; su formato exacto sigue PENDIENTE.

## 5. Comandos y estado de actuadores

### 5.1 Comandos implementados

| `command_key` | Campos requeridos | Semántica |
|---|---|---|
| `set_state` | `target_state` 0/1 | solicitar estado lógico persistente |
| `run_for` | `duration_ms > 0` | ejecutar temporalmente |

Campos de trazabilidad: `command_uuid`, `requested_by_user_id`, `requested_at`,
`expires_at` y timestamps por transición.

Lifecycle implementado:

```text
pending → sent → acknowledged
pending/sent → failed
pending → expired
```

`sent` significa que el adaptador local aceptó el handoff. No significa ACK
físico. `acknowledged` solo puede utilizarse cuando exista evidencia real.

### 5.2 Estado

`actuator_states` separa:

- `desired_state`: intención solicitada;
- `reported_state`: último estado físico confirmado o `NULL`;
- `availability_key`: `unknown`, `online`, `offline`;
- `desired_changed_at`, `reported_at`, `last_seen_at`.

No está permitido proyectar `desired_state` como `reported_state` ni fabricar
ACK para mantener una UI aparentemente sincronizada.

### 5.3 Resultado local del Service

`ActuatorCommandService` devuelve actualmente:

```text
accepted
command
command_uuid
actuator_command_id
tracking_error
```

Es un contrato Python local/transicional, no un payload API aprobado.

## 6. Dosificación

- La petición de dosis usa `actuator_key` + `amount_ml`.
- `DosingService` resuelve el nutriente por la relación canónica y convierte ml
  a duración mediante calibración física transicional.
- La orden durable resultante es `run_for` con `duration_ms`.
- Aceptación local no crea `nutrient_applications`.
- `nutrient_applications` representa aplicación real confirmada y requiere
  `application_uuid`, `amount_ml > 0` y `applied_at`.
- Dosificación manual permanece disponible junto a Automation.

## 7. Automation & Scheduling

Acciones implementadas:

- `set_state`;
- `run_for`;
- `nutrient_dose`.

Schedules implementados:

- `once`: `once_at_utc`;
- `daily`: `time_of_day` + timezone IANA;
- `weekdays`: lo anterior + días ISO `1=lunes ... 7=domingo`.

`next_run_at` y `scheduled_for` representan UTC. La hora recurrente se conserva
en hora local + timezone IANA. `misfire_grace_seconds` admite 1–3600; defaults de
dominio: 30 s para nutrientes y 300 s para otras acciones.

Lifecycle de ejecución:

```text
running | dispatched | skipped | failed
```

`dispatched` enlaza exactamente un `actuator_command`, pero no equivale a ACK
físico. El contrato relacional completo permanece en `AUTOMATION_DESIGN.md`.

## 8. Outbox

`sync_outbox` está IMPLEMENTADA como infraestructura DB, no como integración
operativa.

Campos contractuales disponibles: `event_uuid`, `event_type`,
`aggregate_type`, `aggregate_key`, `source_key`, `payload_version`, JSON
`payload`, `occurred_at`, estado/reintentos y timestamps de sincronización.

Estados: `pending`, `processing`, `synced`, `error`.

Los ejemplos de `event_type` en comentarios SQL son ilustrativos, no un catálogo
aceptado. Ownership, retención, orden, conflictos e idempotencia end-to-end
siguen PENDIENTES.

## 9. Web API actual — LEGACY / TRANSITIONAL

No tiene prefijo de versión ni middleware de autenticación visible en
`routes/api.php`.

| Método/ruta | Entrada/salida observada |
|---|---|
| `POST /api/login` | `email`, `password`; devuelve `success/message/user` sin token |
| `GET /api/actuadores` | filas Eloquent legacy sin envelope |
| `GET /api/config-sensores` | filas Eloquent legacy sin envelope |
| `GET /api/nutrientes` | filas Eloquent legacy sin envelope |
| `GET /api/registro-mediciones` | filas legacy con columnas fijas |
| `GET /api/seleccion-hortalizas` | filas legacy |
| `GET /api/sensores` | filas legacy |
| `GET /api/hortaliza/actual` | fila seleccionada o `null` |
| `POST /api/hortaliza/cambiar` | `id_hortaliza`; devuelve `success/selected` |
| `POST /api/actuador/estado` | `id_actuador`; devuelve `estado_actual` |
| `POST /api/actuador/cambiar-estado` | `id_actuador`, `estado`; devuelve registro legacy |

Los dos endpoints de mutación llaman stored procedures que no aparecen en las
migrations versionadas auditadas. Esto es una dependencia de despliegue no
reproducible, no evidencia de que la DB esté corrupta.

Mobile MB-003 ya no consume estas rutas de dominio en el source publicado. Se
mantienen como rollback hasta demostrar cero uso operacional.
MB-004 lleva el control de actuadores/dosing a commands e intents API; la
migración está publicada y verificada en CI `35081160677`.

### 9.1 Dominio Mobile API v1 — IMPLEMENTADO / VERIFICADO / PUBLICADO

- catálogos: `catalogs/sensors`, `catalogs/crops` y rangos por `crop_key`;
- ciclo activo: `cycles?active=true`; transición mediante `PATCH` + `POST`
  idempotente por UUID;
- telemetría: `telemetry/measurements` con UTC, readings por `sensor_key` y
  cursor opaco;
- cada request obtiene Bearer renovable y un único `site_key`; cero/múltiples
  sitios fallan cerrado;
- `401` invalida sesión, `403` conserva sesión y los errores usan Problem
  Details sin filtrar tokens/cuerpos;
- no hay fallback automático a rutas legacy ni IDs autoincrementales.

Evidencia Mobile: `b59726b`–`0b7f10c`; CI `35060435836` pasa 40/40 tests,
`lintDebug` y `assembleDebug`. Esto elimina consumidores estáticos conocidos,
pero no autoriza retirar rutas Web sin evidencia operacional de cero uso.

## 10. MQTT actual Web/Mobile — LEGACY / TRANSITIONAL

Contrato observado:

```text
topic: hydrobox/actuators/{deviceId}/set
QoS: 1
retained: false en Mobile
switch payload: {"on": true|false}
dose payload: {"dose_ml": integer}
```

Aliases físicos observados:

| Alias MQTT | Interpretación legacy | Equivalente lógico canónico |
|---|---|---|
| `doser_a` | Flora Micro | `flora_micro_pump` |
| `doser_b` | Flora Grow | `flora_grow_pump` |
| `doser_c` | Flora Bloom | `flora_bloom_pump` |
| `pump` | bomba de agua | `water_pump` |
| `light` | lámpara | `led_lamp` |
| `fan` | ventilador | `fan` |

La tabla solo documenta el mapeo que existe en código legacy. No aprueba esos
aliases como protocolo objetivo.

Faltan command/correlation ID, versionado, expiration, deduplicación, respuesta,
ACK accepted/completed, error y reported state. Web silencia errores de publish;
Mobile cambia estado de UI al publicar. Ninguno demuestra ejecución física.

## 11. Mapeo de telemetría legacy

| Core `sensor_key` | Web/Mobile legacy | Observación |
|---|---|---|
| `ph` | `ph_value` | compatible por adaptación |
| `orp` | `ce_value` (fallback Mobile `orp_value`) | `ce_value` contiene ORP histórico, no CE canónica |
| `water_temperature` | `tagua_value` | columna fija legacy |
| `water_level` | `us_value` / `ultrasonico` | Core usa cm; Mobile muestra rangos estáticos en % |
| `air_temperature` | `tam_value` / `temp_ambiente` | columna fija legacy |
| `air_humidity` | `hum_value` / `humedad` | columna fija legacy |

Web legacy usa `fecha` sin contrato de zona visible. Mobile MB-003 ya consume
`captured_at` UTC del API v1; el dato legacy no debe sincronizarse como UTC sin
una conversión diseñada.

## 12. Discrepancias cross-repo confirmadas

### 12.1 IDs de cultivos

El cliente Mobile previo a MB-003 hardcodeaba 3=Rúcula y 4=Acelga mientras Core
v3 fresh produciría 3=Acelga y 4=Rúcula. MB-003 lo resuelve mediante
`crop_key`. Por tanto:

- no existe compatibilidad por ID numérico;
- no se debe apuntar Mobile al Core confiando en esos valores;
- la API v1/Mobile usan `crop_key`; el ID legacy solo puede existir en rollback.

### 12.2 Estado de actuadores

- Desktop: `desired_state != reported_state`, command lifecycle durable.
- Web: publica MQTT y actualiza `estado_actual` inmediatamente.
- Mobile: publica MQTT y cambia estado local inmediatamente.

Web/Mobile representan intención como si fuera estado actual. La migración debe
separar solicitud, aceptación y confirmación.

### 12.3 Rango/unidad de nivel

Core define la unidad de `water_level`; Mobile MB-003 presenta la unidad/rango
del catálogo en vez de porcentajes estáticos. Cualquier conversión física sigue
dependiendo de calibración/altura y no puede inventarse en cliente.

### 12.4 Duración de cultivos

Core puede dejar `default_cycle_days=NULL`. Mobile MB-003 usa la duración del
ciclo, luego la del catálogo y solo conserva el valor gráfico local como último
fallback; no vuelve a asociar duración por ID.

### 12.5 Seguridad e identidad

- API legacy devuelve identidad sin token de sesión/API y permanece solo por
  compatibilidad transicional.
- API v1 humana implementa token/refresh/logout/`me`, scopes y revocación; está
  publicada pero no desplegada.
- Mobile MB-002 ya no persiste `passwordPlain`: Room v4 elimina esa columna y
  la sesión queda cifrada con Android Keystore y fuera de backups.
- **RESUELTO EN MB-004:** Mobile ya no contiene MQTT directo ni sus
  credenciales/configuración; la unidad está publicada y verificada.

MB-003 retira el API de dominio legacy del cliente publicado; MB-004 retira
MQTT directo. No deben copiarse contratos legacy al objetivo.

### 12.6 Cache/offline Mobile — IMPLEMENTADO / VERIFICADO / PUBLICADO

MB-006 añade una proyección local de respuestas GET validadas; no crea una
segunda fuente de verdad ni sustituye Sync v1 Edge↔Core:

- estrategia network-first con fallback solo ante fallos transitorios;
- scope compuesto por usuario local y `site_key`, sin tokens ni secretos;
- freshness y max-age explícitos por clase de recurso;
- estado visible `live`, `cache_fresh`, `cache_stale` o `unavailable`;
- restore de sesión offline únicamente read-only y dentro de la vigencia del
  refresh cifrado; una respuesta online autenticada vuelve a verificar sesión;
- `401` y logout purgan el scope; escrituras aceptadas invalidan lecturas
  relacionadas;
- commands, dosing y cambio de cultivo nunca usan fallback/cola offline.

El store JSON atómico en `noBackupFilesDir` es una implementación local Mobile,
no un contrato API compartido. Sus commits `b6e5be7`–`6700725` y 55 tests están
publicados; CI `35138093458` pasa test/lint/assemble y Mobile #7 está cerrada.

### 12.7 Alertas y ACK humano — IMPLEMENTADO / VERIFICADO / PUBLICADO

Core v6 es la autoridad de incidentes. El catálogo v1 incluye
`sensor_out_of_range`, `water_level_critical`, `telemetry_stale`,
`edge_offline`, `arduino_offline`, `actuator_offline`, `command_timeout`,
`dosing_failed` y `automation_failed`.

- lifecycle: `open → acknowledged → resolved`; resolver sin ACK previo también
  es válido, pero ACK no resuelve;
- una condición activa por `dedupe_key`; recurrir después de resolver crea otro
  `alert_uuid`;
- cero es dato, missing no es alarma inicial y `unknown != offline`;
- Web expone GET paginado/filtrado y POST ACK con `Idempotency-Key` UUID;
- Desktop usa actor `core_user`; API usa `api_user` + `api_uuid`, sin copiar IDs
  numéricos entre namespaces;
- Mobile puede cachear el GET scoped, pero ACK es únicamente online;
- ACK humano, entrega de transporte, PUBACK y ACK físico son conceptos
  independientes.

Los schemas HTTP viven en `Web/docs/api/openapi.json`; la semántica completa y
matriz de casos están en `ALERTS_NOTIFICATIONS_DESIGN.md` y `DEC-071`.

## 13. Ownership actual y objetivo

| Responsabilidad | Actual | Objetivo aceptado/pendiente |
|---|---|---|
| Catálogos lógicos Core | Desktop DB v2 | contrato compartido versionado |
| Calendario Automation | Desktop | Domain/Automation, nunca hardware |
| Acceso físico | Desktop sin owner físico activo; Edge/Firmware solo host-simulated | Edge Jetson → Arduino único |
| API | Laravel legacy + WB-003 v1 publicado para catálogos/ciclos/telemetría | API central completa y desplegada en servidor universidad |
| Mobile | Auth/dominio/commands/cache-offline/alertas v1 publicados; ACK humano online; MQTT directo retirado | API central; sin MariaDB/MQTT físico directo |
| Web | DB legacy + MQTT directo | backend/API sobre contratos canónicos |
| Estado físico | ACK/STATE confirmados solo en simulación host | Arduino ACK → Edge → servidor/clientes |
| Sync/offline | Sync v1 Edge/Core implementado sin deployment; cache Mobile read-only local separado | Edge/outbox/retry/idempotencia productivos y cache cliente acotado |

## 14. Contrato API aceptado y contratos aún pendientes

WB-002 produjo y cerró el diseño **ACCEPTED** en Web `a740fc5` + `c8d7c5b`:
`docs/api/openapi.json`, `docs/API_V1_DESIGN.md` y `docs/API_SECURITY.md`.
WB-003 lo implementa y publica en `659f5a4` + `d69ba23` para cinco catálogos,
cuatro operaciones de ciclos y dos de telemetría. Incluye envelopes de éxito/
Problem Details, keys/UUID, UTC `Z`, cursor, idempotencia y scopes; convive con
`/api/*` legacy. No existe transporte MQTT ni deployment.

WB-004 preserva commands en `actuator_commands` sin fake ACK. `DEC-053` resolvió
el gap de dosing mediante `dosing_requests`: la API persiste ml y Edge aplica
calibración/correlación después. Core v4 añade `automation_rules.version` para
ETag/`If-Match`; Desktop incrementa la versión en mutaciones propias.

Como Core v6 no contiene dimensión multi-sitio, `DEC-052` liga fail-closed cada
conexión `hydrobox_core` a un solo `HYDROBOX_CORE_SITE_KEY`. Es una contención
de seguridad transicional; multi-tenancy real sigue pendiente de diseño.

También quedaron aceptados:

- operator: lectura y ACK de alertas; administrator: mutaciones físicas,
  dosing, ciclos, Automation y usuarios;
- access token humano opaco de 15 minutos, refresh rotatorio de 30 días y
  revocación familiar ante reuse;
- principal de servicio Edge separado y limitado por `site_key`/`device_key`;
- receipts/idempotencia por al menos 90 días y ventana offline inicial de 30
  días;
- ownership de schemas sync especializados en HD-012, referenciados después
  desde OpenAPI.

Continúan pendientes de diseño o implementación:

- bootstrap/rotación concreta de identidad Edge sin secretos provisionales;
- validación conjunta de los adapters MQTT en broker efímero TLS/ACL;
- ownership central/local y resolución de conflictos;
- event types/payloads definitivos de outbox;
- implementación de endpoints de sync HD-012;
- adapter serial productivo, board wiring y validación HIL del protocolo v1.

WB-007 completó la auditoría y fija dos topics aceptados
backend→Edge bajo
`hydrobox/v1/sites/{site_key}/devices/{device_key}/{commands|dosing-requests}`.
El envelope aceptado usa schema v1, UUID, keys de sitio/dispositivo, UTC,
correlation/causation y expiry; QoS es 1 y retained es false. HD-012 conservaría
receipts y hechos durables Edge→servidor mediante HTTPS. El contrato canónico
machine-readable y sus golden fixtures viven en `protocol/mqtt/v1/`. Web ya
persiste bytes/metadata inmutables en outbox antes de publicar; Edge los valida
y persiste byte-idempotentemente en SQLite v3 antes del handoff. `handed_off`
solo indica entrega al coordinator físico local, nunca ACK o ejecución. Dosing
permanece `pending_calibration`. Nada de esto modifica la tabla MQTT legacy ni
acredita un deployment activo. Los adapters locales Web/Edge exigen mTLS,
QoS 1/no-retained y conservan PUBACK separado de persistencia/ACK físico. El
harness efímero valida el flujo completo con PKI/ACL desechables, bytes exactos,
persistencia previa al ACK, dedupe y casos negativos; no acredita un broker
institucional ni modifica el contrato de receipts HTTPS reservado a HD-012.

HD-003 documenta una propuesta coherente para estas fronteras en
`EDGE_SYSTEM_ARCHITECTURE_DESIGN.md`: autoridad por clase de dato, Edge como
único árbitro serial, MQTT TLS/no-retained con UUID/expiry/dedupe y Automation
headless en el sitio. Esos principios están **ACCEPTED** como
`DEC-032`–`DEC-035`; este resumen no aprueba topic names, payloads, estados ni
migrations, que siguen pendientes de contratos versionados.

La Fase 8B congela el Desktop existente y esta documentación, no inventa esos
contratos futuros. Su diseño pertenece principalmente a Fases 9–18.

`EDGE_RUNTIME_DESIGN.md` define únicamente fronteras internas y operación del
runtime Edge (`DEC-036`–`DEC-038`). No acepta nombres de topics, frames,
payloads, códigos ACK/ERROR ni cambios a las keys canónicas; esos contratos
compartidos siguen reservados para `HD-006` y las fases API/MQTT.

`ARDUINO_IO_AUDIT.md` mapea las keys canónicas a evidencia física recuperada,
pero no convierte `BON1`, `BAON`, pins, direcciones I²C ni textos `OK:<cmd>` en
contratos. Las contradicciones observadas prueban que el protocolo legacy no es
una base compatible; el protocolo v1 se especifica y acepta en `HD-006`.

El contrato físico v1 aceptado vive en `protocol/v1/SPEC.md`: framing ASCII acotado con
CRC, sesiones/capabilities, expiry por uptime, dedupe, ACK accepted/completed,
evidence basis, state, telemetry y watchdog. `DEC-039`–`DEC-043` están
**Accepted**. Fixtures, codec y simulador validan el contrato de referencia, pero
la adopción productiva en Edge/Firmware y la validación física siguen pendientes.

## 15. Política de evolución

- No renombrar/remapear keys canónicas sin HARD GATE.
- Extensiones compatibles deben documentar versión, consumidor y fallback.
- Nunca reutilizar una key con otra semántica/unidad.
- Diferenciar siempre `desired`, `sent`, `ACK` y `reported`.
- Todo payload de red futuro requiere versión e identificador idempotente.
- Los adapters legacy deben estar en fronteras explícitas y tener plan de retiro.
- Cada cambio cross-repo se implementa y prueba en commits separados por repo.
