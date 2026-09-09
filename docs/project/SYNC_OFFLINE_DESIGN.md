# HD-012 — Diseño Sync / Offline / Outbox v1

Actualizado: **2026-09-09**

Estado: **ACCEPTED / IMPLEMENTACIÓN EN PROCESO**. Este diseño especializa la
frontera mínima de WB-002 y no autoriza deployment, credenciales reales ni
acceso a hardware.

## 1. Objetivo y límites

HD-012 sincroniza hechos durables Edge→servidor mediante HTTPS y recupera
intents servidor→Edge mediante un feed HTTPS de catch-up. MQTT v1 sigue siendo
el fast path de commands/dosing; ambos ingresos convergen en el mismo inbox y
journal Edge. Ninguna respuesta HTTP, cursor o PUBACK equivale a ACK físico.

La primera versión cubre telemetría, recepción y resultado de commands,
reported state, recepción de dosing, aplicaciones confirmadas y health. No
ejecuta calibración, no crea evidencia ficticia y no implementa multi-tenancy:
la conexión Core continúa ligada fail-closed a un único `site_key`.

## 2. Autoridad y stores

| Dato | Autoridad mientras está offline | Autoridad convergida | Regla |
|---|---|---|---|
| journal físico, secuencia local y pendientes | SQLite Edge | SQLite conserva evidencia; servidor recibe proyección | nunca borrar un pendiente sin receipt terminal |
| historial sincronizado y dominio compartido | Edge hasta receipt | MariaDB Core | ingestión y proyección son atómicas |
| commands/dosing centrales | MariaDB Core | MariaDB Core | MQTT/feed transportan la misma identidad |
| ACK/STATE físico | Arduino→Edge | Core tras sync | `desired_state` nunca fabrica `reported_state` |
| cursores de catch-up | metadata SQLite Edge | cursor emitido por API | avanzar solo después del journal durable |
| transporte | ninguno | ninguno | MQTT/HTTPS no son source of truth |

`sync_outbox` Core continúa siendo la outbox de intents del backend. La tabla
`outbox` Edge contiene hechos físicos pendientes. El registro de receipts de
sync central es un store distinto y se incorporará al Core mediante schema v5.

## 3. Envelope HTTPS v1

`POST /api/v1/sites/{site_key}/sync/events` acepta 1–100 eventos:

```json
{
  "batch_uuid": "uuid",
  "payload_version": 1,
  "device_key": "edge_greenhouse_a",
  "events": [
    {
      "event_uuid": "uuid",
      "event_type": "command.completed",
      "payload_version": 1,
      "source_key": "edge_greenhouse_a",
      "source_sequence": 42,
      "occurred_at": "2026-09-09T08:00:00.000Z",
      "aggregate_type": "command",
      "aggregate_key": "uuid",
      "correlation_uuid": "uuid-or-null",
      "causation_uuid": "uuid-or-null",
      "payload": {}
    }
  ]
}
```

- `event_uuid` es estable. Edge lo deriva con UUID v5 de
  `site_key/device_key/idempotency_key` cuando el hecho no dispone de UUID
  propio; nunca se regenera en un retry.
- `source_sequence` es el ID monotónico de la outbox Edge. Solo impone orden
  dentro de un dispositivo; no existe orden global entre aggregates.
- `batch_uuid` es UUID v5 del dispositivo y la lista ordenada de event UUIDs.
  También se usa como `Idempotency-Key`, por lo que un retry conserva bytes
  semánticos e identidad.
- `occurred_at` conserva el momento observado/persistido por Edge; `received_at`
  lo asigna el servidor.
- correlation/causation son explícitos y nullable; no se infieren de texto.

## 4. Catálogo de eventos y payloads v1

Todos los payloads rechazan propiedades desconocidas. UUIDs usan formato
canónico y timestamps son RFC 3339 UTC `Z`.

| `event_type` | aggregate | Payload requerido | Proyección central |
|---|---|---|---|
| `telemetry.measurement_captured` | `measurement` | `measurement_uuid`, `boot_id`, `edge_session`, `batch_seq`, `batch_status`, `readings[]`; cada reading contiene `sensor_key`, `unit`, `status` y solo incluye `value` si es válida | `measurement_batches` + valores válidos; missing/error no se convierte en cero |
| `command.received` | `command` | `command_uuid`, `transport`, `received_at` | receipt de journal; puede avanzar `pending→sent`, nunca ACK |
| `command.accepted` | `command` | `command_uuid`, `boot_id`, `edge_session`, `uptime_ms`, `basis?` | conserva ACK accepted; Core permanece `sent` |
| `command.completed` | `command` | campos accepted + `basis` | `sent→acknowledged` solo tras validación/correlación |
| `command.failed` | `command` | `command_uuid`, `outcome` (`failed|expired`), `code`, `uptime_ms` | transición terminal sin regresión |
| `actuator.state_reported` | `actuator` | `actuator_key`, `state`, `basis`, `boot_id`, `edge_session`, `uptime_ms`, `command_uuid?` | actualiza únicamente reported/last-seen |
| `dosing_request.received` | `dosing_request` | `request_uuid`, `received_at` | receipt de journal; no calibra ni crea application |
| `nutrient.applied` | `nutrient_application` | `application_uuid`, `request_uuid`, `command_uuid`, `nutrient_key`, `actuator_key`, `amount_ml`, `evidence_basis`, `applied_at` | crea aplicación idempotente y enlaza la solicitud tras evidencia |
| `device.health_reported` | `device` | `status`, `observed_at`, `components` | conserva evento; la proyección UX/alertas pertenece a fases posteriores |

Los summaries internos `telemetry_batch` no cruzan la frontera sin lecturas.
Antes de sincronizar, Edge compone una sola medición con las muestras durables
del batch. Los items internos `telemetry` individuales permanecen como detalle
local y se marcan cubiertos únicamente cuando la medición compuesta obtiene
receipt.

## 5. Receipts y conflictos

La respuesta 202 contiene exactamente un receipt por evento solicitado, en el
mismo orden:

- `accepted`: evento y proyección comprometidos atómicamente;
- `duplicate`: mismo UUID, device y hash ya aceptados/rechazados; devuelve el
  receipt durable original sin reproyectar;
- `rejected`: error permanente versionado (`sync.unsupported_event`,
  `sync.payload_invalid`, `sync.identity_mismatch`,
  `sync.event_payload_conflict`, `sync.sequence_conflict` o
  `sync.window_exceeded`).

No existe receipt `deferred` en v1 porque WB-002 aceptó tres estados. Fallos
transitorios afectan la petición mediante 429/503/timeout y dejan todos los
items sin receipt local. Un conflicto del `Idempotency-Key` del batch completo
usa HTTP 409. La aceptación parcial nunca se infiere del HTTP global.

Estados terminales no retroceden. Un UUID repetido con payload distinto se
rechaza aunque llegue en otro batch. Configuración/Automation continúan usando
versión esperada y no last-write-wins.

## 6. Retry y backpressure

- Edge persiste `attempt_count`, `next_attempt_at`, `last_error_code` y receipt
  antes de liberar items.
- Backoff exponencial con jitter: 1 s inicial, 5 min máximo; `Retry-After`
  válido tiene prioridad y se limita a 15 min.
- Timeout de operación HTTPS: 15 s; la cancelación deja el batch reintentable.
- 401/403 pausan el adapter y requieren renovación/operación; no hacen spin.
- 409 de batch exige reconciliación; receipts `rejected` son dead-letter
  observables y no se reintentan automáticamente.
- No existe máximo destructivo de intentos: los hechos pendientes se conservan.
  Se eleva health degradado a los 10 intentos y error a los 100.
- El worker selecciona solo filas cuyo `next_attempt_at <= now`, máximo 100, y
  nunca repite el loop fijo de 250 ms cuando hay fallo remoto.

## 7. Command feed y cursor

`GET .../sync/commands?cursor=...&limit=...` entrega commands y dosing requests
del sitio/dispositivo en orden estable central. El cursor es opaco, firmado y
scoped por endpoint/site/device.

1. Edge solicita desde el cursor durable actual.
2. Valida identidad, expiry y contrato.
3. Persiste cada intent en el mismo `mqtt_inbox`/`command_inbox` usado por MQTT.
4. Solo tras persistir toda la página guarda `next_cursor` en metadata SQLite.
5. Si falla antes del paso 4, repite la página y la deduplicación impide ejecutar
   dos veces.

Leer el feed no marca `sent`, accepted ni acknowledged. `command.received` o
`dosing_request.received` informa posteriormente que el journal Edge lo aceptó.
El cursor nunca autoriza replay físico de órdenes ambiguas de una sesión Arduino
anterior.

## 8. Retención y ventana offline

- El servidor conserva events/receipts e idempotencia al menos 90 días.
- Edge conserva receipts locales al menos 90 días antes de pruning.
- Nunca se elimina un item pending, rechazado sin revisión o evidencia enlazada
  a un command/dosing no resuelto.
- La ventana automática inicial es 30 días. Evidencia antigua puede archivarse,
  pero ningún intent vencido se ejecuta ni se transforma en una key nueva.
- Pruning es una operación separada, transaccional, acotada y observable; queda
  fuera del primer slice hasta que ingest/feed estén validados.

## 9. Seguridad

- HTTPS con validación de hostname y CA; bearer Edge en archivo fuera del repo.
- Principal ligado a `site_key` y `device_key`, scopes `sync:write/read`.
- Un body no puede declarar otro device. Sitio ajeno se oculta como 404.
- Logs redactan Authorization/credential/token y no incluyen payloads completos.
- Bootstrap/rotación real de la identidad continúa bajo la fase de seguridad y
  deployment; tests usan fakes o credenciales efímeras.

## 10. Secuencia de implementación

1. Publicar schema/fixtures y OpenAPI especializado con validadores cruzados.
2. Core schema v5: receipt/event log durable y tests fresh/upgrade aislados.
3. Web: endpoint batch, validación, ingestión/proyección atómica y command feed.
4. Edge SQLite v4: retry/receipt/cursor durable y envelope mapper.
5. Adapter HTTPS real detrás del port; fake adopta el mismo contrato.
6. Pruebas cross-repo de disconnect/reconnect/restart/duplicate/conflict/partial.
7. Documentar operación; deployment y credenciales reales siguen gated.

### Core schema v5 implementado

El segundo slice materializa tres stores distintos:

- `sync_ingest_batches`: identidad del batch/Idempotency-Key, sitio,
  dispositivo, cantidad y hash de la petición;
- `sync_ingest_events`: log de eventos aceptados, con secuencia única por
  sitio/dispositivo, envelope completo y hash canónico;
- `sync_event_receipts`: resultado terminal original `accepted|rejected`.

`duplicate` se calcula al reencontrar el mismo UUID/identidad/hash y devuelve el
receipt original; no se persiste como cuarto estado. Un receipt accepted queda
ligado mediante FK compuesta al mismo batch, sitio, dispositivo, UUID y hash del
evento. Los receipts son inmutables. Fresh install, integridad y upgrade v4→v5
se verifican solo en MariaDB temporal; ninguna DB persistente fue migrada.

Core v5 conserva además `dosing_requests.command_uuid` para enlazar el comando
ejecutable calibrado por Edge aunque no exista una fila central con duración.
Si existe un `actuator_commands` central, una FK compuesta exige que ambos UUIDs
y el actuador coincidan. Así `nutrient.applied` puede completar la intención con
evidencia real sin que Web invente parámetros físicos.

## 11. Criterios de salida

- fixtures válidos/invalidos coinciden en Python/PHP/OpenAPI;
- retry tras timeout no duplica proyección;
- receipt parcial libera solo eventos terminales correspondientes;
- restart conserva orden, backoff, receipt y cursor;
- MQTT y catch-up convergen en un único journal;
- zero/missing, ACK stages y desired/reported permanecen distintos;
- no se tocó hardware, DB persistente, secreto ni deployment real.
