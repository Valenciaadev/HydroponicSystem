# HD-016 — Alertas y notificaciones

Actualizado: **2026-09-25**.

Estado: **COMPLETADO / VERIFICADO / PUBLICADO**. No autoriza
deployment, credenciales, hardware ni canales externos reales.

## 1. Hallazgos de auditoría inicial

- En el baseline Core v5 no existían tablas de alertas ni ACK humano.
- OpenAPI Web reservaba `GET /api/v1/sites/{site_key}/alerts` y
  `POST .../alerts/{alert_uuid}/acknowledgements`, con scopes `alert:read` y
  `alert:acknowledge`, pero no existen rutas, repositories o controllers.
- Mobile mantenía `NotificationScreen` como estado explícitamente no disponible
  y su manifiesto rechaza operaciones de alertas hasta HD-016.
- Desktop ya distingue freshness, disponibilidad, lifecycle de commands y
  reported state, pero esa presentación no es un incidente durable.
- Sync v1 conserva health Edge y hechos físicos reales. `sent`, PUBACK, HTTP,
  desired state y ausencia inicial de datos no constituyen alertas ni ACK.
- La Web legacy calcula mensajes transitorios; no es fuente del nuevo dominio.

Core v6, Desktop, API Web y Mobile materializan ahora el diseño. La evidencia y
el siguiente paso operativo se mantienen en `CURRENT_STATE.md`.

## 2. Ownership y semántica

Core será la fuente durable de incidentes compartidos. Un productor de dominio
evalúa evidencia confirmada; Web/API expone la proyección autorizada y los
clientes solo presentan/acuse. En cada entorno debe existir un único scheduler
productor activo, aunque la constraint de dedupe hace idempotente una carrera.

`alert acknowledgement` significa que una persona vio el incidente. No resuelve
la condición, no confirma hardware y nunca modifica commands, dosing,
Automation o reported state.

Lifecycle:

```text
condición aparece     open
usuario acusa         acknowledged
condición se recupera resolved
condición reaparece   nuevo alert_uuid
```

Una alerta acknowledged puede seguir activa. La resolución siempre proviene de
evidencia de recuperación. Los fallos terminales se resuelven cuando existe una
evidencia posterior satisfactoria para el mismo sujeto, no al acusarlos.

## 3. Persistencia Core v6

- `alerts`: incidente, severidad, sujeto, dedupe activa, resumen seguro,
  timestamps, conteo y lifecycle.
- `alert_events`: historial append-only `opened|repeated|acknowledged|resolved`
  con correlation UUID opcional e identidad tipada para eventos humanos.
- `alert_acknowledgements`: ACK humano idempotente, actor tipado y timestamp;
  uno por incidente. `core_user` usa FK real a Core; `api_user` usa el
  `api_uuid` Laravel y nunca copia un ID Web a una FK Core.
- `alert_notification_attempts`: resultado acotado de entrega por evento y
  canal, sin direcciones, tokens ni payloads secretos.

`active_dedupe_key` es igual a la dedupe key mientras el incidente está
`open|acknowledged` y pasa a `NULL` al resolver. Su índice único garantiza una
sola alerta activa por condición/sujeto sin impedir incidentes posteriores.

El cooldown inicial es 5 minutos: evaluaciones repetidas mantienen
`last_evaluated_at`, pero solo incrementan occurrence/history y solicitan otra
notificación tras el cooldown. Abrir, resolver y ACK siempre generan evento.

## 4. Catálogo v1 de condiciones

| `alert_key` | Sujeto | Apertura | Recuperación | Severidad |
|---|---|---|---|---|
| `sensor_out_of_range` | sensor key | última lectura válida fuera del rango del cultivo activo | lectura posterior dentro de rango | warning |
| `water_level_critical` | `water_level` | última lectura válida por debajo del mínimo del cultivo activo | lectura posterior >= mínimo | critical |
| `telemetry_stale` | sensor key | existe al menos una lectura y su edad supera el umbral | lectura posterior fresh | warning |
| `edge_offline` | device key | health previamente observado supera umbral sin actualización | health posterior dentro del umbral | critical |
| `arduino_offline` | device/component key | health explícito del enlace serial `offline|failed|stopped` | componente posterior `online` | critical |
| `actuator_offline` | actuator key | availability durable explícita `offline` | availability `online` | warning |
| `command_timeout` | command UUID | `pending|sent` con `expires_at <= now` | estado terminal posterior | warning |
| `dosing_failed` | nutrient/actuator key | último request termina `failed|expired` | request posterior `completed` | critical |
| `automation_failed` | rule UUID | última ejecución termina `failed` | ejecución posterior `dispatched` | warning |

Reglas de ausencia:

- sensor sin ninguna medición, cultivo activo, rango o health observado: no
  abre alerta;
- `unknown` no equivale a offline;
- cero es una lectura real;
- water level bajo genera únicamente `water_level_critical`, no un duplicado
  `sensor_out_of_range`; nivel sobre máximo sí usa out-of-range;
- command sin expiry no recibe un timeout inventado;
- Automation skipped por misfire conserva historial, pero no se convierte en
  fallo sin una decisión posterior.

La política inicial usa freshness/cooldown de 300 segundos configurables en el
proceso productor, no en filas físicas ni clientes.

## 5. Notificaciones

HD-016 implementa notificación **in-app/pull** mediante la API y las pantallas
Desktop/Web/Mobile. Cada evento notificable registra un intento idempotente. Un
fallo del adapter de notificación:

1. nunca revierte la alerta durable;
2. queda registrado con código seguro y contador;
3. conserva `next_attempt_at` para retry con backoff;
4. no incluye destinatarios, tokens ni excepción completa.

Email, push del sistema operativo, SMS y escalamiento externo permanecen
**PLANNED**. No se marcan delivered sin un adapter real.

## 6. API y autorización

- Operator y Administrator pueden listar y acusar alertas conforme a `DEC-048`.
- Listado es paginado, ordenado por actividad descendente y puede filtrar por
  estado/severidad sin inferir sitio.
- ACK requiere `Idempotency-Key`; repetir la misma operación devuelve el mismo
  resultado. Otra identidad de ACK sobre una alerta ya acusada es conflicto.
- Un ACK sobre alerta resuelta o inexistente falla sin alterar historial.
- La respuesta amplía el schema reservado con sujeto, resumen, detalle seguro,
  occurrence count, first/last/resolved timestamps. Ningún consumidor previo de
  alertas existe, por lo que no se rompe un contrato implementado.

## 7. Clientes

- Desktop consume el repository Core y presenta lista/estado/ACK sin modales
  automáticos.
- Web consume el mismo dominio mediante repository/controller v1 y reemplaza
  las notificaciones legacy cuando WB-008 complete su UX.
- Mobile añade las operaciones al cliente/manifiesto, cache read-only y ACK
  únicamente online; nunca deriva alertas desde rangos locales.

Los tres clientes distinguen `open`, `acknowledged` y `resolved`; ACK humano no
se etiqueta como ACK físico.

## 8. Verificación

- fresh install y upgrade v5→v6 en MariaDB temporal;
- constraints para lifecycle, dedupe activa, ACK y notification attempts;
- detector sin datos iniciales, cero, ráfaga/cooldown y recuperación;
- ACK original, replay, conflicto, permisos y alerta resuelta;
- fallo/retry de notificación sin pérdida del incidente;
- contratos API y consumidores Mobile con fixtures coherentes;
- suites Desktop/Web/Mobile, diff y ausencia de secretos.

Evidencia de cierre:

- Desktop/Core `0adcd2b`–`7ec4818`, Web `ac90b2b`–`25f7e41` y Mobile
  `378818d`–`0c8f450` publicados;
- Core 39/39, Desktop 145/145 y Web focal 7/7;
- CI Desktop `36112737787` verde en amd64/arm64;
- CI Mobile `36112739068` verde para tests, lint y assemble;
- Desktop #21 y Mobile #8 cerradas.
