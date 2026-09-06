# HD-009 — ACK y reported state end-to-end

Estado: **IMPLEMENTACIÓN EN PROCESO / SIMULATION ONLY**
Fecha: 2026-09-06

## Límite de esta fase

HD-009 conecta el protocolo físico v1 ya aceptado con las proyecciones de
estado existentes. No define todavía payloads HTTP/MQTT productivos, no abre
serial real, no cambia keys y no autoriza hardware.

## Mapeo de lifecycle

| Evidencia | Edge durable | Core `actuator_commands` | Efecto en `reported_state` |
|---|---|---|---|
| intención registrada | `received` | `pending` | ninguno |
| bytes entregados al transporte | dispatch journal | `sent` | ninguno |
| `ACK stage=accepted` | `accepted` | conserva `sent` | ninguno |
| `ACK stage=completed` con basis físico | `completed` | `acknowledged` | ninguno por sí solo |
| `ERROR terminal=1` | `failed`/`expired` | `failed`/`expired` | ninguno |
| `STATE` válido | outbox `reported_state` | sin transición | actualiza exclusivamente `reported_state` |

`accepted` no se añade como estado Core: el esquema ya distingue entrega
(`sent`) de ejecución confirmada (`acknowledged`), mientras Edge conserva la
etapa intermedia necesaria para retry/query. Esto evita una migration sin
perder trazabilidad.

## Reglas de proyección

- `command_uuid` RFC 4122 canónico se conserva sin remapeo.
- `completed` solo se acepta con `stage=completed` y basis
  `output_applied`/`safe_state_applied`.
- `reported_state` solo procede de `STATE`; nunca de desired ni de inferir el
  target del comando.
- La evidencia repetida es idempotente. Un evento anterior a `reported_at` no
  puede hacer retroceder el estado; evidencia conflictiva para el mismo
  instante se rechaza.
- Si `STATE` incluye `command_uuid`, el actuador debe coincidir con el comando
  Core.
- El timestamp de proyección es UTC timezone-aware en la frontera y se guarda
  como UTC naive conforme al contrato DB v2.
- Core v2 no tiene `expired_at`: conserva el deadline en `expires_at`, mientras
  el instante terminal permanece en el evento durable Edge. Añadir una columna
  requiere una decisión de esquema posterior; no se reutiliza `failed_at` con
  otra semántica.
- Los topics SQLite de Edge siguen siendo internos. El transporte y envelope
  distribuido API/MQTT continúan **PLANNED / PENDIENTE**.

## Dosificación

`nutrient_applications` continúa representando aplicación real confirmada. Un
ACK `accepted`, un write serial o un estado ON no bastan. Core actualmente no
conserva en `actuator_commands` el `amount_ml` ni una identidad durable de la
solicitud de dosis; por ello HD-009 no reconstruye cantidades desde duración o
calibración temporal. Ese enlace se diseñará antes de habilitar la creación
automática de aplicaciones, sin romper manual dosing.

## Pruebas requeridas

- Edge real contra firmware C++ real mediante subprocess host y bytes v1.
- UUID, accepted→completed, STATE ON/OFF, retry idempotente y safe state.
- Proyección Core separada para terminales y STATE.
- Duplicados, evidencia vieja, conflicto, error y expiry.
- Regresión completa Edge, firmware y Desktop/Core en DB temporal.
