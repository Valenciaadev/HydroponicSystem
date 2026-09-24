# HD-014 — UX operacional de health, freshness y comandos

Actualizado: **2026-09-23**.

Estado: **COMPLETADO / VERIFICADO / PUBLICADO**.

## 1. Objetivo

Desktop debe explicar qué sabe HydroBox y, con la misma claridad, qué todavía
no sabe. La interfaz no puede convertir disponibilidad de un adapter, escritura
en DB, publicación, entrega al Edge o estado deseado en evidencia física.

Este slice no cambia Core v5, Sync v1, MQTT v1 ni serial v1. Consume sus estados
existentes y mantiene las vistas desacopladas de serial/MQTT mediante un modelo
de presentación puro.

## 2. Fuentes de verdad

| Concepto UX | Fuente | Lo que acredita | Lo que no acredita |
|---|---|---|---|
| Conexión del gateway Desktop | `EdgeCommandGateway.status_snapshot()` | adapter local iniciado/disponible | Arduino online, ACK o ejecución |
| Health físico | reporte explícito Edge/health | estado observado y timestamp | estado actual si el reporte perdió freshness |
| Freshness de telemetría | `measurement_snapshots.captured_at` por sensor | antigüedad de la última lectura real | conectividad actual |
| Disponibilidad de actuador | `actuator_states.availability_key` | último estado proyectado | online actual si `last_seen_at` es antiguo |
| Estado solicitado | `actuator_states.desired_state` | intención vigente | estado físico |
| Lifecycle de command | `actuator_commands` | registro, handoff y terminal durable | `accepted` si no hay evento explícito |
| Estado reportado | `reported_state` + `reported_at` | última evidencia STATE | que corresponda al último command sin correlación durable |

Core v5 proyecta `command.completed` como `acknowledged`; por eso Desktop lo
presenta como **ejecución confirmada**. `command.accepted` conserva la orden en
`sent` y hoy no tiene una proyección específica en el Core local. La interfaz no
fabricará ese paso: lo mostrará únicamente cuando una futura fuente explícita lo
entregue.

## 3. Matriz canónica de health/freshness

| Estado | Semántica | Presentación |
|---|---|---|
| `unknown` | no existe evidencia o la fuente no ofrece health | Desconocido / sin evidencia |
| `online` | existe evidencia explícita y vigente | En línea / lectura reciente |
| `offline` | la fuente declaró indisponibilidad | Fuera de línea |
| `stale` | hubo evidencia, pero superó su max-age | Dato antiguo; no asumir offline |

Una fecha futura se presenta como `unknown` con detalle de reloj inconsistente.
El max-age inicial de telemetría y evidencia de actuador es **5 minutos**, igual
al modelo Mobile vigente. Es una política de presentación configurable en el
servicio, no una inferencia de safety ni una transición persistida.

El gateway simulado puede estar `online` como adapter local, pero su detalle
debe indicar **SIMULATION** y el health físico permanece `unknown`.

## 4. Matriz canónica de comandos

| Evidencia | Estado visual | Texto base |
|---|---|---|
| sin command | `unknown` | Sin comando reciente |
| `pending` | `requested` | Solicitud registrada |
| `sent` | `sent` | Enviado al Edge; pendiente de ACK |
| evento explícito accepted | `accepted` | Arduino aceptó; ejecución pendiente |
| `acknowledged` + timestamp | `completed` | Ejecución confirmada |
| `failed` | `failed` | La ejecución falló |
| `expired` | `expired` | La solicitud expiró |
| `reported_state` + `reported_at` | `reported` separado | Último estado físico reportado |

Un ACK tardío válido puede completar un command `pending|sent`; nunca revive
`failed|expired` ni hace retroceder un terminal. `reported` se presenta aparte
porque estado físico y lifecycle no son equivalentes.

## 5. Integración Desktop

- `services/operational_status.py`: normaliza timestamps y crea modelos de
  presentación sin importar PyQt, DB, serial o MQTT.
- `views/operational_status.py`: componentes visuales reutilizables.
- Actuadores: banner del gateway, desired/reported/disponibilidad/freshness y
  último lifecycle por tarjeta; actualización no modal y controles fail-closed.
- Sensores: freshness y última lectura por sensor; missing permanece distinto
  de cero.
- Inicio: las tarjetas recibidas muestran freshness y pasan a stale con el
  tiempo aun si no llega otro evento.
- Operator conserva lectura, pero no ve habilitadas mutaciones físicas. La
  restricción sigue `DEC-048`; Administrator conserva commands, dosing y
  Automation.

Los fallos de refresco se muestran dentro de la vista y conservan el último
estado conocido; no abren alertas repetitivas.

## 6. Pruebas obligatorias

- clasificación `unknown/online/offline/stale`, cero frente a missing y reloj
  futuro;
- reconexión del gateway y modo simulado explícito;
- `pending/sent/accepted/completed/failed/expired` sin fake ACK;
- ACK tardío sin regresión terminal (servicio/repository existente);
- permisos: Operator no puede iniciar commands/dosing;
- smoke PyQt offscreen de banners, tarjetas y refresco no modal;
- suite Desktop y `git diff --check`.

## 7. Límites

- No se implementa un adapter productivo ni endpoint health local.
- No se añade polling serial/MQTT desde vistas.
- No se modifica el esquema ni la DB persistente del usuario.
- Alertas/dedupe/ACK de usuario pertenecen a HD-016.
- Observabilidad, logs correlacionados y métricas pertenecen a HD-015.
- HIL, wiring y accionamiento real permanecen bajo HARD GATE.

## 8. Evidencia de cierre local

- `OperationalStatusService` cubre health/freshness, lifecycle, timeout visual
  y estado reportado sin modificar el estado durable.
- Actuadores, Sensores e Inicio refrescan estados no modales cada 5 segundos;
  los controles físicos permanecen fail-closed por conectividad y rol.
- Los repositorios recuperan la última lectura no nula por sensor y el último
  command durable por actuador conservando cero, timestamps y orden estable.
- Dos capturas offscreen de Actuadores y Sensores fueron inspeccionadas en el
  tema oscuro; son evidencia visual local, no validación HIL.
- Suite Desktop: **126/126** pruebas, `pip check` y `compileall` satisfactorios
  con Python 3.10.11. Las pruebas focalizadas cubren reconexión, demora/timeout,
  ACK tardío, stale, permisos y separación command/reported.
- Implementación `18cceec` y continuidad `01019aa` están publicadas. CI Linux
  Desktop package `35944146180` pasó en amd64 y arm64; Desktop #19 está cerrada.
