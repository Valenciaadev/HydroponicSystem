# Rechazo de órdenes antes del envío físico — diseño aceptado

Fecha: 2026-10-25. Estado: **ACCEPTED / IMPLEMENTACIÓN LOCAL VERIFICADA / SIN DEPLOYMENT NI HANDOFF FÍSICO**.
Respuesta explícita del usuario a la pregunta del diseño exacto:
«Sí, apruebo ese diseño y su implementación local» (2026-10-25).
Continúa DEC-095 y Desktop #27/Fase31. No activa control local ni envío v2.

## Problema y evidencia

Desktop `6b78065` conserva el rechazo v2 en el inbox/journal SQLite compartido
por MQTT y HTTPS, pero el servidor solo recibe `command.received`. Por ello una
orden descartada puede seguir en estado `sent` hasta que exista una proyección
de su rechazo. Recibida significa entrega, no aceptación física.

El resultado existente `command.failed` exige `uptime_ms` en los validadores
Python/PHP. Inventarlo para un rechazo anterior al envío confundiría una decisión
de admisión con evidencia del actuador. Se aprobó un evento diferente dentro
del MISMO batch y endpoint Sync, sin otra API, tabla, cola, servicio o worker.

La revisión automática rechazó aplicar el parche funcional: considera el nuevo
evento un cambio incompatible de contrato compartido y exige autorización de
este diseño exacto. El usuario ya lo aprobó explícitamente; el rechazo anterior
no autoriza omitir sus límites. Receptor/validadores/Core10 publicados en
Webe3a73e9/Desktop9e6e55a/32b1b3d; productor/mapper/recovery implementados en el
checkpoint LOCALa7c6886. No activa envío físico ni WRITE.
Además, la auditoría encontró que el CHECK de Core9 en `sync_ingest_events`
enumeraba los nueve eventos anteriores: no bastaba con modificar PHP/Python.

Ejemplo funcional: una solicitud central para encender el ventilador llega durante
la prioridad manual local y Edge la descarta. Al recuperar la conexión, comunica
ese descarte original; el servidor la marca failed y no vuelve a pedir ejecutarla.
Una orden válida que llega vencida termina expired. En ambos casos el estado
reportado del ventilador sigue dependiendo de las lecturas reales del dispositivo.

Reutilizar command.received solo conservaría sent. Un recibo Sync rejected describe
el rechazo del evento por el servidor, no el rechazo de la orden por Edge.
device.health_reported tampoco proyecta el estado de una orden. Ninguno permite
cerrar correctamente esta intención sin extender su semántica pública.

## 1. Evento exacto aprobado

Extender el catálogo Sync v1 con `command.rejected`, `payload_version: 1`,
`aggregate_type: command`. Mantener cerrados y sin cambios los eventos antiguos.
La correlación debe ser el UUID de la orden y causation debe ser null.

Ejemplo del evento (el UUID real de evento se derivará de la identidad durable
del outbox mediante el mecanismo Sync existente):

```json
{
  "event_uuid": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
  "event_type": "command.rejected",
  "payload_version": 1,
  "source_key": "edge_main",
  "source_sequence": 42,
  "occurred_at": "2026-10-25T12:00:00.000Z",
  "aggregate_type": "command",
  "aggregate_key": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
  "correlation_uuid": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
  "causation_uuid": null,
  "payload": {
    "command_uuid": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
    "actuator_key": "fan",
    "authority_change_uuid": "11111111-1111-4111-8111-111111111111",
    "reason": "authority_conflict",
    "rejected_at": "2026-10-25T12:00:00.000Z"
  }
}
```

El payload contiene exactamente esos cinco campos. UUIDs canónicos; actuador
solo `water_pump`, `led_lamp` o `fan`. `rejected_at` UTC debe representar el mismo
instante que `occurred_at`. Dos motivos permitidos:

| reason | Estado central | error_message central |
| --- | --- | --- |
| authority_conflict | failed | CONTROL_AUTHORITY_CONFLICT |
| message_expired | expired | COMMAND_EXPIRED_BEFORE_DISPATCH |

`authority_change_uuid` es la precondición ORIGINAL de la solicitud descartada,
no la cabeza actual ni una generación recapturada. No contiene contraseñas,
actor humano inventado, boot_id, uptime_ms, edge_session o ACK físico.
Un fallo de infraestructura/corrupción no se inventará como uno de esos motivos.

## 2. Productor Edge y recuperación

Reutilizar MqttIntentIngress, SQLiteEventStore y SyncV1EventMapper existentes.
Al decidir el rechazo, confirmar inbox terminal, journal y outbox `command_rejected`
en UNA transacción del mismo owner. Guardar la hora original de la decisión.
Clave idempotente propuesta: `command:{command_uuid}:rejected`; no crear otra
identidad por reinicio, polling, transporte, respuesta perdida o cabeza nueva.

El mapper comprobará el inbox v2 original, scope, actuador, generación y estado
terminal antes de producir el evento. No publicará un rechazo previo al envío si
existe un comando físico admitido con ese UUID. Ningún camino entregará el payload
al coordinador físico v1 perdiendo su precondición.

Para terminales guardados por 6b78065 sin outbox, la recuperación será acotada:
seleccionar solo terminales v2 sin publicación, ANTES de LIMIT. Construir el
evento exclusivamente desde el envelope inmutable y la decisión original del
journal (código, generación y fecha original). No reevaluar la autoridad ni poner
la fecha actual. Si falta esa evidencia o es incompatible, conservarla para
diagnóstico y fallar explícitamente; no rellenar datos ni fabricar un resultado.

SQLite Edge permanece en versión 9; no se propone tabla/migración nueva allí.
Reutilizar transporte HTTPS, outbox y recibos Sync existentes. HTTP 202 no basta:
persistir el recibo por evento antes de dar la entrega por terminada. Reintentar
fallos transitorios con el mismo evento; conservar rechazos permanentes.
La entrega utiliza el ciclo automático de Sync al recuperar la conexión; no
requiere pulsar Actualizar ni volver a iniciar sesión para comunicar el rechazo.

## 3. Validación y proyección central

Usar el mismo POST `/api/v1/sites/{site_key}/sync/events`, principal Edge y
scope `sync:write`. Mantener identidad de dispositivo/sitio, hashes, ventana de
30 días, secuencias, recibos por evento y transacciones existentes.

Comprobar dentro de la proyección que:

- La orden ya existe, tiene origen `central`, es set_state reversible 0/1 y
  conserva su snapshot original en `command_authority_preconditions`.
- El UUID de autoridad, sitio, dispositivo y actuador coinciden con ese snapshot
  y la orden original. Un UUID v1 o importado edge_local no puede adoptarse.
- La fecha del rechazo no precede la solicitud. Para message_expired tampoco
  puede preceder su expiración original. No corregir/reetiquetar fechas.
- No hay estado acknowledged ni evidencia Sync de aceptación/completado físico
  que contradiga el rechazo anterior al despacho. Resolver esa contradicción
  explícitamente como conflicto, conservando la evidencia original.

No consultar la cabeza actual para reinterpretar el rechazo histórico. No exigir
que esa cabeza siga siendo la que existía al rechazar. Nunca crear otra orden,
publicar MQTT ni cambiar desired_state/reported_state/availability por este evento.

Solo una orden no terminal pasa de pending/sent a failed/expired según la tabla.
Conservar sent_at y acknowledged_at; no convertir el rechazo en aceptación o ACK.
Los terminales existentes no retroceden ni se sobrescriben con otra causa/fecha.
Duplicados conservan el recibo y no repiten la proyección; conflictos no cambian
el recibo original. Errores inesperados de DB revierten la petición.

## 4. SQL y compatibilidad de versiones

Core MariaDB requiere versión **10**, independiente de SQLite Edge 9:

- Fresh install: ampliar únicamente el CHECK event_type/aggregate de
  `24_sync_ingest_events.sql` con command.rejected como agregado command.
- Upgrade 9→10 explícito: reemplazar ese CHECK conservando todas las ramas
  anteriores y registrar schema version 10. No borrar/reclasificar filas.
- Actualizar seeds, instaladores, verificadores y empaquetado canónicos reales.
  No tabla/columna nueva ni cambio a IDs/keys de dominio o protocolo serial.
  Core10 seguirá teniendo 34 tablas y una vista. El verificador actual calcula
  conteos por versión y trata 9 de forma especial: ajustarlo expresamente para
  10, sin deducir que subir versión añade una tabla.

Probar fresh y upgrade sobre MariaDB temporal. El DDL de MariaDB no es rollback
transaccional: no fingir atomicidad, no ejecutar en una DB persistente y no activar
productores si no se verificó el esquema. Deployment/migración real conservarán
su autorización independiente; aprobar este diseño NO autoriza realizarlos.

Actualizar juntos validadores Python/PHP, schema Sync Desktop, OpenAPI Web y
fixtures canónicos compartidos byte a byte. Mantener intactos los nueve eventos
originales y añadir casos para la extensión. Mobile conserva sus operaciones API.

Orden de compatibilidad: Core10 y receptor Web probado PRIMERO; después Edge que
publique el nuevo evento. Un servidor antiguo lo rechazará como unsupported o
por CHECK SQL; por ello no habilitar el productor contra él, ni degradar el evento
a command.failed o fabricar uptime para hacerlo aceptar. No retirar el soporte v1.
No activar escritor humano v2, broker/ACL, IPC WRITE, timer o hardware por aprobar
esta extensión. La guarda en el coordinador físico sigue siendo otro pendiente.

## 5. Verificación exigida antes de publicar la implementación

1. Aceptación/rechazo simétricos PHP/Python, campos cerrados, identidad, motivos,
   UUIDs y tiempos; fixtures nuevos sin alterar el significado de los anteriores.
2. SQLite: transacción/rollback, dos transportes, terminales anteriores sin outbox,
   reapertura, decisión sin evidencia, duplicados y respuesta perdida. Un evento
   por rechazo original, sin nuevo envío físico ni renovación del periodo local.
3. API: principal/scope correctos, snapshot original tras devolución, UUID v1/
   edge_local/otro scope/actuador/generación rechazados; expiración prematura y
   aceptación física contradictoria; terminales, duplicados y rollback real.
4. MariaDB temporal: fresh10 y upgrade9→10 conservan filas/constraints antiguas;
   nuevo evento permitido solo con agregado command. Proyección/recibo verificables
   en DB real de pruebas, no solo fixture SQLite. El punto de partida v9 debe
   tener el CHECK viejo: demostrar que rechaza command.rejected ANTES del upgrade;
   borrar solo el registro de versión en una fresh10 no prueba una migración.
5. Harness Laravel real: rechazo persistente → Sync → estado central no pendiente,
   pérdida de respuesta → reapertura → duplicate sin reproyección ni actuación;
   otra telemetría continúa drenando. Sin presentar esto como TLS/HIL real.
6. Suites proporcionales Windows/Linux, contratos/espejos, OpenAPI/build afectados,
   diff/staging revisados y commits locales separados por repositorio.

## Alcance de la aprobación recibida

Se autorizó implementar LOCALMENTE este evento exacto, su proyección y la ampliación
Core9→10 del CHECK, con pruebas aisladas y orden servidor→Edge. No implica push
de nuevos commits, migración/despliegue real ni actuación física. La CI propia
40240775435 del diagnóstico publicado pasó las nueve etapas de integración;
fallo global SOLO uploader/cuota. No prueba una causa única del timeout anterior.
Receptor/Core10 preparados y publicados primero; CI40254826161 spine SUCCESS,
global falla SOLO cuota. Productor y recuperación histórica locales en mismos
inbox/outbox/Sync:470 pruebas Edge Windows/Linux PASS y harness Laravel6 PASS,
incluye rechazo central y retry idéntico tras respuesta perdida/reapertura.
DEC-096 implementada y productor publicado con autorización posterior:
Web8ef3c13/Desktopa7c6886-b10076b. Web CI40260138713 SUCCESS; Desktop40260167294
spine SUCCESS/global SOLO cuota. LOCALb2a0907 prepara admisión/recovery fenced
en coordinador/escritor existentes, aún sin conectar la entrada automática.
No amplía el contrato de rechazo a intentos físicos: la incertidumbre se consulta
mediante QUERY, no se etiqueta como command.rejected. Ver
DESKTOP_FENCED_PHYSICAL_ADMISSION.md. Integración de transportes/exclusión de bypass
y offline completo siguen pendientes distintos; #27 abierta.
