# HydroBox Edge

Estado: **HD-007 COMPLETADO / HD-019 SMART RULES EDGE IMPLEMENTADO / DEPLOYMENT GATED**

Runtime Edge moderno y aislado para Jetson y desarrollo local. Esta carpeta no
reutiliza el Edge legacy, no contiene secretos y no abre serial, MQTT, API ni
hardware mientras solo se usen los adapters `fake`/`disabled`.

Adaptador Linux pySerial3.5 preparado bajo el port serial existente, verificado
solo con PTY efímeros. La composición aún rechaza `pyserial`; no se eligieron
puerto/DTR/RTS físicos ni se habilitó hardware. Detalles de límites y HIL en
[transporte nativo](../docs/project/DESKTOP_NATIVE_SERIAL_TRANSPORT.md).

## Baseline actual

Limpieza de telemetría confirmada>30d integrada al ciclo Sync existente, sin
worker nuevo. Consulta systemd de solo lectura y contraste UTC/monotónico;
reloj incierto o writer ocupado conservan todo. Lotes de hasta4 cada10s, sin
purga de pendientes/latest/evidencia ni VACUUM. Solo en composición con Sync y
enlace físico; transportes deshabilitados/permanentemente caídos pueden posponer
la limpieza. No desplegado/validado en Jetson. Evidencia y límites en
[retención runtime](../docs/project/DESKTOP_RETENTION_RUNTIME.md).

- CPython objetivo: 3.10; paquete PEP 621 independiente del Desktop.
- `paho-mqtt==2.1.0` es la primera dependencia directa, fijada con hash en los
  locks DEV y Linux aarch64; la validación Jetson sigue pendiente.
- Configuración únicamente mediante variables `HYDROBOX_EDGE_*` explícitas.
- Producción rechaza adapters fake, serial deshabilitado y ausencia total de
  transporte central.
- SQLite local con WAL, schema v16, journal, inbox MQTT/commands, batches, outbox
  idempotente, retry, receipts terminales y copia/runtime durable de Smart Rules.
- Calendarios: lector y reemplazo transaccional del snapshot completo preparados;
  definiciones, revisión y journal se instalan juntos. Fallo parcial conserva la
  copia anterior, pausa/baja la retira del conjunto activo y conserva su versión
  para rechazar resurrecciones obsoletas. Sin descarga periódica/ledger/runner
  compuestos aún. Migración SQLite10 aditiva; Core10 no cambia. Detalle en
  `../docs/project/DESKTOP_AUTOMATION_FEED.md`.
- Registro de ocurrencias preparado en SQLite11: identidad por calendario/instante,
  definición original durable y reserva/journal bajo transacción del owner.
  Duplicados no renuevan fechas ni crean otra reserva. Sin planner/admisión/runner
  compuestos; recorded no significa ejecución/ACK. Detalle en
  `../docs/project/DESKTOP_AUTOMATION_OCCURRENCES.md`.
- Cálculo puro de horarios compartido con Desktop y pasos inmutables de cursor
  preparados (DEC-097): primera versión empieza en su recepción completa,
  versiones ya conocidas conservan su avance/tolerancia. Cursor durable preparado
  en SQLite12: inicialización/avance/reserva/journal del mismo owner, CAS y rollback.
  Sin conexión al worker/admisión física aún. Ver
  `../docs/project/DESKTOP_AUTOMATION_CURSOR_STORAGE.md` y
  `../docs/project/DESKTOP_AUTOMATION_PLANNING_DESIGN.md`.
- Órdenes de reglas guardan intención/autor originales antes de I/O; Sync registra
  ese hecho en la misma API y guarda su recibo antes de exportar resultados.
  Respuesta perdida no reejecuta comandos. Outbox v8 añade enlace nullable a la
  orden, sin tabla/DB nuevas; upgrade conserva datos y NO infiere actores antiguos.
  El bloqueo de un registro no retiene telemetría ajena. Control humano local
  sigue pendiente de arbitraje/activación; este flujo no lo autoriza.
- Autoridad causal preparada en SQLite v9: historial/cabeza y publicación en el
  mismo Sync/HTTPS/outbox, con registro original y recibos durables antes de
  resultados recovery. Origen local_recovery explícito, fuera del recorrido
  físico antes del límite; sin productor humano/timer/IPC WRITE activos. Upgrade
  conserva datos originales, no rellena generaciones y no modifica Core v9.
- Health separa storage, hardware y conectividad remota.
- Logging JSON/texto redacta campos sensibles.
- Codec Edge independiente validado contra todos los fixtures físicos v1.
- Fakes serial/MQTT-like programables y supervisor cancelable con backoff.
- Timeouts connect/handshake/close y cleanup de tareas en cancelación; un cierre
  fallido impide reconectar. Los adapters deben cooperar con la cancelación.
- Framing incremental con buffer máximo de 512 bytes, timeout parcial,
  LF/CRLF y descarte de líneas inválidas integrado al enlace físico simulado.
- Handshake exige las 12 capabilities canónicas y activación explícita.
- Enlace físico simulado con un reader, writes serializados, heartbeat `armed`,
  detección stale, reconexión y shutdown cancelable.
- Commands se persisten antes del envío; `sent != ACK`, expiry, retry/QUERY
  temporizados, recovery durable y replay entre sesiones están protegidos.
- ACK, errores, reported state y telemetría alimentan journal/outbox durable;
  zero y missing permanecen distintos.
- `SmartRuleRunner` headless evalúa únicamente umbrales v1 reversibles sobre
  telemetría durable, con hysteresis, debounce, freshness, cooldown, prioridad,
  hold de autoridad externa y commands `set_state` idempotentes. No admite
  dosing, no escribe serial directamente y no cambia MQTT/Sync v1.
- Fake API modela idempotencia, conflictos, rate limit y command cursors.
- Sync por API fake exige ACK de ingestión explícito y soporta respuesta parcial/
  reanudación; no confunde publish MQTT con persistencia central.
- Catch-up de commands+dosing reutiliza el inbox MQTT byte-idempotente y conserva
  su cursor en SQLite solo después de procesar la página completa.
- El feed HTTPS de Smart Rules usa identidad Edge, ETag/revisión fuerte y cursor
  opaco; valida todas las páginas antes de reemplazar atómicamente la copia
  SQLite y conserva el último snapshot bueno ante fallos o cambios concurrentes.
- Composition root simulado con lock por state dir, supervisores, workers,
  lifecycle journalizado y shutdown acotado. Adapters reales fallan cerrados.
- El MessageBus fake seleccionado participa en composition, health y reconexión;
  consume los envelopes MQTT v1 canónicos, pero no representa un broker real.
- El inbox MQTT v1 persiste los bytes exactos antes del handoff, deduplica por
  `message_id`, recupera commands tras restart y conserva dosing como
  `pending_calibration`. `handed_off` no significa ACK físico.
- El adapter Paho usa MQTT 3.1.1, sesión persistente, mTLS/hostname verification,
  topics exactos, QoS 1 y ACK manual solo después del procesamiento durable.
- Application/domain dependen de ports para reloj y codec; IDs de sesión se
  generan mediante una fábrica inyectada desde composition.
- Failure injection cubre store read-only/lleno, schema futuro incompatible,
  deadline de shutdown, backpressure serial y 256 batches acelerados.
- Tests usan directorios temporales y no conectan servicios reales.
- `hydrobox-edge-camera` es un proceso opcional separado: config fail-closed,
  control de demanda HTTPS autenticado, grants WHIP efímeros, buffer latest-frame
  acotado y lifecycle cancelable están implementados. Captura/encoder/publicador
  WHIP físicos siguen pendientes de Jetson/cámara/relay reales.

La proyección local de lecturas (`domain/local_snapshot.py`) prepara DTOs
inmutables de sensores/estado sin I/O ni controlar hardware. IPC/UI están
implementados con opt-in explícito; no hay servicio Jetson desplegado.
Desde schema v6 se conserva identidad del reporte y el router
expone edad monotónica, sin renovar duplicados ni datos tras reinicio. Filas
anteriores quedan unverified; ver `../docs/project/DESKTOP_LOCAL_OFFLINE_DESIGN.md`.

`scripts/profile_recovery_password.py` es un probe opt-in de recursos para el
perfil de recuperación aceptado, no un login ni una selección automática.
Solo datos sintéticos, sin DB/red/Edge; tests usan un KDF simulado, sin sumar
hashes costosos a cada CI. Ver `../docs/project/DESKTOP_LOCAL_RECOVERY_PROFILE.md`.

La base interna `application/local_recovery.py` implementa credencial y sesiones
solo lectura (DEC-092), con un hash off-loop, intentos durables y SQLite v7 sin
cuenta por defecto. El adapter `adapters/unix_local_read.py` conecta ese servicio
con snapshots del owner; solo Linux, UID del kernel/allowlist y filesystem
validado. El runtime existente lo compone SOLO con el par no secreto
`HYDROBOX_EDGE_LOCAL_READ_SOCKET` / `HYDROBOX_EDGE_LOCAL_READ_ALLOWED_UIDS`;
ambos vacíos conservan el comportamiento anterior. Requiere directorio IPC
seguro separado del estado/DB privados y credencial YA provisionada. No crea
cuenta ni directorio IPC; si falta credencial informa UNPROVISIONED sin escuchar.
Fallo de endpoint se contiene, sin detener cultivo ni reintentar bind. El cierre
drena canales/hash antes de SQLite/lock, también bajo cancelación. Los modos
check-config/self-test/diagnostics no lo arrancan. Sin serial, lecturas persistidas
son no verificadas, nunca live. Config/provisión/deployment reales no cambiados.
Cliente Desktop e116de8 valida servidor antes del password; UI74f0d0b publicada
se conecta con opt-in explícito y lecturas automáticas, sin crear listener/cuenta.
Ver `../docs/project/DESKTOP_LOCAL_READ_IPC.md`.

El canal administrativo separado requiere `HYDROBOX_EDGE_LOCAL_ADMIN_SOCKET`
explícito, directorio0700 ya existente y peer kernel UID0; no se expone reset en
el IPC read-only. `hydrobox-edge-recovery` declara status/init/rotate con ruta y
UID del servicio explícitos, sudo y frase oculta/confirmada en TTY. Comprueba
servidor antes del secreto, sin argv/env/stdin ordinario. Reutiliza la operación
`provision_for_owner` y el MISMO worker/store: generación/commit/auditoría atómicos.
No activa servicios ni crea directorios/cuentas por defecto. Ver
`../docs/project/DESKTOP_LOCAL_PROVISIONING.md`; provisión real sigue gated.

Verificación vigente: **353 tests Edge**; Linux root aislado **349 pass +4 skipped**,
Windows **312 pass +41 skipped** (37 Linux-only; en Linux no-root dos casos de
UID distinto requieren además skip explícito). Los cuatro opt-in previos siguen
siendo peers firmware/MQTT/Sync. Compileall con Python 3.10; los harnesses
cross-repo MQTT y Sync v1 pasan
**1/1** cada uno cuando se habilitan explícitamente.
El contrato HTTPS Sync v1 ya tiene schema/fixtures canónicos, validador Python,
mapper durable de los nueve eventos y coordinador local de catch-up. El mapper
compone telemetría desde muestras SQLite y mantiene UUID/secuencia deterministas.
`scripts/verify-sync-v1-cross-repo.ps1` valida upload+catch-up contra Laravel y
SQLite temporal: respuesta perdida, retry/restart, duplicate, conflicto, receipts
mixtos y cursor durable. La operación local está en
`docs/project/SYNC_OFFLINE_OPERATIONS.md`; no representa un deployment real.
El adapter HTTPS valida TLS/hostname, bearer desde archivo, timeout, envelopes y
errores. El coordinador aplica receipts terminales y backoff durable; upload y
catch-up ya comparten una sesión supervisada en el composition root. Esto no
acredita un servidor remoto ni un deployment.
La instalación DEV Windows del baseline fue validada en un venv temporal aislado
y el nuevo lock Paho se validó offline en un target temporal. El Python embebido
disponible no incluye `venv`, por lo que no se repitió la creación completa del
venv. El script POSIX, Jetson/aarch64 y adapter serial siguen pendientes;
detalle en `../docs/project/EDGE_IMPLEMENTATION_STATE.md`.

El adapter `pyserial` todavía no está implementado. HTTPS existe detrás del port
y está compuesto de forma fail-closed; MQTT ya tiene adapter productivo
validado contra un broker efímero mTLS/ACL de test,
pero esto no acredita broker institucional ni deployment. Producción continúa
fail-closed porque aún requiere el adapter serial físico.

## Verificación

Desde la raíz Desktop, con un intérprete CPython 3.10:

```powershell
./edge/scripts/verify.ps1 -PythonPath <python-3.10>
```

```bash
./edge/scripts/verify.sh /path/to/python3.10
```

El override de versión de los scripts solo permite validar compatibilidad local
durante desarrollo. No cambia el baseline ni autoriza release/deployment.

## Instalación DEV aislada

Los scripts crean o reutilizan únicamente el venv indicado, instalan el lock con
`--require-hashes` y enlazan `edge/src` mediante un `.pth` DEV editable, sin usar
el venv Desktop. Puede indicarse un wheelhouse para una instalación sin red:

```powershell
./edge/scripts/install-dev.ps1 -PythonPath <python-3.10> -VenvPath ./edge/.venv -WheelhousePath <wheelhouse>
```

```bash
./edge/scripts/install-dev.sh /path/to/python3.10 ./edge/.venv /path/to/wheelhouse
```

No se versionan wheels. Cualquier cambio de dependencia debe regenerar los locks
con hashes y validarse en Windows, Linux y Jetson antes de release.

## Configuración segura

Copiar los nombres de `.env.example` a un mecanismo local no versionado y
reemplazar `<absolute-state-directory>`. El runtime no carga `.env` desde el
directorio actual.

El proceso aislado de cámara usa el inventario separado
`camera.env.example`. Su default permanece deshabilitado; el bearer se entrega
mediante archivo privado y solo se lee en memoria al conectar. No copiar estos
valores al `.env` de Desktop ni habilitar `whip` hasta disponer del relay/API,
CA, credencial y hardware autorizados.

En Linux productivo, el directorio de estado debe ser accesible únicamente por
su usuario propietario (`0700`) y tanto el bearer de API como la clave privada
MQTT y la SQLite/sidecars deben permanecer owner-only (`0600`). El runtime
rechaza symlinks, archivos no regulares y permisos de grupo/otros para material
sensible. Los certificados públicos CA/cliente no se tratan como secretos, pero
su clave privada sí. Ejemplo de preparación manual, sustituyendo las rutas por
las aprobadas para la instalación:

```bash
install -d -m 0700 /var/lib/hydrobox-edge
chmod 0600 /etc/hydrobox-edge/edge.token /etc/hydrobox-edge/client.key
```

No se debe copiar ningún valor sensible a este repositorio ni a logs. La
instalación real, propietario de servicio y rutas `/var`/`/etc` continúan
**DEPLOYMENT GATED** hasta autorizar la Jetson.

Pruebas seguras disponibles:

```text
python -m hydrobox_edge --check-config
python -m hydrobox_edge --self-test
python -m hydrobox_edge --diagnostics
python -m hydrobox_edge --trace-id <command-or-batch-id> --limit 100
python -m hydrobox_edge --run
hydrobox-edge-camera --check-config
hydrobox-edge-camera --self-test
```

`--self-test` solo abre la base SQLite indicada y la cierra. No inicia adapters.
`--diagnostics` entrega health y contadores durables de baja cardinalidad;
`--trace-id` entrega únicamente metadata acotada del journal, nunca payloads.
Ambos son locales y tampoco inician transports.
`--run` compone MQTT/HTTPS reales únicamente cuando su configuración segura está
completa; el serial físico aún no existe y producción falla cerrada. No debe
confundirse con un deployment productivo.
Los comandos de cámara no abren media: validan configuración o ejecutan un
self-test sin dispositivo. El adapter HTTPS está probado por inyección; no
acredita API, relay, Jetson ni cámara reales.

## Límites vigentes

- no deployment ni servicios systemd;
- no credenciales, broker, API o DB central reales;
- no serial, pinout, wiring, flash o cargas físicas;
- no importar `Legacy-Reference/` ni `Firmware/`;
- cambios incompatibles al protocolo v1 requieren HARD GATE.


### Historial de omisiones preparado (2026-11-05)

El ingreso set_state conserva omisiones originales en el mismo owner/outbox y
las publica después de los recibos de autoridad y registro ganador. El mapper
existente usa batch Sync2 solo si incluye la nueva omisión; los demás lotes
conservan Sync1. SQLite14 añade únicamente un índice de journal para recuperación.
No hay nuevo runner/cola ni replay físico. Core11 y receptor Web compatibles
primero; despliegue/hardware siguen pendientes. Detalle y pruebas exactas en
[publicación de omisiones](../docs/project/DESKTOP_CALENDAR_OMISSION_PUBLICATION.md)
y [CURRENT_STATE](../docs/project/CURRENT_STATE.md).

## Captura GStreamer opcional en preparación

`camera/gstreamer_capture.py` implementa CaptureDevice con MJPEG720p30→H264
software y memoria acotada. Importar/construir no abre cámara; el CLI no lo
activa todavía. Prueba sintética nativa en Ubuntu22.04/GStreamer1.20:
`bash scripts/verify-camera-gstreamer.sh` desde Desktop. No usa V4L2 real.
Ver `docs/project/DESKTOP_GSTREAMER_CAPTURE.md`; preview local/WHIP/HIL pendientes.

## Conflictos de calendarios y sincronización

DEC-100 omite activaciones de duración distinta del mismo actuador/instante;
Apagar prevalece. El planner prepara resolución y metadata en una transacción
sobre journal/cursores/outbox existentes. Sync publica hechos de evento2/batch2
sin ganador/orden/ACK ficticios; los datos legacy siguen en1. Requiere Core12
explícito y proveedor compatible antes de habilitar el productor en un despliegue.
Reinicio/respuesta perdida conservan identidad/cuerpo/fecha; rechazo terminal
no genera reenvío. No habilita run_for/runner ni hardware por guardar historia.
Ver docs/project/DESKTOP_TIMED_OMISSION_SYNC_DESIGN.md desde raíz Desktop.

## Preparación de servicio local (2026-11-09)

El CLI admite `--run-local-recovery`: perfil de preparación Linux sin serial,
MQTT, API, fakes ni captura, con usuario de servicio distinto del lector. Admite
camera-auth opcional para un UID de cámara separado. Usa el
mismo runtime/SQLite y los canales existentes; no equivale a cultivo offline
instalado. Plantillas y límites en
[`DESKTOP_LOCAL_SERVICE_PREPARATION.md`](../docs/project/DESKTOP_LOCAL_SERVICE_PREPARATION.md).
No instala ni activa servicios y no modifica los requisitos de producción.

El CLI de cámara añade `--run-local-preview` con adapter `local`, dispositivo
by-id y roles/endpoints explícitos, sin API ni publicador remoto. Check/self-test
siguen sin abrir recursos. Su ejecución sí es opt-in físico, no una comprobación
de instalación: ver el perfil en `docs/project/DESKTOP_CAMERA_LOCAL_RUN_PROFILE.md`
desde raíz Desktop. No activar en Jetson por el resultado de fixtures sintéticos.
