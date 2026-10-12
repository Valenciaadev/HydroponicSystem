# Domain 7 — Automation & Scheduling Design

Fecha de cierre de diseño: 2026-09-04

Estado: **ACCEPTED PARA IMPLEMENTACIÓN**

## Alcance v1

Automation v1 permite múltiples reglas con nombre, enable/disable, edición, duplicado, eliminación lógica e historial. Los calendarios admitidos son:

- `once`: una fecha/hora concreta;
- `daily`: una hora local todos los días;
- `weekdays`: una hora local en días ISO seleccionados (`1=lunes` … `7=domingo`).

Las acciones admitidas son:

- `set_state`: `target_state` 0/1;
- `run_for`: `duration_seconds` positivo;
- `nutrient_dose`: `amount_ml` positivo, sin almacenar milisegundos físicos.

Quedan fuera de v1: cron, mensual, cada N minutos, reglas por sensores, Smart Rules y ML.

## Modelo relacional

### `automation_rules`

Define qué hacer. Contiene UUID estable, nombre, actuador, nutriente opcional, acción y payload tipado. Una FK compuesta garantiza que `nutrient_dose` use el actuador asignado al nutriente. Conserva `created_by_user_id`, estado enabled y `deleted_at`.

Invariantes:

- `set_state` requiere solo `target_state`;
- `run_for` requiere solo `duration_seconds`;
- `nutrient_dose` requiere `nutrient_id` y `amount_ml`;
- una regla eliminada debe quedar deshabilitada;
- la compatibilidad por `actuator_type` se valida también en Service porque MariaDB no permite un CHECK que consulte otra tabla.

### `automation_schedules`

Define cuándo. Existe exactamente un schedule por regla.

- `once_at_utc` solo se usa para `once`;
- `time_of_day` y `timezone_name` se usan para `daily/weekdays`;
- `next_run_at` es UTC y funciona como cursor durable;
- `misfire_grace_seconds` es configurable por schedule.

Defaults de Service:

- `nutrient_dose`: 30 segundos;
- otras acciones: 300 segundos.

El esquema admite 1–3600 segundos. Si una ocurrencia está fuera de gracia, se registra `skipped` y el cursor avanza directamente a la siguiente ocurrencia futura; no se ejecuta una cola histórica de acciones vencidas.

### `automation_schedule_weekdays`

Contiene días ISO 1–7. Solo `weekdays` puede tener filas y debe tener al menos una; estas reglas cruzadas se validan en Service/Repository.

### `automation_executions`

Representa una ocurrencia concreta. Guarda snapshot de actuador, nutriente, acción y payload para que editar una regla no reescriba el historial.

Estados:

- `running`: ocurrencia reclamada, todavía no entregada;
- `dispatched`: el adaptador aceptó la orden y existe `actuator_command_id`;
- `skipped`: venció la ventana de misfire y no se creó comando;
- `failed`: validación, persistencia o entrega falló.

`dispatched` **no significa** ACK ni ejecución física confirmada. El lifecycle físico continúa en `actuator_commands`.

La restricción `UNIQUE (automation_rule_id, scheduled_for)` evita duplicar una ocurrencia tras crash/restart. `actuator_command_id` también es único para impedir reutilizar una orden.

## Tiempos y zonas horarias

- Timestamps operativos se guardan como UTC naive en MariaDB, coherente con `connect_v2_db()`.
- Recurrencias guardan hora local y nombre IANA de zona.
- El cálculo usa `pytz` y produce `next_run_at` UTC.
- Horas inexistentes por DST avanzan hasta la primera hora local válida; horas ambiguas eligen la ocurrencia estándar de forma determinista.
- El timezone default de aplicación es `HYDROBOX_TIMEZONE` o `America/Mexico_City` mientras no exista configuración UI global.
- TZ-01 actualiza únicamente los datos `pytz` comunes; no migra `once_at_utc`,
  `next_run_at` ni ejecuciones existentes. Antes de operación física se debe
  revisar el cursor de recurrencias creado con datos antiguos. Ver
  `DESKTOP_TIMEZONE_DATA.md`; el gate de control físico sigue vigente.

## Concurrencia, crash y deduplicación

El claim de una ocurrencia es transaccional:

1. bloquea rule + schedule;
2. confirma que siguen enabled, no eliminados y que `next_run_at` coincide;
3. crea la ejecución o reconoce que ya existe;
4. avanza `next_run_at`;
5. deshabilita una regla `once` después del claim.

Una ejecución `running` abandonada por crash se marca `failed` al recuperarse; no se redispara automáticamente porque no puede saberse si el canal físico llegó a aceptarla.

## Flujo de capas

```text
AutomationEngine
  → AutomationRepository.claim_due_execution()
  → AutomationService.dispatch_execution()
      → ActuatorCommandService o DosingService
      → actuator_commands
      → método lógico del HardwareThread
      → serial actual
  → AutomationRepository.mark_dispatched()/mark_failed()
```

Automation Engine no conoce comandos seriales, pines, B1/B2/B3 ni calibración ml↔ms.

## Edición, duplicado y eliminación

- Editar actualiza rule/schedule en transacción y recalcula el próximo run; no cambia ejecuciones previas.
- Duplicar crea UUID nuevo, nombre derivado y queda deshabilitado por defecto para evitar ejecución accidental.
- Eliminar es soft delete, deshabilita la regla y elimina su cursor futuro, conservando historial.
- Reactivar recalcula el próximo run a partir del momento actual.

## Fresh install y upgrade

Fresh install agrega DDL numerado después de `17_schema_versions.sql` y seed de schema version 3.

Upgrade v2→v3 usa `database/core/migrations/003_automation_scheduling.sql`, crea las mismas cuatro tablas e inserta:

```text
version_number = 3
version_key = core-v3-automation-scheduling
```

La verificación debe cubrir fresh install y upgrade aislado en contenedores temporales.

## Criterios de aceptación

- Integridad de payloads y estados protegida por DB.
- Deduplicación de ocurrencias concurrentes.
- Misfires no accionan hardware fuera de gracia.
- Manual dosing sigue funcionando mediante wrapper compatible.
- Ninguna ejecución marca ACK físico.
- UI admin permite CRUD, enable/disable, duplicar e historial.
- Scheduler legacy deja de decidir calendarios al cerrar Domain 7.
