# HydroBox — Diseño del runtime Edge reproducible

Actualizado: **2026-09-06**

Estado: **HD-004 DESIGN COMPLETADO / HD-007 IMPLEMENTADO EN SIMULACIÓN**

Este documento define el runtime moderno para Jetson y su equivalente DEV.
HD-007 implementó su alcance simulado sin conectar hardware ni reutilizar código
o entornos de `Legacy-Reference/`; deployment y adapters reales siguen fuera.

## 1. Objetivos

- un único owner del serial Arduino;
- operación segura y durable durante pérdida de red;
- dependencias reproducibles y separadas del Desktop;
- configuración tipada, validada y sin secretos en Git;
- lifecycle explícito, shutdown y reconexión con backoff;
- health, readiness, métricas/logging y errores observables;
- adapters reemplazables por fakes/simuladores;
- ejecución equivalente en Windows/Linux DEV sin GPIO/cámara/hardware;
- despliegue Jetson posterior mediante usuario y permisos mínimos.

## 2. Lo que se conserva y lo que se descarta del legacy

| Evidencia legacy | Tratamiento moderno |
|---|---|
| lectura serial de sensores | conservar como requisito mediante un adapter nuevo y protocolo versionado |
| comandos seriales de actuadores | conservar capacidad lógica; no copiar strings ni inversión active-low como contrato |
| heartbeat/online-offline | rediseñar como health con sesión, timestamp y freshness |
| publicación MQTT | conservar transporte detrás de un port; TLS/ACL/no-retained obligatorios |
| buffer de últimas lecturas | sustituir por eventos durables con timestamp/freshness individual |
| reconexión por loops bloqueantes | sustituir por supervisors cancelables con backoff+jitter |
| varios procesos abriendo Arduino | prohibido; `edge-core` es owner exclusivo |
| PyMySQL directo al servidor | eliminado; sync mediante API/MQTT autorizados |
| RPi.GPIO/PoolKit | eliminado del objetivo; Arduino único absorbe I/O |
| Flask MJPEG público | no se copia; cámara es proceso opcional endurecido posterior |
| `.venv` y notas systemd recuperadas | no se reutilizan |

## 3. Layout aceptado del componente

Layout objetivo dentro de `Valenciaadev/HydroponicSystem`:

```text
edge/
├── README.md
├── pyproject.toml
├── requirements/
│   ├── dev.in
│   ├── runtime.in
│   ├── lock-py310-linux-aarch64.txt
│   └── lock-py310-dev.txt
├── src/hydrobox_edge/
│   ├── __init__.py
│   ├── __main__.py
│   ├── bootstrap.py
│   ├── config.py
│   ├── lifecycle.py
│   ├── health.py
│   ├── logging.py
│   ├── domain/
│   │   ├── commands.py
│   │   ├── telemetry.py
│   │   ├── automation.py
│   │   └── errors.py
│   ├── application/
│   │   ├── command_coordinator.py
│   │   ├── telemetry_coordinator.py
│   │   ├── automation_runner.py
│   │   └── sync_coordinator.py
│   ├── ports/
│   │   ├── serial_transport.py
│   │   ├── message_bus.py
│   │   ├── central_api.py
│   │   ├── local_command_api.py
│   │   ├── event_store.py
│   │   └── clock.py
│   └── adapters/
│       ├── serial/
│       ├── mqtt/
│       ├── http/
│       ├── sqlite/
│       └── simulation/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   ├── failure_injection/
│   └── fixtures/
├── deploy/
│   ├── systemd/
│   ├── tmpfiles.d/
│   └── apt-packages.txt
└── scripts/
    ├── verify.ps1
    └── verify.sh

protocol/                 # schemas/fixtures compartidos; HD-006
firmware/                 # Arduino consolidado; HD-005/HD-008
```

Reglas de layout:

- `edge/` no importa `views`, PyQt ni módulos físicos del Desktop;
- `protocol/` no depende de implementaciones Edge/Firmware;
- código de producción vive bajo `src/`; tests nunca importan desde el cwd por
  accidente;
- los adapters dependen de ports/domain, no al revés;
- fixtures simulados no contienen endpoints ni identificadores reales.

## 4. Modelo de procesos

### 4.1 `hydrobox-edge-core`

Un único proceso Python contiene componentes internos delimitados:

- SerialSupervisor: único owner del file descriptor Arduino;
- CommandCoordinator: inbox, expiry, dedupe, orden y handoff;
- TelemetryCoordinator: parse, freshness, store y outbox;
- AutomationRunner: engine headless con reglas versionadas;
- SyncCoordinator: API/MQTT, reintentos y reconciliación;
- LocalCommandAPI: entrada offline autenticada;
- HealthReporter: liveness/readiness/degraded y snapshots.

Se elige un solo proceso core porque comandos y telemetría comparten el mismo
serial. Dividirlos en daemons independientes reintroduciría el conflicto legacy.
La concurrencia interna usa un event loop y una única cola serial; cualquier API
bloqueante vive en un worker acotado y cancelable.

### 4.2 `hydrobox-edge-camera`

Proceso opcional separado porque cámara/OpenCV/Picamera2:

- tienen dependencias nativas y consumo de memoria diferentes;
- no deben comprometer control físico si fallan;
- requieren auth, lifecycle y rate/resource limits propios;
- pueden deshabilitarse sin afectar Edge core.

La implementación de cámara corresponde a HD-018/Fase 28. HD-004 solo reserva
la frontera y prohíbe copiar el stream Flask público legacy.

### 4.3 systemd objetivo

Unidades planeadas, no instaladas en esta fase:

- `hydrobox-edge.service`;
- `hydrobox-edge-camera.service` opcional;
- usuario de sistema sin shell `hydrobox-edge`;
- grupo mínimo para serial (`dialout`) y, solo para cámara, acceso `video`;
- `NoNewPrivileges`, filesystem read-only salvo state/runtime dirs y restart
  controlado con rate limit;
- dependencia de red no bloquea operación serial/offline.

No ejecutar como root y no conceder GPIO, Docker socket ni acceso general a
dispositivos.

## 5. Decisiones de runtime

### Python y dependencias

- baseline: CPython 3.10, alineado con Desktop y Ubuntu/Jetson objetivo;
- validar la versión real de JetPack/Ubuntu antes del primer deployment;
- `pyproject.toml` PEP 621 declara paquete, Python y dependencias directas;
- inputs humanos separados de locks generados por plataforma;
- installs CI/release usan lock con hashes, nunca rangos abiertos;
- no usar `--system-site-packages` para `edge-core`;
- dependencias nativas de cámara se aíslan en su propio runtime y manifiesto;
- no instalar RPi.GPIO, PyQt, Matplotlib, ReportLab ni MariaDB client en core.

Dependencias core previstas, con versiones elegidas al crear el lock:

- cliente MQTT con TLS y callbacks testables;
- pySerial para el adapter real;
- cliente HTTP para sync/API;
- framework ligero para el endpoint local, detrás de un port;
- runner de tests, cobertura, lint/type checking solo en el grupo DEV.

No se heredan versiones del Edge legacy. Cada paquete nuevo se valida en
Windows DEV, Linux x86_64 CI y Linux aarch64/Jetson antes de release.

### Persistencia local

SQLite de stdlib, en modo WAL cuando el filesystem lo soporte, será el store
durable inicial de Edge:

- inbox de comandos e idempotencia;
- journal de transiciones/ACK/errors;
- outbox de telemetría, health y resultados;
- reglas Automation activadas y su versión;
- metadata de sesión/cursors/migrations.

Razones: no requiere daemon local, tiene transacciones, recuperación tras crash,
backups simples y soporte nativo Python. No sustituye MariaDB central. La API
del store permanece detrás de `EventStore`; una sustitución futura no cambia
dominio ni adapters.

El schema concreto y migrations locales se diseñan al implementar HD-007; no se
reutiliza `hydrophonic_sys` ni se copia Core v3 completo por defecto.

## 6. Configuración tipada

Prefijo reservado: `HYDROBOX_EDGE_`.

| Grupo | Nombres conceptuales | Producción | Regla |
|---|---|---|---|
| identidad | `SITE_ID`, `DEVICE_ID`, `ENVIRONMENT` | requeridos | formato/longitud validados; no secretos |
| serial | `SERIAL_PORT`, `SERIAL_BAUD`, `SERIAL_TIMEOUT_MS` | port requerido | path explícito; sin autodetección destructiva |
| store | `STATE_DIR`, `DATABASE_PATH` | path administrado | fuera del source; permisos mínimos |
| MQTT | `MQTT_HOST`, `MQTT_PORT`, `MQTT_CA_FILE`, `MQTT_CERT_FILE`, `MQTT_KEY_FILE` | requeridos cuando sync MQTT está activo | TLS verify obligatorio; secretos por archivo/credential store |
| API | `API_BASE_URL`, `API_CA_FILE`, `API_CREDENTIAL_FILE` | requeridos cuando sync API está activo | HTTPS y hostname verification |
| local API | `LOCAL_API_BIND`, `LOCAL_API_CREDENTIAL_FILE`, `LOCAL_API_ENABLED` | disabled por defecto | no bind público anónimo |
| retry | `RETRY_INITIAL_MS`, `RETRY_MAX_MS`, `RETRY_JITTER_RATIO` | defaults seguros | rangos acotados |
| command | `COMMAND_MAX_TTL_SECONDS`, `COMMAND_QUEUE_LIMIT` | defaults seguros | nunca TTL infinito |
| health | `HEALTH_BIND`, `HEARTBEAT_SECONDS`, `STALE_AFTER_SECONDS` | local por defecto | respuesta sin secretos |
| logging | `LOG_LEVEL`, `LOG_FORMAT` | INFO/JSON | niveles enumerados y redacción |
| camera | configuración propia del proceso | disabled | no se carga en core |

Reglas:

- producción no auto-carga `.env` desde el cwd;
- DEV puede usar `--env-file` explícito con archivo ignorado por Git;
- `.env.example` solo usa placeholders como `<secret-file>`;
- startup falla antes de abrir serial/red si la configuración requerida es
  inválida, contradictoria o insegura;
- nunca imprimir valores de variables sensibles ni contenido de archivos;
- reload dinámico no cambia identidad, serial o credenciales a mitad de una
  orden; requiere restart controlado.

## 7. Lifecycle

### Startup

```mermaid
sequenceDiagram
    participant S as systemd/CLI
    participant B as Bootstrap
    participant DB as Edge store
    participant H as Health
    participant SER as Serial supervisor
    participant NET as MQTT/API supervisor
    participant APP as Coordinators

    S->>B: start
    B->>B: parse + validate config
    B->>B: configure redacted logging + process lock
    B->>DB: open + integrity check + migrations
    B->>H: liveness STARTING, readiness false
    B->>SER: start disconnected supervisor
    B->>NET: start disconnected supervisors
    B->>APP: start command/telemetry/sync/automation
    APP->>H: publish component health
    H-->>S: READY o DEGRADED explícito
```

Orden obligatorio:

1. configuración y logging;
2. lock de una sola instancia;
3. store e integrity/migrations;
4. health local;
5. supervisors I/O;
6. coordinators;
7. readiness únicamente cuando el conjunto seguro esté listo.

Un fallo de config/store/lock es fatal y no abre hardware. MQTT/API caídos no
son fatal si el store local funciona. Serial caído deja core vivo pero no ready
para comandos físicos.

### Shutdown

1. cambiar readiness a false y rechazar nuevos comandos;
2. detener claims nuevos de Automation y sync;
3. esperar tareas en vuelo dentro de un timeout acotado;
4. persistir estado de tareas no terminadas sin fabricar `completed`;
5. ejecutar el handshake de safety definido por HD-006 cuando exista;
6. detener red, serial y health;
7. checkpoint/cierre del store y liberación del lock.

No se asume que enviar `ALL_OFF` siempre sea correcto hasta que HD-005/HD-006
definan hardware y protocolo. Ante SIGKILL/pérdida eléctrica, el watchdog Arduino
debe imponer el estado seguro.

## 8. Reconexión y backoff

Cada adapter tiene supervisor independiente y estado observable:

```text
DISCONNECTED → CONNECTING → ONLINE
       ↑             ↓         ↓
       └──── BACKOFF ←── ERROR ┘
```

- backoff exponencial acotado con jitter;
- un solo intento concurrente por adapter;
- reset del backoff solo tras una ventana estable, no al conectar un instante;
- serial reconnect crea una nueva `hardware_session_id` y exige handshake antes
  de ejecutar comandos;
- MQTT reconnect resuscribe y luego reconcilia; nunca reproduce retained command;
- API reconnect procesa outbox en lotes acotados con idempotency keys;
- errores permanentes de auth/config no entran en loop rápido: quedan degraded y
  requieren intervención;
- shutdown cancela inmediatamente esperas de backoff.

## 9. Health, readiness y estados degradados

Estados internos iniciales:

- `STARTING`;
- `READY`;
- `DEGRADED_REMOTE` — serial/store disponibles, central no;
- `DEGRADED_HARDWARE` — core/store disponibles, Arduino no;
- `DEGRADED_STORAGE` — no aceptar trabajo durable nuevo;
- `STOPPING`.

### Liveness

Indica que el event loop responde. No afirma que MQTT, serial o Arduino estén
online.

### Readiness

Incluye por componente:

- store writable/integrity;
- serial transport y handshake Arduino;
- último heartbeat/frame y freshness;
- MQTT/API y última sync;
- tamaño/edad de inbox/outbox;
- Automation rule version/last tick;
- disk space y errores recientes.

Un endpoint local devuelve códigos y timestamps, nunca credenciales, paths
sensibles ni payloads completos. El status central se deriva de eventos con
session ID/freshness; retained sin timestamp no significa online.

## 10. Logging y observabilidad

- JSON estructurado en producción y texto legible en DEV;
- UTC RFC3339;
- campos permitidos: component, event, severity, site/device lógico,
  message/command/correlation IDs, outcome y latency;
- redacción por nombre/valor para password, token, key, certificate, DSN y
  Authorization;
- no loguear payload completo de comandos, filas DB, frames crudos continuos ni
  contenido de certificados;
- errores conservan categoría estable y causa encadenada, sin stacktrace para
  fallos operativos esperados en INFO/WARN;
- journald captura stdout/stderr; rotación/retención central pertenece a Fase 25;
- métricas futuras usan contadores/gauges limitados, sin IDs como labels de alta
  cardinalidad.

## 11. Ports y contratos internos

Interfaces conceptuales que deben existir antes de adapters reales:

```text
Clock.now_utc()
EventStore.transaction()/inbox/outbox/journal/rules
SerialTransport.connect()/handshake()/send()/events()/close()
MessageBus.connect()/publish()/messages()/close()
CentralApi.sync_batch()/fetch_commands()/fetch_rules()
LocalCommandApi.start()/requests()/close()
HealthSink.update(component, state, detail_code)
```

Reglas:

- domain/application no importa Paho, pySerial, SQLite, HTTP ni systemd;
- time, UUID generation y sleep/backoff son inyectables;
- cada adapter expone timeouts y errores tipados;
- cancellation y cleanup forman parte del contrato;
- callbacks externos solo encolan; no ejecutan dominio dentro del thread de la
  librería;
- payloads compartidos se validan contra `protocol/` cuando HD-006 exista.

## 12. Simuladores y estrategia DEV

Adapters obligatorios para iniciar HD-007:

- `FakeSerialTransport`: handshake, ACK por etapas, error, timeout, disconnect,
  duplicate y malformed frame programables;
- `FakeMessageBus`: QoS-at-least-once, duplicates, reorder, disconnect y auth
  failure;
- `FakeCentralApi`: ingest idempotente, 409/version conflict, 401/403, 429 y 5xx;
- `FakeClock`: avance determinista, saltos y expiración;
- SQLite temporal real para integration tests;
- `NullCamera`: core nunca depende de cámara.

El modo simulation es explícito (`ENVIRONMENT=test|development` + adapter
selection validada). Producción rechaza fakes y no cae silenciosamente a mock si
falta hardware.

## 13. Instalación DEV reproducible especificada

Flujo objetivo, a implementar mediante scripts:

```text
python3.10 -m venv edge/.venv
edge/.venv/.../python -m pip install --upgrade <pip-version-pinned-by-tooling>
edge/.venv/.../python -m pip install --require-hashes \
  -r edge/requirements/lock-py310-dev.txt
edge/.venv/.../python -m pytest edge/tests
```

Los scripts PowerShell/Bash:

- verifican Python 3.10 y arquitectura esperada;
- nunca reutilizan `.venv` Desktop ni legacy;
- no leen `.env` implícito;
- soportan `--env-file` DEV explícito;
- ejecutan compile, lint/type/unit/integration/contract/failure tests;
- no necesitan serial, broker, API, DB central ni cámara reales.

Para Jetson se creará un venv separado a partir del lock aarch64. Paquetes
system/JetPack se enumeran y versionan por imagen/OS; no se mezclan de forma
implícita con core. La validación real de Jetson es requisito de release, no de
este diseño.

## 14. Matriz de pruebas

| Nivel | Cobertura mínima |
|---|---|
| unit | config, redaction, state machines, expiry, dedupe, backoff, health, conflict policy |
| store integration | migrations, transacciones, crash/restart, WAL, inbox/outbox atomicidad, disk errors |
| adapter contract | mismas suites contra fake y adapter real sin side effects externos |
| serial simulation | handshake, partial/malformed frames, duplicate ACK, timeout, reconnect/session change |
| MQTT simulation | duplicate/reorder, retained command rejection, reconnect/resubscribe, ACL/auth failure |
| API simulation | idempotency, conflict, rate limit, auth expiry, partial batch acceptance |
| offline | captura/automation/local command durante corte y convergencia al volver |
| lifecycle | segunda instancia, SIGTERM, cancel during backoff, startup parcial, cleanup |
| security | secret redaction, production rejects mocks/insecure TLS/public unauthenticated bind |
| soak | colas acotadas, memory/file descriptor stability y backpressure con reloj acelerado |

Comandos de verificación previstos:

```text
python -m compileall -q edge/src edge/tests
python -m pytest -q edge/tests/unit edge/tests/contract
python -m pytest -q edge/tests/integration edge/tests/failure_injection
python -m <linter> edge/src edge/tests
python -m <type-checker> edge/src
```

Los nombres de linter/type checker y versiones se fijan en el primer
`pyproject.toml`/lock de HD-007, después de probarlos en Python 3.10/aarch64.

## 15. Failure policy

| Fallo | Conducta segura |
|---|---|
| store no abre/no es writable | fatal antes de serial; no aceptar comandos |
| serial/Arduino offline | degraded; no entregar, expirar por policy, telemetría stale |
| MQTT/API offline | continuar local, outbox durable y backpressure |
| auth/cert inválido | degraded permanente; no fallback inseguro |
| comando duplicado | devolver resultado conocido; no reejecutar |
| ACK desconocido/de sesión anterior | registrar y rechazar correlación |
| payload/frame inválido | no ejecutar; error observable y rate-limited |
| outbox llena/disk low | degradar/rechazar trabajo no esencial; nunca borrar historial sin policy |
| camera falla | camera degraded; core no reinicia |
| Automation rule inválida/stale | no ejecutar y registrar motivo |

## 16. Decisiones derivadas

- `DEC-036`: un proceso `edge-core` es owner serial; cámara se aísla.
- `DEC-037`: SQLite es store durable local inicial detrás de un port.
- `DEC-038`: Python 3.10 + PEP 621 + locks por plataforma/hashes; venv separado.

Son decisiones internas del runtime, compatibles con `DEC-031`–`DEC-035` y
revisables sin cambiar keys o contratos externos.

## 17. Fuera de alcance y gates

- no crear adapters reales ni modificar `firmware/` como parte de HD-004/HD-007;
- no elegir pinout/wiring ni traducir comandos legacy;
- no fijar topics/payloads serial/MQTT definitivos antes de HD-006;
- no instalar systemd ni paquetes en Jetson;
- no usar broker/API/DB/certificados reales;
- no flashear ni activar actuadores;
- no decidir calibración ml↔tiempo.

## 18. Verificación HD-004

- [x] comportamiento útil legacy separado de código/config a descartar;
- [x] layout, procesos y ownership definidos;
- [x] configuración tipada y validación fail-closed especificadas;
- [x] startup/shutdown, reconexión y backoff definidos;
- [x] liveness/readiness/degraded y logging definidos;
- [x] estrategia Python/dependencias/locks/Jetson/DEV especificada;
- [x] ports, simuladores, tests y failure injection detallados;
- [x] ninguna credencial, código legacy, hardware o deployment utilizado.

HD-005/HD-006 y HD-007 quedaron completados en su alcance de auditoría,
contrato y simulación. Siguiente: HD-008 implementa firmware consolidado con
compilación/simulación, sin asumir wiring ni flashear hardware.
