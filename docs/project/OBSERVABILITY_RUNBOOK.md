# HydroBox — runbook de trazabilidad operacional

Estado: **HD-015 / IMPLEMENTED LOCALLY**

Actualizado: 2026-09-23

Este runbook consulta evidencia existente. No ejecuta hardware, no reenvía
commands, no cambia estados y no requiere copiar secretos a la terminal.

## 1. Antes de diagnosticar

1. Anotar el entorno, sitio/dispositivo lógico y ventana UTC del incidente.
2. Obtener el ID visible más cercano: `command_uuid`, `execution_uuid`,
   `request_uuid`, `event_uuid` o `boot_id:batch_seq`.
3. No usar email, nombre, token, payload o valor de sensor como correlación.
4. Trabajar con acceso DB read-only y una copia del log cuando corresponda.
5. Conservar la diferencia entre no encontrado, pendiente, stale y fallido.

## 2. Desktop

Configuración:

```text
HYDROBOX_LOG_LEVEL=INFO
HYDROBOX_LOG_FORMAT=text|json
HYDROBOX_LOG_DIR=<optional-local-path>
```

Sin directorio explícito, Desktop usa el state dir normal del sistema. El
archivo `hydrobox-desktop.log` rota a 2 MB con tres backups. Para operación o
ingestión se usa `json`; DEV puede usar `text`.

Eventos principales:

- `command.created`, `command.dispatch.accepted|rejected|failed`;
- `command.tracking.failed`, `command.failure_persistence.failed`;
- `telemetry.ingest.inserted|duplicate|conflict`;
- `automation.execution.dispatched|skipped|failed`;
- `automation.tick.completed`, `automation.recovery.*`.

Un error en logs no sustituye el status durable. Confirmar siempre en Core.

## 3. Edge local seguro

Usar el entorno Edge ya configurado por el operador; no pasar credenciales en
argumentos. Estos comandos abren únicamente SQLite/lock local y no componen
serial, MQTT o HTTPS:

```text
python -m hydrobox_edge --self-test
python -m hydrobox_edge --diagnostics
python -m hydrobox_edge --trace-id <aggregate-id> --limit 100
```

`--diagnostics` muestra health por componente y conteos durables. `--trace-id`
acepta 1–1000 eventos y devuelve solo id/tipo/aggregate/timestamp, nunca el
payload del journal. Una base con schema compatible anterior puede ejecutar las
migrations normales no destructivas al abrirse; use una copia si la política
forense exige bytes inmutables.

Interpretación:

- `degraded_hardware`: store disponible, enlace serial no operativo;
- `degraded_remote`: operación local posible, remoto incompleto;
- `degraded_storage`: no aceptar trabajo nuevo como durable;
- `outbox_retrying > 0`: existe evidencia pendiente con al menos un intento;
- un journal sin terminal no prueba que el hardware no actuó.

## 4. Recorrido de un command

Consulta Core v5 read-only, sustituyendo el UUID por un parámetro de su cliente
SQL; no interpolar entrada no confiable:

```sql
SELECT
    ac.command_uuid,
    a.actuator_key,
    ac.command_key,
    ac.status_key,
    ac.requested_at,
    ac.sent_at,
    ac.acknowledged_at,
    ac.failed_at,
    ac.expires_at,
    ae.execution_uuid,
    ae.status_key AS automation_status,
    dr.request_uuid,
    dr.status_key AS dosing_status
FROM actuator_commands AS ac
JOIN actuators AS a
  ON a.actuator_id = ac.actuator_id
LEFT JOIN automation_executions AS ae
  ON ae.actuator_command_id = ac.actuator_command_id
LEFT JOIN dosing_requests AS dr
  ON dr.command_uuid = ac.command_uuid
WHERE ac.command_uuid = :command_uuid;
```

Después:

1. filtrar el log Desktop por el mismo `command_uuid`;
2. ejecutar `--trace-id <command_uuid>` en Edge;
3. consultar los eventos Sync aceptados y su receipt:

```sql
SELECT
    e.event_uuid,
    e.event_type,
    e.aggregate_key,
    e.correlation_uuid,
    e.causation_uuid,
    e.source_sequence,
    e.occurred_at,
    e.received_at,
    r.status_key AS receipt_status,
    r.error_code
FROM sync_ingest_events AS e
JOIN sync_event_receipts AS r
  ON r.sync_ingest_event_id = e.sync_ingest_event_id
WHERE e.aggregate_type = 'command'
  AND (
      e.aggregate_key = :command_uuid
      OR e.correlation_uuid = :command_uuid
  )
ORDER BY e.source_sequence;
```

PUBACK, `sent`, `command.received` y `command.accepted` son etapas distintas.
Solo la evidencia terminal aceptada actualiza `acknowledged|failed`; reported
state sigue siendo otra proyección.

## 5. Recorrido de Automation

```sql
SELECT
    ae.execution_uuid,
    ar.rule_uuid,
    ae.scheduled_for,
    ae.action_key,
    ae.status_key,
    ac.command_uuid,
    ac.status_key AS command_status,
    ae.started_at,
    ae.finished_at
FROM automation_executions AS ae
JOIN automation_rules AS ar
  ON ar.automation_rule_id = ae.automation_rule_id
LEFT JOIN actuator_commands AS ac
  ON ac.actuator_command_id = ae.actuator_command_id
WHERE ae.execution_uuid = :execution_uuid;
```

`dispatched` solo dice que el adapter aceptó la orden. Continuar la investigación
con `command_uuid`; no promover `dispatched` a ACK.

## 6. Recorrido de telemetría

Core:

```sql
SELECT
    mb.event_uuid,
    mb.source_key,
    mb.source_record_key,
    mb.captured_at,
    mb.ingested_at,
    COUNT(mv.sensor_id) AS reading_count
FROM measurement_batches AS mb
LEFT JOIN measurement_values AS mv
  ON mv.measurement_batch_id = mb.measurement_batch_id
WHERE mb.event_uuid = :event_uuid
GROUP BY
    mb.measurement_batch_id,
    mb.event_uuid,
    mb.source_key,
    mb.source_record_key,
    mb.captured_at,
    mb.ingested_at;
```

Si el origen es Edge, `source_record_key` enlaza la identidad física del batch.
Usar esa identidad con `--trace-id`; después buscar el Sync event por
`event_uuid` o `aggregate_key`. Cero es una lectura; `missing`/NULL es ausencia.

## 7. Fallos y decisiones

| Observación | Acción segura |
|---|---|
| ID duplicado, mismo contenido | tratar como replay idempotente; no alertar como pérdida |
| ID duplicado, contenido distinto | conflicto permanente; preservar ambas fuentes y escalar |
| timestamps fuera de orden | usar sequence/batch/index y relaciones; registrar posible clock skew |
| response perdida tras commit | reintentar el mismo batch/UUID; verificar receipt durable |
| outbox con retry | revisar health/API y `error_code`; no borrar ni marcar sent manualmente |
| command sin terminal tras restart | conservar ambigüedad; Edge consulta, nunca reejecuta automáticamente |
| secreto/payload visible en log | detener distribución del log, sanitizar y abrir incidente de seguridad |

## 8. Qué no demuestra este runbook

- No acredita deployment, collector, dashboard o retención central.
- No acredita wiring, Arduino real, serial productivo ni HIL.
- No crea alertas ni ACK de usuario; pertenecen a HD-016.
- No completa el hardening Web/Mobile; WB-009 y MB-009 permanecen separados.
