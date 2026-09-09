# HD-012 — Auditoría Sync / Offline / Outbox

Estado: **AUDIT COMPLETA / SUPERSEDIDA COMO PUNTO ACTIVO POR
`SYNC_OFFLINE_DESIGN.md`**
Fecha: 2026-09-06

Actualización 2026-09-09: WB-001/WB-002 están completados y publicados. La
dependencia quedó satisfecha; el diseño HD-012 continúa en
`SYNC_OFFLINE_DESIGN.md`. Las observaciones históricas de esta auditoría se
conservan sin reescribirlas como si hubieran estado implementadas entonces.

## Alcance

Se contrastaron Core v3, Desktop, Edge moderno, documentación aceptada y las
issues Web reales. No se cambió schema, no se creó transporte y no se promovió
ningún fake/topic interno a contrato compartido.

## Inventario real

| Componente | Implementado | No implementado / límite |
|---|---|---|
| Core MariaDB `sync_outbox` | UUID único, tipo/agregado/source, payload versionado, estados `pending/processing/synced/error`, intentos y fechas de retry/ACK | repository, productor transaccional, lease/claim, worker, destino y retención |
| Edge SQLite `command_inbox` | command UUID + hash/payload, lifecycle físico y recovery durable | ingest central, cursor durable y política de identidad offline |
| Edge SQLite `outbox` | orden por ID, idempotency key única, payload canónico, attempts y ACK local `sent` | versión de envelope, site/device, backoff/next attempt, reason por rechazo, retención/pruning |
| Productores Edge | telemetry sample/batch, command result y reported state | contrato central estable y mapeo a recursos API |
| `SyncCoordinator` | batch 1–1000, lock, attempts antes de I/O, ACK parcial validado y retry idempotente | timeout propio, clasificación permanente/transitoria, backoff durable, receipt/version |
| `SyncWorker` | flush periódico y tolerancia a `TransientAdapterError` | schedule durable; otros errores terminan el runtime; no command pull |
| `FakeCentralApi` | conectividad, ingestión idempotente/conflictiva, ACK parcial y command cursors en memoria | no es HTTP/MQTT, no autentica, no persiste ni fija schemas/topics |
| Desktop/Core telemetry ingress | UUID/UTC/source, zero/missing y replay idempotente | transporte productivo y envelope compartido |
| Web/API | rutas legacy existentes; WB-001 y WB-002 OPEN | OpenAPI v1, auth, ingestión batch y command feed objetivo |

Los stores no son réplicas equivalentes:

- MariaDB central será autoridad del historial sincronizado y dominio compartido;
- SQLite Edge es autoridad del journal/orden efectivo del sitio y hechos aún no
  sincronizados;
- `sync_outbox` Core es infraestructura Desktop transicional y no reemplaza la
  outbox Edge;
- broker/transporte nunca es source of truth.

## Cobertura ya disponible

- Core: cuatro tests SQL de workflow, JSON, UUID duplicado y coherencia
  `synced_at`.
- Edge: orden, replay/conflicto, ACK parcial, respuesta inválida, fallo después
  de ACK remoto, concurrencia serializada, reconnect y restart SQLite.
- Harness HD-011: escenarios offline/failure sin hardware ni red productiva.

## Gaps que deben resolver HD-012 y WB-002 juntos

1. Envelope central versionado: identidad de mensaje, site/device, source,
   event type, occurred/captured/ingested times, correlation/causation y límites.
2. Respuesta de ingestión por evento: accepted, duplicate, deferred o rejected
   con código estable; un HTTP 2xx/publish MQTT no basta.
3. Cursor de comandos durable, monotónico y scoped por sitio; restart no debe
   perder ni repetir ejecución.
4. Política retry: backoff+jitter, retry-after, clasificación de errores,
   máximos/observabilidad y protección contra loop cada 250 ms.
5. Ordering: append-only por UUID; orden local Edge explícito; no exigir orden
   global entre aggregates independientes.
6. Conflictos: mismo UUID + payload distinto falla; estados terminales no
   retroceden; configuración/reglas usan versión esperada, no last-write-wins.
7. Retención: conservar receipts/evidencia suficiente antes de pruning y definir
   backups/límites; hoy `sent`/`synced` no se eliminan.
8. Operación offline local: identidad/autorización y origen del command UUID
   requieren diseño de seguridad, no defaults DEV.

## Dependencia y gates

- `HD-012` declara dependencia de `WB-002`.
- WB-002 está OPEN y depende de WB-001, también OPEN, según GitHub al
  2026-09-06.
- WB-001 debe producir un baseline Web reproducible antes de diseñar la API
  central sobre el repo real.
- Cambiar source of truth, fijar envelope/topic incompatible, elegir identidad
  offline o modificar estados/schemas compartidos requiere el gate aplicable.
- Se puede avanzar en auditoría, tests de ports y diseño Proposed; no se debe
  implementar un adapter central productivo ni schema v4 antes del contrato.

## Secuencia segura

1. Completar WB-001 sin modernizar todavía la aplicación Web.
2. Ejecutar WB-002 como diseño/OpenAPI y contrastarlo con Core/Edge/Mobile.
3. Volver a HD-012, cerrar el contrato de sync y registrar decisiones Accepted
   solo con el gate necesario.
4. Implementar por commits separados: Edge store/worker, API ingest/feed,
   productores Core requeridos y pruebas cross-repo.
5. Validar disconnect/reconnect/restart/conflict/retention; deployment continúa
   separado y gated.
