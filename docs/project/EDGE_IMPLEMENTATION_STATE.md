# HD-007 — Evidencia de cierre y límites

Actualización operativa2026-10-24 / #27:097d9a2 LOCAL implementa canal/CLI sudo
de recuperación local, separados de lectura y cuentas API. Un owner/store/worker,
permisos/UID kernel, confirmación TTY sin secretos argv/env/logs. No configuración
Jetson real; Edge353 enumerados: Windows312 PASS/41 skips, Linux349 PASS/4 skips.
Focal no-root36 PASS, CLI real/IPC/scrypt/SQLite temporal PASS Linux root aislado.
CI propia de base publicada cc7eda1/40079357703: ejecución ecosystem PASS,
solo uploader/cuota falla; no verde integral ni CI del nuevo canal local.

Corte previo93f959b PUBLICADO prepara provisión atómica
de credencial en el único worker/store de recuperación, con versión esperada,
admisión auditada y drenaje; sin RPC/CLI/autoridad OS expuestos.17 nuevas;
Edge330 enumerados:298 PASS/32 skips Windows,326 PASS/4 skips Linux root.
Scrypt real+DB privada temporal PASS ambos. DESKTOP_LOCAL_PROVISIONING.md.
Arranque e8fa1e5 PUBLICADO ena94b40c; CI propia40077075313 verifica ecosystem
PASS (Edge313/6 skips, Desktop2353/9 skips, Web131/2152 aserciones, Android
BUILD SUCCESSFUL9m12s), FAILURE exclusivamente uploader/cuota. No cubre provisión
local ni es verde integral; sin nuevo run nativo por paths solo Edge.

Corte de arranque: e8fa1e5 compone canal de lectura
en el mismo runtime/store/link Edge con opt-in explícito, privado y sin cuenta
por defecto. Sin provisión administrativa ni servicio Jetson desplegado.
Fallo de endpoint aislado; stop drena hash/canales antes de SQLite/lock.
Edge313 enumerados: Windows281 PASS/32 skips17.217s, Linux root309 PASS/4 skips
50.773s; cliente/UI/fronteras34:33 PASS/1 skip Windows y34 PASS Linux.
CI de UI publicada9f7c28e40075522703/40075522802 pasó verificaciones, solo cuota
uploader falla; no verde integral. No confundir con CI propia del arranque.
Detalle operativo/pendientes en CURRENT_STATE y DESKTOP_LOCAL_READ_IPC.md.

Cortes previos:95aeecf PUBLICADO añade IPC de lectura
conectado al servicio y fuente existentes, con kernel peer/allowlist, permisos/
inode y recursos acotados.290 enumerados:286 PASS/4 skips Linux root,268 PASS/
22 skips Windows (18 Linux-only). Sin arranque/cliente UI/provisión real/HIL.
Cliente publicadoe116de8 valida servidor/kernel UID antes del password, sin Edge
importado en Desktop ni entrada UI.19 focales PASS Windows/Linux;295 Edge:
291 PASS/4 skips Linux root,268 PASS/27 skips Windows. Dos fixtures de UID
distinto requieren root; no-root los omite explícitamente. Sin activación real.
74f0d0b publicado conecta formulario/controlador y lecturas automáticas con opt-in
explícito, sin importar Edge en producto UI.143 regresiones:142 PASS/1 skip Windows,
143 PASS Linux, Qt→IPC→Edge/store temporal incluido. Provisión Edge real todavía
pendiente; no nuevo control/cámara/HIL.

Corte previo8b83755 PUBLICADO añade credencial/sesiones/
intentos de recuperación y SQLite v7 aditivo, sin provisionar cuenta ni conectar
runtime/IPC/UI. Perfil funcional DEC-092 aceptado por el usuario.263 enumerados/
259 PASS/4 skips Windows/Linux; scrypt real+SQLite temporal1/1 PASS ambos.
No nueva aceptación HIL ni servicio de recuperación activo en la Jetson.

Corte previo: c4ce197 PUBLICADO añade SQLite v6 y edad
monotónica de STATE; datos anteriores conservados sin identidad inventada,
upgrade probado desde v1/v5 y rollback del DDL fallido.479f2a1 PUBLICADO difiere
órdenes durante handshake antes de validar capabilities. Suite Edge en ese corte:
227 enumerados/223 PASS/4 opt-in skips Windows y Linux sin red; Sync v1 contra
Laravel temporal1/1 PASS. Sin listener local, UI offline ni deployment/HIL.
El historial siguiente conserva los cortes de cada fase, no conteos vigentes.

Actualizado: 2026-09-23. **HD-007, WB-007, HD-012 Y HD-015 COMPLETADOS LOCALMENTE / DEPLOYMENT GATED**.

## Bloques verificables

| Commit | Unidad | Verificación al cierre |
|---|---|---|
| `19b6d79` | Paquete/config/SQLite/health/logging/CLI seguro | foundation |
| `a672f87` | Codec independiente, fakes serial/bus, supervisor | 28/28 Edge |
| `5c29594` | Sesión, inbox durable, dispatch/ACK/ERROR, telemetría, outbox, API fake | 49/49 Edge Python 3.10.11 |
| `927cef5` | Stop/cancel drena tareas; timeouts connect/handshake/close; cleanup falla sin reconectar | 53/53 Edge Python 3.10.11 |
| `7c3f5d5` | Framing incremental, timeout parcial, descarte hasta LF y buffer máximo 512 bytes | 60/60 Edge Python 3.10.11 |
| `e656785` | Enlace físico simulado: owner único, handshake/heartbeat, write lock, reconexión y shutdown | 66/66 suite previa + 7/7 PhysicalLink final |
| `d97f1b0` | Recovery de comandos, timers retry/QUERY, presupuesto durable y no replay cross-session | 71/71 Edge Python 3.10.11 |
| `7d00cdc` | SQLite v2, batches de telemetría completos/parciales, replay, gaps y freshness | 77/77 Edge Python 3.10.11 |
| `cdcb7bd` | Sync API fake con ACK parcial, resume idempotente e intentos durables | 82/82 Edge Python 3.10.11 |
| `830b8b5` | Lock, composition root, Arduino fake, supervisores y shutdown integral | 87/87 Edge Python 3.10.11 |
| `cdf526b` | Venv DEV aislado/offline y enlace source editable | Windows validado; POSIX pendiente |
| `61a3df1` | Failure injection y backpressure; errores SQLite tipados | 93/93 Edge Python 3.10.11 |
| `47be863` | Codec/reloj/session IDs invertidos mediante ports/inyección | 94/94 Edge Python 3.10.11 |
| `1cc9e59` | MessageBus fake compuesto, health granular y reconexión | 96/96 Edge Python 3.10.11 |
| `b7587e1` | Extensión WB-007: SQLite v3, inbox/consumer MQTT v1, dedupe y recovery previo al handoff | 112 tests: 110 pass + 2 HIL skipped; compileall |
| `0b75883` | Subscriber Paho MQTT 3.1.1: mTLS, sesión persistente, topics exactos y ACK manual durable | 118 tests: 116 pass + 2 HIL skipped; regresión 20/20; compileall |
| `eb2a273` | Harness Web→broker efímero mTLS/ACL→Edge→SQLite, redelivery y negativas | suite por defecto 119: 116 pass + 3 skips; harness explícito 1/1 |
| `e26eeb2` + `42aea37` | Contrato Sync v1: schema/fixtures, seis sensor keys y validador Python estricto para nueve eventos | suite actual 124: 121 pass + 3 skips; 5/5 contrato Sync |
| `a37c903` | Catch-up de commands+dosing sobre el inbox MQTT existente y cursor durable en metadata SQLite | suite actual 129: 126 pass + 3 skips; compileall |
| `fb78dce` | Transporte HTTPS Sync v1 con TLS/hostname, bearer externo, timeout, receipts/feed estrictos y errores tipados; sin composición | suite actual 134: 131 pass + 3 skips; compileall |
| `70383d5` | SQLite v4 conserva intentos, próxima fecha, error y receipt terminal inmutable por item de outbox | suite actual 135: 132 pass + 3 skips; compileall |
| `300ff0d` | Mapper durable de outbox a los nueve eventos Sync v1, incluida composición de telemetría y receipts de recepción MQTT/HTTPS | suite actual 138: 135 pass + 3 skips; compileall |
| `464f7f3` | Coordinador Sync v1 con receipts terminales atómicos, cobertura de telemetría, retry durable y backoff/Retry-After | suite actual 140: 137 pass + 3 skips; compileall |
| `ec99d8d` | Composición de sesión HTTPS compartida por upload/catch-up, lifecycle supervisado y backoff de polling | suite actual 142: 139 pass + 3 skips; compileall |
| `84d83cb` + Web `aab53d0` | Harness Edge↔Laravel real sobre SQLite temporal: catch-up, pérdida de response, retry/restart, duplicate, conflicto, receipts mixtos y cursor durable | harness explícito 1/1; Web 167/167 |
| `acdce82` | Health/logging operacional para thresholds de retry, receipts rechazados y recuperación | suite actual 144: 140 pass + 4 skips; compileall |
| `60e545d` | HD-015: métricas durables, health document y traza de journal acotada/sin payload vía CLI local | suite actual 148: 144 pass + 4 skips; compileall |

La tercera unidad recuperó 15 archivos staged incompletos. La revisión añadió
regresiones para send incierto, ACK accepted perdido/tardío, errores terminales,
resultado inmutable, correlación durable, heartbeat obsoleto/regresivo, wrap,
capabilities y retry budget conservado al reabrir SQLite.

La extensión WB-007 no reabre el alcance histórico de HD-007: conecta el
contrato MQTT v1 aceptado al runtime simulado. Persiste los bytes recibidos en
un inbox separado antes del handoff, rechaza conflictos de UUID, recupera tras
restart y no convierte `handed_off` en ACK. Dosing queda durable como
`pending_calibration`. El adapter Paho real y el publisher Web ya superan un
harness efímero TLS/ACL. Esto cierra WB-007 localmente, pero no acredita el
broker institucional, PKI real, Linux/Jetson ni deployment.

## Invariantes ya aplicados

- Registrar intención de envío antes de serial; send fallido/cancelado puede
  haber entregado bytes. No confundir received, sent, accepted y completed.
- Deadline limita aceptación, no prueba ausencia de ejecución: tras envío
  ambiguo expirado o accepted se usa QUERY; UNKNOWN_COMMAND no prueba fracaso.
- Hasta tres intentos COMMAND por UUID (primero + dos retries), mismo envelope;
  presupuesto durable y retry cada 750 ms. QUERY queda rate-limited a 2 s;
  `run_for` espera además su duración después del ACK accepted.
- Resultado conocido se consulta tras restart sin serial. Ningún command ambiguo
  se reproduce automáticamente al cambiar boot/session.
- ACK real completed puede llegar sin accepted observado. ACK accepted tardío
  no retrocede el estado. Evidencia terminal contradictoria falla sin sobrescribir.
- Uptime monotónico con wrap, heartbeat armed fresco y margen conservador de
  100 ms para simulación, no valor físico calibrado. Reconnect renueva sesión.
- Outbox interna conserva UUID/session/boot y creación UTC en SQLite; valores
  missing no se convierten en cero. JSON durable rechaza NaN/infinito.
- Fake API permite releer cursores y conserva idempotency keys. No es una API
  desplegada ni fija un contrato compartido con Web/Mobile.

## Cierre HD-007

1. **Lifecycle base COMPLETADO:** cleanup stop/cancel en connect/handshake/
   disconnect/backoff, timeout de conexión/negociación/cierre y pruebas colgadas.
   Requiere adapters cooperativos; no puede matar código nativo bloqueante.
2. **Composition root COMPLETADO EN SIMULACIÓN:** `PhysicalLink` integra stream,
   sesión, router y supervisor con un reader, writes serializados, heartbeat,
   stale/reconnect y cierre cancelable. El proceso adquiere lock antes de SQLite,
   compone serial/API/workers, journaliza lifecycle y drena owners. `--run`
   admite MessageBus fake/disabled/Paho; serial y HTTPS reales continúan
   fail-closed. Producción no arranca sin serial real.
3. **Serial stream base COMPLETADO:** buffering máximo 512 bytes, fragmentación,
   ruido, LF/CRLF y timeout parcial configurable (1000 ms default simulado).
   Integración con owner, polling de expire(), handshake simulado, heartbeat y
   detección offline completados; falta validación con adapter real/hardware.
4. **Command lifecycle COMPLETADO EN SIMULACIÓN:** timers 750 ms/retries y QUERY
   por operación, deadline original, dedupe negociado, recuperación durable,
   no replay cross-session y mapeo conservador de resultados. Falta conectarlo
   al composition root/entrada central y validar contrato remoto definitivo.
5. **Telemetry COMPLETADO EN SIMULACIÓN:** SQLite v2 conserva muestras y batches;
   timeout/capacidad/session end producen parciales sin inventar lecturas. Replay
   no refresca; gaps/reordenamiento y freshness quedan observables.
6. **Sync COMPLETADO EN SIMULACIÓN:** API fake confirma keys por lote, incluido
   ACK parcial, retry tras fallo local y resume ordenado. No equivale a una API
   central desplegada; auth, topics/payloads definitivos y MQTT siguen pendientes.
7. **Arquitectura interna COMPLETADA:** application/domain/ports ya no importan
   adapters; codec, clock e IDs de sesión entran por ports/inyección y una prueba
   estática protege la frontera.
8. **Reproducibilidad DEV WINDOWS COMPLETADA PARA EL BASELINE:** script crea venv
   propio, instala locks con hashes y enlaza source. `paho-mqtt==2.1.0` usa wheel
   universal y su lock se verificó offline en un target temporal. El Python
   embebido disponible no incluye `venv`, por lo que la creación completa del
   nuevo venv no se repitió. POSIX, Linux/JetPack/aarch64 y release siguen
   pendientes.
9. **Hardening transversal COMPLETADO EN DEV:** failure injection cubre storage
   read-only/lleno con rollback y `StoreError`, schema futuro incompatible,
   shutdown excedido, backpressure serial y soak de 256 batches con límite
   durable a través de restart. Redacción, health/freshness y locks conservan
   cobertura.
10. **Criterios HD-007 VERIFICADOS:** runtime/instalación DEV Windows,
    configuración externa, ports/adapters simulados, lifecycle, reconexión,
    logging, routing, telemetry, fault injection y documentación pasan 96/96 y
    compileall. Ningún servicio legacy, hardware ni endpoint real fue usado.

## Handoff fuera de HD-007

- `install-dev.sh`, Linux x86_64, JetPack/aarch64 y packaging/release con hashes
  requieren un entorno Linux/Jetson disponible; no son evidencia simulable en
  este host.
- pyserial, systemd y validación Linux/Jetson se implementarán en sus fases. El
  transporte HTTPS ya existe sin composición ni endpoint real probado. MQTT Paho
  existe y el flujo Web→broker→Edge está validado solo
  con certificados/ACL efímeros; operación institucional sigue gated.
- El feed catch-up ya converge en el inbox MQTT y conserva su cursor SQLite
  después de la página completa. La outbox ya produce batches Sync v1
  deterministas y SQLite v4 conserva retry/receipts. `SyncCoordinator` ya aplica
  responses terminales y backoff. Upload/catch-up ya se componen con el adapter
  HTTPS; la matriz cross-repo está cerrada sin DB persistente ni red externa. El
  contrato está en `protocol/sync/v1` y la operación en
  `SYNC_OFFLINE_OPERATIONS.md`.
- Firmware consolidado continúa en HD-008; ACK/reported state end-to-end en
  HD-009; Desktop retira HardwareThread físico en HD-010.

## Límites

No tocamos Core SQL, DB persistente, Desktop físico, firmware ni legacy.
Se implementó solo el adapter MQTT real, todavía sin broker operativo; ningún
hardware fue probado. El protocolo v1 Accepted no se cambia. Push, deployment,
credenciales y hardware real siguen gated.
