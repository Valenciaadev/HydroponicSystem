# HydroBox — Diseño Edge ↔ Desktop ↔ ecosistema

Actualizado: **2026-09-05**

Estado: **HD-003 DESIGN COMPLETADO / ADRs PROPUESTOS / HARD GATE ABIERTO**

Este documento define fronteras y flujos conceptuales. No modifica SQL, API,
MQTT, serial, firmware ni hardware. Los identificadores de mensajes y estados
de red permanecen **PROPOSED** hasta aprobación explícita.

## 1. Evidencia de partida

### Implementado actualmente

- Desktop DB v2/Core v3 contiene identidades lógicas, telemetría,
  `actuator_commands`, `actuator_states`, Automation y `sync_outbox`.
- `command_uuid` y `event_uuid` ya proporcionan identidad durable.
- `desired_state` y `reported_state` están separados.
- `ActuatorCommandService` crea una orden y la entrega directamente al
  `HydroBoxHardwareThread` transicional.
- `sent` significa aceptación del adaptador local, nunca ACK físico.
- `mark_acknowledged()` existe, pero el flujo normal no lo llama porque no hay
  confirmación Arduino correlacionada.
- `sync_outbox` tiene constraints y tests SQL, pero no tiene productor/worker
  Python operativo.
- Web y Mobile todavía usan API/MQTT legacy; publican intención como si fuera
  estado y no son contratos objetivo.

### Riesgos que condicionan el diseño

- el Edge legacy reparte serial/GPIO/PoolKit entre procesos;
- existen comandos MQTT retained y no existe deduplicación física;
- el gateway reporta éxito tras escribir serial, sin leer un ACK;
- el broker y la DB no son fuentes de verdad física;
- el sitio debe mantener funciones seguras durante pérdida de Internet;
- no se puede resolver orden distribuido usando solo reloj de pared;
- reglas o comandos atrasados no deben activar bombas al reconectar.

## 2. Invariantes aceptados que no se rediseñan

1. `sensor_key`, `actuator_key`, `nutrient_key` y UUIDs son identidades lógicas.
2. `desired_state != reported_state`.
3. `sent != ACK`; no se fabrican ACKs.
4. Arduino único consolida sensores, actuadores y ultrasónico.
5. PoolKit/ESP y GPIO Raspberry son legacy.
6. Hardware/Arduino no decide calendario ni reglas de negocio.
7. Automation y dosificación manual usan servicios de dominio comunes.
8. Mobile consume API; ningún cliente accede directamente a MariaDB.
9. El servidor universidad alojará Web/API/MariaDB/MQTT, con TLS y controles.
10. Edge, Firmware y contrato físico se versionan como componentes aislados del
    repositorio coordinador (`DEC-031`).

## 3. Principio propuesto: autoridad por clase de dato

No existe una única base que pueda ser autoridad de todos los hechos. La
arquitectura propuesta asigna una autoridad explícita por clase de dato y usa
réplicas/proyecciones para lectura.

| Clase de dato | Autoridad propuesta | Réplicas/proyecciones | Regla |
|---|---|---|---|
| usuarios, roles y autorización | API + MariaDB central | caché mínima autorizada Edge/Desktop | Nunca validar permisos contra datos arbitrariamente viejos |
| catálogos y configuración de dominio compartida | API + MariaDB central | Edge/Desktop versionados | Cambios por revisión optimista, no last-write-wins silencioso |
| reglas Automation publicadas | API + MariaDB central | copia versionada en sitio | Solo una versión activada; ejecución local propuesta |
| solicitud de comando online | API/command store central | inbox Edge | La API valida y asigna identidad durable |
| solicitud local durante offline | journal durable Edge | servidor al reconectar | Edge registra UUID/identidad/política antes de ejecutar |
| orden efectiva de ejecución en el sitio | Edge command journal | proyección central | Edge es el único árbitro de entrega al Arduino |
| estado físico instantáneo | Arduino observado por Edge | servidor/clientes con timestamp/freshness | Ningún cliente o broker lo inventa |
| telemetría aún no sincronizada | store/outbox Edge | — | Persistir localmente antes de transmitir |
| historial sincronizado | MariaDB central | caches de cliente | API confirma ingestión idempotente |
| health/freshness del sitio | Edge con señales Arduino/transporte | proyección central retained solo si incluye timestamp | Estado viejo se muestra stale, no online |
| mensajes MQTT | ninguna | transporte efímero | El broker nunca es source of truth |

La DB Desktop actual continúa siendo **IMPLEMENTED / TRANSITIONAL**. Su destino
final —cache local, herramienta administrativa o retiro parcial— se decide al
integrar API/sync; no se destruye ni se cambia en HD-003.

### Alternativas evaluadas

| Tema | Alternativa | Evaluación |
|---|---|---|
| source of truth | MariaDB central manda incluso sobre estado físico/offline | Rechazada: no puede observar hardware ni operar durante corte |
| source of truth | Edge manda sobre todo el dominio | Rechazada: fragmenta usuarios/configuración e impide convergencia multi-cliente |
| source of truth | autoridad por clase de dato | Recomendada/Proposed: separa dominio compartido, ejecución y evidencia física |
| command ingress | cada cliente publica MQTT | Rechazada: bypass de dominio/auth y contrato legacy duplicado |
| command ingress | solo API central, incluso offline | Rechazada: elimina control local cuando Internet/servidor cae |
| command ingress | API online + endpoint Edge local autenticado en offline | Recomendada/Proposed: un journal y dos entradas controladas |
| Automation | scheduler solo en Desktop UI | Transitional: funciona hoy, pero depende de que la UI permanezca activa |
| Automation | scheduler solo central | Rechazada como final: pierde continuidad del sitio offline |
| Automation | reglas centrales + engine headless Edge | Recomendada/Proposed: operación offline sin calendario en Arduino |

No se seleccionó replicación multi-master general. Los dominios editables usan
una autoridad y versionado; los hechos de sitio usan eventos idempotentes y
proyecciones.

## 4. Responsabilidades propuestas

### Desktop

- UI de operación/administración y cliente de servicios de dominio;
- crear solicitudes mediante API cuando el servidor está disponible;
- usar un canal local autenticado hacia Edge solo en modo offline autorizado;
- mostrar intención, entrega, ACK y estado reportado por separado;
- no abrir serial/GPIO ni publicar comandos MQTT directamente en el objetivo;
- no decidir que una orden fue ejecutada.

### API / backend central

- autenticar usuarios y autorizar acciones por sitio/rol;
- ser frontera pública versionada para Desktop/Web/Mobile;
- validar dominio, persistir comandos online y exponer su lifecycle;
- persistir configuración compartida e historial sincronizado;
- producir/consumir transporte MQTT mediante una identidad de servicio;
- reconciliar proyecciones sin sustituir evidencia física.

### MariaDB central

- almacenamiento durable detrás de API, nunca endpoint de clientes/Edge;
- historial canónico sincronizado y configuración compartida;
- command store central y proyecciones de estado/health;
- no inferir reported state desde desired state o publicaciones de cliente.

### MQTT broker

- transporte autenticado/autorizado entre backend y Edge;
- ACL por sitio/dispositivo y TLS;
- QoS al menos una vez combinado con deduplicación por UUID;
- nunca retener comandos de actuadores;
- un retained status/snapshot, si se adopta, siempre incluye timestamp, sesión y
  criterio de freshness; no sustituye el store durable.

### Edge en Jetson

- único owner del puerto serial Arduino;
- inbox/outbox y command journal durables;
- arbitraje de orden, deduplicación, expiración y safety local;
- traducción entre contrato lógico y protocolo físico;
- ingestión y validación básica de telemetría, timestamps y freshness;
- ejecución offline autorizada y sincronización posterior;
- health, logs, cámara y lifecycle de procesos;
- no decidir recetas/agronomía ni convertir una escritura en ACK.

### Arduino

- I/O de sensores y actuadores, incluido ultrasónico;
- safe startup, límites físicos, watchdog, failsafe y `ALL_OFF`;
- validar frames/versiones y deduplicar command IDs dentro de su ventana;
- responder accepted/completed/error con correlation ID;
- reportar estado observado; no usar MQTT, DB, usuarios ni calendarios.

## 5. Matriz RACI técnica

Leyenda: **A** accountable, **R** responsible, **C** consulted, **I** informed.

| Capacidad | Desktop | Edge | Arduino | API | DB central | Broker |
|---|---:|---:|---:|---:|---:|---:|
| identidad/autorización de usuario online | C | I | — | A/R | R | — |
| UI y experiencia operativa Desktop | A/R | C | I | C | — | — |
| validación de dominio online | C | C | — | A/R | R | — |
| ownership serial | I | A/R | C | I | — | — |
| safety eléctrico/tiempo físico | I | C | A/R | I | — | — |
| traducción key lógica↔comando físico | I | A/R | C | I | — | — |
| command journal del sitio | I | A/R | I | C | — | — |
| command store central | I | C | I | A | R | — |
| transporte backend↔sitio | I | R | I | A/R | — | R |
| ACK/reported state físico | I | R | A/R | C | I | — |
| captura/freshness telemetría | I | A/R | R | I | — | — |
| historial central de telemetría | I | C | I | A | R | — |
| reglas Automation publicadas | C | C | — | A/R | R | — |
| ejecución Automation offline propuesta | I | A/R | I | C | — | — |
| cámara del sitio | I | A/R | — | C | — | — |
| observabilidad central | I | R | I | A/R | R | C |

## 6. Flujo propuesto de comando online

```mermaid
sequenceDiagram
    participant C as Desktop/Web/Mobile
    participant API as API/domain
    participant DB as Command store
    participant MQ as MQTT transport
    participant E as Edge journal
    participant A as Arduino

    C->>API: solicitud autenticada + idempotency key
    API->>DB: persistir command_uuid + expiry
    API-->>C: requested/pending
    API->>MQ: envelope no-retained
    MQ->>E: entrega al menos una vez
    E->>E: persistir inbox + dedupe + validar expiry
    E-->>API: edge accepted/rejected
    E->>A: frame con command/correlation ID
    A-->>E: accepted o error
    A-->>E: completed + observed state
    E->>E: persistir resultado/outbox
    E-->>API: resultado idempotente
    API->>DB: actualizar lifecycle/proyección
    API-->>C: estado convergente
```

Reglas:

- responder HTTP no significa ejecución física;
- publicar MQTT no significa que Edge recibió;
- Edge accepted no significa que Arduino completó;
- solo `completed` con evidencia actualiza `reported_state` persistente;
- un `run_for` requiere confirmación de apagado/completado; no se deduce estado
  persistente final solo por haber esperado una duración;
- cada transición es idempotente y monotónica; un mensaje viejo no retrocede un
  estado terminal.

## 7. Flujo propuesto de telemetría

```mermaid
sequenceDiagram
    participant A as Arduino
    participant E as Edge local store
    participant MQ as MQTT/API transport
    participant API as Ingest API
    participant DB as MariaDB central
    participant C as Clients

    A->>E: frame versionado + sample sequence
    E->>E: validar, timestamp/freshness, persistir event_uuid
    E->>MQ: evento idempotente cuando hay conexión
    MQ->>API: telemetry envelope
    API->>DB: upsert/insert por event_uuid
    API-->>E: confirmación durable
    E->>E: marcar outbox synced
    C->>API: consultar historial/estado
    API-->>C: valores + captured_at + freshness
```

Reglas:

- sensor ausente se omite o reporta health; nunca se convierte en cero;
- `captured_at` representa captura, no publicación ni ingestión;
- si Arduino no tiene reloj confiable, Edge asigna tiempo de recepción y marca
  su calidad/origen; el formato exacto queda para el contrato;
- raw frames pueden tener retención operacional limitada, pero no sustituyen
  eventos normalizados;
- central confirma ingestión por `event_uuid`; reintentar no duplica mediciones.

## 8. Operación offline propuesta

### Pérdida de servidor/broker

1. Edge mantiene serial, safety, health, captura y store local.
2. Telemetría y resultados entran a outbox durable antes de enviarse.
3. Los comandos remotos no se acumulan indefinidamente: requieren expiry y se
   rechazan/expiran si no pueden entregarse dentro de su ventana.
4. Desktop local puede solicitar acciones mediante un endpoint Edge autenticado
   y explícitamente habilitado; la orden obtiene UUID y entra al mismo journal.
5. Edge aplica la misma validación de safety, dedupe y lifecycle sin importar el
   origen.
6. Las reglas Automation activas se proponen como copia versionada ejecutable en
   un componente de dominio headless del sitio; Arduino sigue sin calendario.

### Reconexión

Orden conceptual:

1. renovar identidad/canal seguro y publicar sesión/health;
2. sincronizar resultados y telemetría local por eventos idempotentes;
3. reconciliar versiones de configuración/reglas;
4. recibir comandos centrales aún vigentes;
5. deduplicar y ejecutar únicamente comandos elegibles;
6. publicar proyecciones actuales con freshness.

### Resolución de conflictos

- Telemetría e historial de ejecución son append-only por UUID.
- No usar last-write-wins basado únicamente en timestamp de cliente.
- Edge asigna orden local de recepción/ejecución por sitio; el detalle del
  sequence/cursor se especificará en HD-006/HD-009.
- Una orden terminal no revive al reconectar.
- Safety/watchdog tiene precedencia sobre desired state.
- Ediciones concurrentes de configuración/reglas usan versión esperada; un
  conflicto se rechaza y requiere recarga/decisión, no merge silencioso.
- Un comando remoto creado mientras el sitio está offline no debe desplazar una
  acción local posterior si ya perdió vigencia o su precondición de versión no
  coincide.

## 9. Fronteras de transporte y confianza

| Origen → destino | Canal objetivo | Identidad/autorización | Prohibido |
|---|---|---|---|
| Desktop/Web/Mobile → API | HTTPS versionado | usuario/sesión + RBAC + site scope | DB directa; MQTT físico directo |
| API → broker | MQTT TLS | service principal con publish ACL | credencial compartida con clientes |
| Edge ↔ broker | MQTT TLS | identidad única por site/device + ACL | auth opcional; topics globales abiertos |
| Edge → ingest API | HTTPS o MQTT definido por contrato | device identity + idempotency | MariaDB central directa |
| Desktop local → Edge offline | endpoint local autenticado, por definir | identidad offline limitada + autorización local | puerto abierto anónimo |
| Edge ↔ Arduino | serial versionado | confianza física + protocolo/correlation IDs | strings legacy sin versión como contrato final |
| Clients → cámara | API/proxy autenticado | usuario + autorización de sitio | stream público directo |

Secretos viven fuera de Git, con rotación y permisos mínimos. El mecanismo
concreto de provisión de identidad de dispositivo se diseña en HD-004/Fase 27.

## 10. Envelope conceptual versionable

Ejemplo **PROPOSED**, no contrato final:

```json
{
  "schema": "hydrobox.<message_type>.v1",
  "message_id": "uuid",
  "site_id": "stable-site-id",
  "source_id": "stable-component-id",
  "occurred_at": "RFC3339 UTC",
  "correlation_id": "uuid-or-null",
  "causation_id": "uuid-or-null",
  "expires_at": "RFC3339 UTC-or-null",
  "payload": {}
}
```

Requisitos conceptuales:

- versión explícita y validación estricta;
- UUID/idempotency key estable en retries;
- `site_id` y `source_id` autorizados por la identidad del canal, no confiados
  solo porque aparezcan en JSON;
- timestamps inequívocos y límites de tamaño;
- mensajes desconocidos/inválidos van a error observable, no se ejecutan;
- nunca incluir password, token ni secreto en payload/log.

HD-003 decide los principios arquitectónicos. Los nombres exactos, schemas JSON,
topic families, QoS y compatibilidad se especifican en HD-006 mediante HARD GATE
antes de convertirse en contrato compartido.

## 11. Lifecycle conceptual y compatibilidad con Core v3

Mínimos hechos distintos:

```text
requested
→ transport_sent
→ edge_accepted | edge_rejected | expired
→ device_accepted
→ completed | failed | timed_out
```

Core v3 implementa hoy:

```text
pending → sent → acknowledged
pending/sent → failed
pending → expired
```

No se cambia ese enum en HD-003. La evolución debe decidir si agrega eventos,
campos/tabla de intentos o estados nuevos. `acknowledged` actual solo puede
representar confirmación física suficiente; no se reutiliza para `edge_accepted`.
Cualquier cambio incompatible de estados o payloads requiere HARD GATE y
migration diseñada/testeada.

## 12. Automation y offline

Objetivo **PROPOSED**:

- API/DB central es autoridad de reglas publicadas y versiones;
- Edge conserva una copia activada, firmada/autorizada lógicamente y durable;
- un Automation Engine headless de dominio en el sitio calcula ocurrencias y
  crea `actuator_commands` mediante el mismo command service;
- hardware adapter y Arduino solo ejecutan;
- cada ocurrencia mantiene `execution_uuid`, scheduled time, versión de regla y
  command UUID para dedupe;
- cambios de regla no reescriben ejecuciones históricas;
- si la copia no es válida/fresca según política, falla de forma segura.

Transición: el engine Desktop implementado permanece hasta que HD-007/HD-010
proporcionen runtime Edge, sync y regresión equivalente. No se elimina durante
el diseño.

## 13. ADRs propuestos

| ADR | Propuesta | Estado |
|---|---|---|
| `DEC-032` | autoridad por clase de dato; API/DB central para dominio compartido, Edge para ejecución local y Arduino para evidencia física | Proposed |
| `DEC-033` | Edge como único owner serial/árbitro; clientes usan API online y endpoint Edge autenticado solo para offline local | Proposed |
| `DEC-034` | MQTT es transporte TLS/ACL, no source of truth; comandos no-retained, expirables y deduplicados | Proposed |
| `DEC-035` | Automation headless se ejecutará en el sitio con reglas versionadas centrales para tolerar offline | Proposed |

Se recomienda aceptar el paquete completo. Las cuatro propuestas son coherentes:
aceptar solo una parte requiere revisar command routing, seguridad y operación
offline antes de implementar.

## 14. Hard gates restantes

Se requiere decisión explícita antes de:

1. convertir `DEC-032`–`DEC-035` en Accepted;
2. cambiar el source of truth efectivo del Desktop;
3. publicar topics/envelopes MQTT definitivos;
4. cambiar estados/keys/esquemas Core o contratos Web/Mobile;
5. elegir tecnología concreta del store/endpoint local Edge;
6. provisionar credenciales, conectar broker/API/DB reales o desplegar;
7. definir wiring/pinout, conectar relés o flashear Arduino.

## 15. Handoff a issues siguientes

- HD-004 consume proceso/ownership, trust boundaries, store durable y health.
- HD-005 consume la frontera Edge↔Arduino y lista de I/O, sin asumir wiring.
- HD-006 formaliza frames, estados, retry, dedupe, expiry y fixtures.
- HD-009 implementa ACK/reported state y reconciliación.
- HD-010 retira serial/PoolKit/GPIO del Desktop solo tras equivalencia.
- HD-011 prueba contratos y escenarios offline sin hardware.
- WB-002 diseña API central sobre la autoridad y lifecycle aceptados.

## 16. Verificación HD-003

- [x] Código/SQL actual contrastado con `CONTRACTS.md`.
- [x] RACI de Desktop, Edge, Arduino, API, DB y broker completada.
- [x] Flujos de command, ACK/error/reported state y telemetría modelados.
- [x] Source of truth por clase de dato y offline comparados/diseñados.
- [x] Trust boundaries, identidad, idempotencia, expiry, retry y conflictos
  definidos conceptualmente.
- [x] Legacy separado del target y sin promoción de aliases/topics.
- [x] No se modificó código, SQL, firmware ni hardware.
- [ ] `DEC-032`–`DEC-035` requieren aprobación explícita.
