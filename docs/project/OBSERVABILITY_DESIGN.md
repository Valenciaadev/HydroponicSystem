# HydroBox — diseño de auditoría y observabilidad

Estado: **HD-015 / IMPLEMENTED AND VERIFIED LOCALLY**

Actualizado: 2026-09-23

## 1. Objetivo y límites

HD-015 permite reconstruir un recorrido de telemetría, comando o ejecución de
Automation sin convertir logs en fuente de verdad ni fabricar estados físicos.
La primera implementación cubre Desktop y Edge, que son propietarios del Core
local y del runtime de sitio. Web y Mobile conservan su hardening específico en
WB-009 y MB-009.

No cambia schemas SQL, protocolo serial, MQTT v1, Sync v1, OpenAPI ni keys
canónicas. No abre endpoints, no despliega collectors y no incorpora secretos.

## 2. Identidades canónicas

| Flujo | Correlación primaria | Correlaciones auxiliares | Evidencia durable |
|---|---|---|---|
| command | `command_uuid` | MQTT `message_id`, `correlation_id` y serial UUID, todos ligados al command | Core `actuator_commands`, inbox/journal Edge, Sync events/receipts |
| dosing | `request_uuid` hasta calibración; después también `command_uuid` | `event_uuid` de confirmación | Core `dosing_requests`, command físico y `nutrient_applications` confirmadas |
| telemetry física | `boot_id` + `batch_seq` + `index` | `edge_session` solo para sesión; `batch_uuid`/`event_uuid` al mapear Sync | batch/sample/journal/outbox Edge y event/receipt Core |
| Automation | `execution_uuid` | `automation_rule_uuid`, `command_uuid` cuando fue despachada | `automation_executions` y command relacionado |
| API HTTP | `request_id` | ID de dominio del recurso | log de petición; las tablas/eventos de dominio siguen siendo la evidencia |
| MQTT | `message_id` | `correlation_id`, `causation_id` | outbox Core, inbox/journal Edge |

Un ID no cambia de significado al cruzar capas. No se genera un ID sustituto si
ya existe el ID de dominio, y `sent`, PUBACK o receipt de transporte nunca se
presentan como ACK físico.

## 3. Envelope de log

Los eventos estructurados usan UTC RFC3339 y estos campos estables:

- `timestamp`, `severity`, `logger`, `event`, `component`, `outcome`;
- IDs pertinentes: `request_id`, `event_uuid`, `batch_uuid`, `command_uuid`,
  `execution_uuid`, `message_id`, `correlation_id`, `causation_id`;
- contexto lógico acotado: `site_key`, `device_key`, `operation`, `status`,
  `error_code`, `duration_ms`, `attempts` y contadores agregados.

Producción usa JSON; DEV puede usar texto legible conservando los mismos pares.
Los nombres de evento son estables en `snake.case`, por ejemplo
`command.dispatch.accepted` y `telemetry.ingest.duplicate`.

Nunca se registran passwords, tokens, Authorization, material TLS, DSN,
payloads completos, lecturas crudas, filas DB, frames seriales continuos ni el
texto de excepciones externas. La redacción es recursiva por nombre y también
por valores secretos configurados. Los errores operativos exponen un
`error_code` estable y, cuando aporta diagnóstico, solo `exception_type`.

## 4. Métricas y health

Las métricas v1 se derivan de estado durable Edge y usan nombres/labels de baja
cardinalidad. Incluyen conteos por estado de commands, inbox MQTT, batches de
telemetría, outbox/receipts y journal. UUID, usuario, sitio o dispositivo no son
labels de métricas.

Health permanece separado de métricas e historial:

- `live`: el proceso no inició shutdown;
- `ready`: storage y enlace físico permiten operar aunque el remoto pueda estar
  degradado;
- estado por `store`, `serial`, `message_bus` y `central_api`, con códigos
  acotados y timestamps;
- ausencia o antigüedad de evidencia es `unknown`/`stale`, no `offline`
  inventado.

El diagnóstico local Edge expone únicamente JSON seguro mediante CLI. No inicia
serial, MQTT, HTTP ni hardware. Abrir un store viejo puede aplicar únicamente
las migrations compatibles normales del runtime; inspeccionar no elimina datos.

## 5. Historial y consultas operativas

El journal Edge admite filtros exactos por `aggregate_id` y `event_type`, con
límite obligatorio entre 1 y 1000. Devuelve primero los eventos más recientes y
los reordena cronológicamente dentro de la ventana para leer una traza. El
resultado nunca incluye payloads de command/MQTT/outbox; el diagnóstico público
solo presenta metadata del journal (`id`, tipo, aggregate y timestamp).

Recetas mínimas:

1. buscar `command_uuid` en Core `actuator_commands`;
2. usar el mismo UUID en la traza Edge;
3. confirmar journal de dispatch/ACK/STATE y outbox Sync;
4. confirmar event/receipt Core; no inferir ACK de un hueco;
5. para telemetry, comenzar por `boot_id:batch_seq`, correlacionar su batch y
   después el `event_uuid` Sync/Core.

Los timestamps se comparan como evidencia con freshness, no para imponer orden
global entre relojes. El orden causal usa sequence/batch/index, IDs y relaciones
durables; clock skew no autoriza reordenar ni descartar eventos válidos.

## 6. Retención, niveles y operación

- Desktop conserva rotación local acotada (2 MB, tres backups) hasta que exista
  un collector operacional aceptado.
- Eventos/receipts Sync conservan el mínimo aceptado de 90 días; pendientes no
  se podan automáticamente.
- `DEBUG`: detalles diagnósticos locales sin payload; `INFO`: transiciones
  normales; `WARNING`: retry/degradación/rechazo recuperable; `ERROR`: pérdida
  de capacidad o persistencia de evidencia fallida.
- Duplicados idempotentes son resultado esperado, no error. Conflictos de un
  mismo ID con otro contenido son rechazo auditable.

## 7. Matriz source → consumidor

| Source | ID | Log/metric | Historial | Consumidor |
|---|---|---|---|---|
| Desktop command service | `command_uuid` | creación, aceptación/rechazo y tracking | Core command | operador/soporte |
| Desktop Automation | `execution_uuid` → `command_uuid` | claim/skip/dispatch/fallo y resumen | execution + command | operador/soporte |
| Desktop telemetry ingest | `event_uuid` | inserted/duplicate/conflict | measurement/Core | soporte |
| Edge MQTT ingress | `message_id` → `command_uuid` | lifecycle + conteos | inbox + journal | soporte de sitio |
| Edge physical coordinator | `command_uuid` | intentos y terminales | inbox + journal + outbox | soporte de sitio |
| Edge telemetry | `boot_id:batch_seq` | complete/partial/gaps | batches + journal + outbox | soporte de sitio |
| Edge Sync | `batch_uuid`/`event_uuid` | retry/receipt | outbox + receipts | soporte/API |
| Web API/MQTT | `request_id` + ID dominio | pendiente WB-009 | Core/outbox/ingest | backend |
| Mobile | `request_id` + ID dominio | pendiente MB-009 | cache/UI, no autoridad | cliente/soporte |

## 8. Criterios de verificación

- logs JSON/text conservan los mismos campos y redactan recursivamente;
- ninguna prueba encuentra secretos o payloads sensibles en salida diagnóstica;
- una traza se limita, filtra y conserva orden causal dentro de la ventana;
- métricas sobreviven restart porque se derivan del store, sin IDs como labels;
- duplicate, retry, partial failure y clock skew conservan su evidencia;
- CLI diagnóstica no compone transports ni cambia estado de dominio;
- suites Desktop/Edge completas, compileall y `git diff --check` pasan.
