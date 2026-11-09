# HydroBox — Roadmap maestro

Composición software local Core+cámara+Desktop preparada con ports existentes,
1124 Edge/plataforma PASS y5 E2E nativos sintéticos. CI propia de esta unidad debe
verificarse tras publicación; Core d8a7b98 CI42556504940 SUCCESS incluye2452Root.
Siguen provisión/permisos/perfil físico/servicios y aceptación Jetson/HIL/medios
remotos reales. CLI cámara no ejecuta físicos. No cerrar A13–A18/#27 ni adelantar
A19–A21; matriz de aceptación actualizada distingue software y aceptación.

Autoridad local de cámara compuesta opt-in en Core existente: misma sesión/store,
15 casos nuevos con3 roles Linux reales, suite final1111 enumeradas por plataforma PASS
con skips previstos. Defaults sin cámara intactos. Faltan composición MEDIA/auth en
proceso cámara y aceptación conjunto/Jetson/HIL, no cerrar #27/A17. CI exacta y
resultado final en CURRENT_STATE/DESKTOP_LOCAL_CAMERA_CORE_COMPOSITION.md.

Preview local Desktop preparado opt-in con reconexión automática en MISMA sesión,
sin otro login/Actualización. Scope/config/expiry/late ticket/cleanup/Main cubiertos;
4 E2E Linux sintéticos con Qt/PyAV y UIDs reales PASS. Aún faltan configuración/
composición en Core/cámara existentes, arranque/cierre conjunto, HIL y validación
física/operativa. No cerrar A15/A17/#27 por el fixture; A19–A21 esperan Desktop.
Ver DESKTOP_LOCAL_CAMERA_PREVIEW.md y CURRENT_STATE para publicación/CI propia.

Cliente Desktop3 y receptor local preparados/verificados sin activación. Misma
sesión humana, peer/boot/deadline y RGB que caduca sin otro frame, .deb temporal
comprobado. Tres E2E nativos Linux y regresiones PASS. Siguen vista/reconexión
misma sesión, configuración/composición Core/cámara y aceptación visual/Jetson.
No cerrar #27/A17 ni declarar DEC-102 E2E completa. A19–A21 después de Desktop;
se prioriza Jetson al recibir inventario de sensores/conexiones del usuario.

Productor local de vídeo preparado/1092 Edge enumeradas por plataforma PASS.
Core→cámara con UIDs/procesos distintos transporta H264 sintético y conserva
sesiones independientes; replay/logout/outage/lector lento y continuidad de
runtime remoto simulado cubiertos. Receiver/Desktop3/UI/composición/HIL aún
pendientes. No cerrar A15/#27 por este transporte; CI propia en CURRENT_STATE.

Framing puro de cámara preparado/39 focales por plataforma PASS. Gate de scope/
boot/deadline local y límites de bytes, todavía sin media-server/receiver/UI ni
composición. No cerrar A15/A17/#27 por ello. Ver CURRENT_STATE y diseño MEDIA.

Cliente auth async preparado internamente; deadline conservador desde inicio,
validación de servidor y cierre sin permiso tardío. Sin activación: media,
renovación500ms, cliente Desktop3, vista y E2E siguen pendientes. Evidencia/CI
propias en CURRENT_STATE y DESKTOP_LOCAL_CAMERA_AUTH_CLIENT.md.

Canal de permisos de cámara preparado: auth1/IPC3 explícitos y adapters Unix,
con prueba Linux de UIDs kernel distintos. Sin composición en LocalReadWorker,
CLI/config ni cliente/media/UI. La aceptación de margen1s NO acredita imagen
E2E todavía. Evidencia/CI propias: CURRENT_STATE y DESKTOP_LOCAL_CAMERA_AUTH_IPC.md.

DEC-102 aceptada: verificación de permiso de cámara cada500ms y suspensión
local máxima1s, sin apagar cultivo/captura ni viewers Web/Mobile. Autoridad
interna ticket/lease preparada, vinculada a sesión original; wire/Unix/media/
UI y E2E siguen pendientes. No cambia Core12/SQLite16 ni activa hardware.
Pruebas y estado real en CURRENT_STATE y DESKTOP_LOCAL_CAMERA_AUTH_DESIGN.md.

Actualizado:2026-11-08

Cadencia/cierre CameraRuntime corregidos localmente: consumo continuo sin ligar
lecturas al poll HTTP, grants/stop revalidados y cleanup fallido mantiene owner.
993 Edge por plataforma PASS y GStreamer1.20 sintético11 PASS. Aún sin activar
captura/preview/WHIP reales; estado/CI propia CURRENT_STATE, #27 continúa abierta.

Decoder local de cámara preparado LOCALMENTE sin Nano: reutiliza PyAV opcional y
mailbox RGB existente; recuperación tras pérdidas/SPS/PPS/IDR y contraste real
GStreamer1.20→PyAV con vídeo sintético.95 regresiones por plataforma PASS, sin
auth/transporte local/UI ni captura activados. Estado/CI propia CURRENT_STATE y
DESKTOP_LOCAL_CAMERA_DECODER.md. Cámara E2E/#27 siguen pendientes.

Corte actual: calendarios compuestos y aislamiento remoto publicados, CI propia
SUCCESS; retención de volumen preparada/CI SUCCESS y nueva composición LOCAL
en Sync/escritor con gate horario systemd. Pruebas/CI de esa composición en
CURRENT_STATE; no desplegada en Jetson. Transporte serial preparado con PTY,
sin activación/Jetson/HIL. Pruebas950 Edge por plataforma y37 packaging PASS.
Contexto/SHA/CI en CURRENT_STATE. A17/#27 OPEN; no cerrar por simulación. A19–A21
se mantienen después de Desktop. Próximo: perfiles/validación física y reloj de
Jetson, sin descartar pendientes/cámara/dosing/aceptación offline. Nano indicado
sin variante/sketch; operador no dispone de él todavía. HIL espera a tenerlo.

Cortes históricos anteriores:

Runner interno/bootstrap preparados y verificados840 Edge por plataforma, sin
composición del runtime. Reutilizan owner/store/planner, sin nuevo worker/API.
Historia central de policy y unión al pull/worker existente van después de este
checkpoint, antes de activar. A17/#27 OPEN y A19–A21 después de Desktop.

Supresión terminal local preparada en journal/planner/escritor para misfire,
prioridad y cambio causal, sin comando/replay. Historia central de estas razones,
bootstrap/runner y composición todavía pendientes. Pruebas/SHA/CI en CURRENT_STATE;
A17/#27 OPEN, A19–A21 después de Desktop.

Ingreso interno run_for reversible y omisiones con ganador preparados en el mismo
coordinador/store/Sync, sin otro esquema/API/worker. Pruebas/SHA/CI en CURRENT_STATE.
Todavía pendiente runner headless compuesto, dosing/calibración/HIL y A15 cámara;
A17/#27 siguen abiertas y A19–A21 después de Desktop.

DEC-101 aceptada: ON indefinido+temporizada simultáneos se omiten sin ganador;
OFF/safety intactos. Extensión explícita payload2, mismos Core12/SQLite14/journal/
outbox/Sync. Pruebas/SHA/CI proveedor→consumidor en CURRENT_STATE. RUN_FOR físico,
omisiones temporizadas con ganador/runner y HIL siguen pendientes; A19 después.

Core12b1554ed y proveedor Web656c029 de omisiones temporizadas publicados/CI
SUCCESS. Productor de conflictos sin ganador en journal/outbox/Sync existentes
preparado localmente, con historia/UUID/fecha originales y rechazo sin replay.
Admisión run_for/omisiones con ganador/runner y HIL pendientes. Ver
DESKTOP_TIMED_OMISSION_SYNC_DESIGN.md y CURRENT_STATE para pruebas/CI propia.


Captura GStreamer opcional preparada, sin activación: perfil candidato de cámara
recibida y11 pruebas con fuente sintética/encoder nativo1.20 PASS. Suite Edge745
por plataforma PASS con skips esperados; A15 aún requiere auth/transporte/decoder,
composición/WHIP y HIL. Ver DESKTOP_GSTREAMER_CAPTURE.md y CURRENT_STATE.


Omisiones: Core11 publicado, solo dos CHECK nuevos; receptor batchv2 explícito
publicado en MISMA API/ingesta Web, con historia ganadora/autoridad originales.
Sync v1 intacto. Suite Web670 PASS; MariaDB44 Linux y6 nuevas Windows PASS.
Productor Edge preparado y verificado:724 pruebas por plataforma; SQLite14 solo
índice para recuperación. Runner global pendiente, sin hardware/DB real tocados.
SHA/CI/siguiente en CURRENT_STATE y DESKTOP_CALENDAR_OMISSION_SYNC_DESIGN.md.

Historial temporizado v3 preparado en mismo receptor/Sync: duración entera y
original, sin otra migration Core/SQLite, sin permiso de actuación física.
734 pruebas Edge por plataforma y679 Laravel PASS. DEC-100 aceptada; selector y resolución local de conflictos sin ganador
preparados. Historia central/admisión run_for, dosing/calibración/HIL/composición
siguen pendientes.
No declarar A17 terminado por metadata. Detalle DESKTOP_TIMED_CALENDAR_FACT_SYNC.md.

**Arbitraje OFF y omisiones locales verificados2026-11-04.**
Selector determinista y revisión del conjunto dentro del escritor existente;
ganador/cursor/reservas/intento/omisiones atómicos. Journal original y vínculo de
grupo sitio/dispositivo/actuador/instante impiden replay, sin comando para quien
se omite ni otra tabla/cola/esquema.703 Edge enumeradas: Windows648 PASS/55 skips
104.558s; Linux694 PASS/9 skips33.577s,14 nuevas. Sin runner/HIL compuestos.
Próximo: historial central de omisiones en Sync existente, luego composición y
acciones restantes. SHA/CI en CURRENT_STATE; ver DESKTOP_CALENDAR_STATE_ARBITRATION.md.

Ingreso interno set_state preparado localmente2026-11-04: mismo coordinador/
escritor y transacción planner/reserva/intención/intento; tras espera revalida
autoridad/definición/prioridad y conserva deadline/margen. Solo QUERY tras
incertidumbre y prueba original, metadata no habilita I/O. Quince nuevas,689
Edge por plataforma PASS con omisiones previstas; SHA/CI en CURRENT_STATE y
DESKTOP_CALENDAR_PHYSICAL_ADMISSION.md. Sin runner/arbitraje OFF ni HIL compuestos;
A17/#27 abiertas, run_for/dosis/omisiones/retiro legacy/cámara/aceptación pendientes.

**Calendarios: hechos v2 conservados y Sync preparado localmente — 2026-11-04.**
Web0bdeef94491167349e07856d490331905f98b1fd PUBLICADO, CI41930843902 SUCCESS.
Desktop5d42a437b2f179229edffa8ddd384336b5a1eedd PUBLICADO y Ecosystem41931116748
SUCCESS. Transporte Desktop12a308acd1c327efda2fb2f6f3fdb3365643437d LOCAL;
unidad posterior SQLite13/store/Sync verificada y lista para commit/publicación.

Misma API/store/inbox/outbox/Sync. Origen automation conserva snapshot/autoridad
históricos y queda excluido de recuperación física. SQLite13 amplía solo CHECK
con rebuild/FK/rollback atómicos; Core10 intacto. Autoridad original publicada→
hecho→recibo durable→resultados; v1 recuperación conserva hecho→autoridad.
Selección lista antes de LIMIT evita bloqueo circular. Sin nueva DB/cola/worker,
runner compuesto, despacho, ACK ficticio, DB persistente ni hardware afectados.
Ver DESKTOP_AUTOMATION_FACT_SYNC.md y DESKTOP_AUTOMATION_ADMISSION_DESIGN.md.

Verificación final de esta unidad:674 Edge enumeradas, Windows619 PASS/55 skips
92.734s; Linux nativo665 PASS/9 skips29.464s. Quince pruebas nuevas cubren historia,
reinicio/respuesta perdida, conflicto/recibos dañados, gate de resultados, más de
cien hechos esperando y fresh/upgrade12→13/rollback/FK/lector antiguo. Fallos
intermedios fueron tres fixtures corregidos (request malformado, schema futuro y
salida CLI), sin cambiar protecciones/límites. Once tests root/pin PASS2.461s,
compile/diff PASS. Logs .artifacts/recovery-20261103/calendar-storage-*.txt.
No atribuir CI de5d42a43 a este código aún no publicado.

Siguiente: publicar transporte+esta unidad y comprobar CI propia. Continuar con
admisión set_state en coordinador/escritor existente y planner transaccional:
versión/hash/reloj/autoridad/prioridad comprobados después de esperar, intento
durable antes de I/O y QUERY tras incertidumbre sin COMMAND repetido. Política
OFF DEC-098 aceptada aún por aplicar, no volver a preguntar. Run_for/dosis/
omisiones, retiro legacy/composición y cámara real/A13–A18 siguen pendientes.
A19–A21 DESPUÉS de Desktop. #27/Fase31 OPEN.


## Checkpoints anteriores

Última unidad LOCAL061f6e0: captura única/fan-out local y remoto independientes en
CameraRuntime, sin otro daemon/DB/cola.15 pruebas nuevas,584 Edge Windows/Linux
con skips previos PASS. Falta auth/transporte/decoder/preview Desktop y adapters
reales; recibidas L4T36.4.7/ARM64 y GStreamer1.20.3, faltan plugins/caps V4L2. Después
calendario headless y aceptación A13–A18; A19–A21 conservan su orden. Control
3371dc1/69f58a3 publicado; paquetes41639369277 SUCCESS/Ecosystem41639369271
SUCCESS. CURRENT_STATE manda sobre los checkpoints históricos inferiores.

Corte vigente #27:14de0da/f873176 PUBLICADOS, Ecosystem41616991076 SUCCESS.
Control humano LOCAL3371dc1 implementado en IPC v2/Desktop: mismo owner/coordinador,
scope explícito, tres set_state, estado/prioridad automáticos, nunca resend tras
respuesta perdida; v1 read-only compatible.569 Edge por plataforma y67/68
Desktop Windows/Linux PASS con skips Edge documentados. Falta publicar/CI del
control, cámara offline y calendarios headless, integración/HIL/manuales/matriz.
A19–A21 van después del bloque Desktop. Ver CURRENT_STATE y
DESKTOP_LOCAL_CONTROL_IPC; los cortes inferiores conservan historia.

Estados: **IMPLEMENTADO**, **ACTUAL**, **PENDIENTE**, **POSPUESTO**. Una decisión aceptada de destino no implica que su implementación exista.

## A. Base construida

### Fase 0 — Decisiones arquitectónicas base — IMPLEMENTADO

Fresh restart DB v2, contratos lógicos iniciales, separación dominio/físico y reglas de seguridad de trabajo.

### Fase 1 — Recuperación y estabilización inicial — IMPLEMENTADO

Recuperación del proyecto Desktop, modos Development/Production y baseline multiplataforma.

### Fase 2 — Recuperación/auditoría Edge legacy — IMPLEMENTADO COMO AUDITORÍA

Código recuperado y sanitizado como referencia. No está modernizado ni desplegado.

### Fase 3 — DB v2 Core — IMPLEMENTADO

Core MariaDB con 34 tablas, una vista, versionado 1–10 e integridad base,
incluidos Automation versionado, intenciones durables de dosificación y stores
de ingestión Sync v1. Core v7 añade definiciones Smart Rules versionadas; su
runtime Edge/UI/API se completa en Fase 29.
Core v8 añade registro local inmutable y origen no despachable (código preparado
en Fase31, no migrado a DB persistente). Endpoint de registro Web implementado
publicado en66b1333. Procedencia original Edge antes de I/O implementada localmente
enb9a11f0 PUBLICADO usando inbox/SQLite v7 existente, sin tabla nueva. ecc259d PUBLICADO
integra productor HTTP/recibo durable en Sync y enlace de orden en outbox mediante
SQLite Edge v8 (independiente de Core v8). Sin WRITE manual; pruebas en DB temporal.
Contrato puro de autoridad causal Web5e203a7/Desktop05165e3 PUBLICADO, DEC-095.
Core v9 y repository Web2c91463 PUBLICADOS preparan cadena/recibos/cabezas y snapshot
original; fresh/upgrade/rollback y concurrencia probados en DB temporales. Ningún
writer/feed v2, timer o WRITE humano activado. Web6663fd3 PUBLICADO añade endpoint
Edge de registro de autoridad en MISMA API, sin efectos físicos. Desktop512b7ab
PUBLICADO prepara cadena/recibos y publicación SQLite Edge v9/Sync ordenada; no
productor activo de intervenciones ni recuperación física de ese origen.
Webbd7e31c PUBLICADO prepara creador central atómico con precondición ORIGINAL
aun sin MQTT, sin conexión HTTP/SCADA. Webe5dd6d8 PUBLICADO conecta envelope/
outbox/feed v2 desde snapshot original con misma infraestructura y sin activar
escritor humano;585 Laravel/27 MariaDB Windows/Linux/harness6 PASS. Desktop6b78065
PUBLICADO prepara recepción/rechazo terminal v2 común MQTT/HTTPS en mismo inbox,
sin entregar al ingreso físico v1.457 pruebas Edge Windows/Linux PASS;14 nuevas.
Publicación del rechazo: diseño exacto ACCEPTED en DESKTOP_COMMAND_REJECTION_DESIGN.md;
usuario aprobó después del rechazo automático inicial, ver DEC-096. Cambio
compartido/receptor y CHECK Core10 implementados LOCALMENTE, sin DB persistente
migrada. Fresh10 y verdadero CHECK9→10 temporales35 checks PASS. Receptor y SQL
PUBLICADOS: Webe3a73e9/Desktop9e6e55a/32b1b3d. Web CI40254819556 SUCCESS; Desktop
CI40254826161 spine SUCCESS/nueve etapas, global falla SOLO cuota. Productor Edge
PUBLICADOa7c6886 publica decisiones originales y recupera terminales históricos en
MISMO inbox/journal/outbox/Sync, sin retime/rebase ni física;470 Edge Windows/Linux
y harness Laravel6 PASS. Web8ef3c13/ Desktopb10076b publicados y verificados:
Web CI40260138713 SUCCESS; Desktop40260167294 spine SUCCESS/global SOLO cuota.
PUBLICADOb2a0907 prepara handoff/recovery fenced en MISMO coordinador/escritor,
con comprobación original tras cola, dentro de la tarea de I/O, commit atómico
y QUERY conservador tras incertidumbre.495 Edge por plataforma PASS con skips
existentes; ese checkpoint no conectaba aún entrada automática.
Publicado hasta Desktopf34389d/Webe17a867 el2026-11-03: CI paquetes41601023439
y Ecosystem41601023491 SUCCESS. CI Web41601066318 falla solo en nuevos avisos
audit; LOCALe73df30 actualiza dos parches compatibles con615 Laravel/32 Node/
build/auditorías PASS, sin CI propia nueva todavía.
Desktop PUBLICADO41de50f conecta MQTT/HTTPS al ingreso físico fenced original y
cierra bypass v1 remoto por otro UUID con autoridad inicializada; reglas
preservan generación/aislamiento y recuperación incierta solo QUERY.511 Edge
por plataforma: Windows465 PASS/46 skips, Linux502 PASS/9 skips existentes;
80 focales y contratos PASS. Sin hardware, WRITE humano o migraciones nuevas.
CI propia Web41605333478 y Ecosystem41605332878 SUCCESS tras push autorizado.
DESKTOP_FENCED_PHYSICAL_ADMISSION.md detalla la frontera simulada.
PUBLICADO437b712 prepara admisión manual autenticada interna: actor de sesión,
guarda tras cola, procedencia/autoridad/hold/intento atómicos y QUERY-only local.
No amplía IPC ni compone WRITE.533 Edge:Windows487/46 skips,Linux524/9 skips
existentes,22 nuevas y contratos PASS. DESKTOP_LOCAL_AUTHENTICATED_ADMISSION.md.
CI propia41613330059 SUCCESS tras push autorizado437b712/072dfa5.
LOCAL14de0da añade timer/devolución causal al mismo worker y reevaluación de
reglas por generación. Ancla monotónica durable/época, resto UTC original tras
otro arranque, rollback y hold local causal; sin renovar por logout/duplicado.
559 Edge:Windows513/46 skips,Linux550/9 skips existentes;74 focales/26 nuevas,
compile/contratos PASS. DESKTOP_LOCAL_AUTHORITY_TIMER.md. Sigue push/CI de este
temporizador y conexión compatible IPC/control Desktop; sin hardware ni UI WRITE
activada por metadata. A19–A21 después de Desktop y aceptación física pendiente.
CI40240775435 del diagnóstico publicado pasó spine/nueve etapas; fallo SOLO cuota.
No acredita los nuevos cambios locales ni una causa única del timeout anterior. Después:
integración de admisión/recovery físico con precondición original, exclusión de
bypass v1 y productor/timer/WRITE seguro.
No DB persistente migrada. Estado CI exacto en CURRENT_STATE.

### Fase 4 — Migración Desktop DB v2 Domains 1–6 — IMPLEMENTADO

Telemetry, crop cycles, sensors/ranges, users/authentication, actuators/commands y nutrients/dosing.

## B. Cerrar Desktop como base sólida

### Fase 5 — Domain 7 Automation & Scheduling — IMPLEMENTADO

Persistencia, schedules `once/daily/weekdays`, repository, services, engine, UI administrativa, historial, misfire, deduplicación, integración y tests. Core schema version 3 validado mediante fresh install y upgrade v2→v3 aislados.

### Fase 6 — Retiro scheduler legacy Desktop — IMPLEMENTADO

La responsabilidad calendario fue eliminada de `HydroBoxHardwareThread`; Hardware acepta y ejecuta solicitudes, no decide horarios.

### Fase 7 — Desktop Consolidation / Hardening — IMPLEMENTADO

Arquitectura de carpetas, repositories/services/views, imports, responsabilidades, legacy residual, configuración, errores, logging, tests, README, contratos, consistencia DB y deuda técnica.

### Fase 8A — Consolidación de contratos y documentación — IMPLEMENTADO

Contratos lógicos, arquitectura, decisiones, estado, documentación operativa y dependencias entre tracks.

### Fase 8B — Desktop Baseline Freeze — IMPLEMENTADO

Frontera estable y verificable del Desktop antes de paralelizar grandes cambios.

### Fase 8C — Backlog, Epics y GitHub Issues — IMPLEMENTADO

Issues por repo con criterios de aceptación, prioridad, dificultad, dependencias y ownership. Después se reparte trabajo al equipo.

La cobertura remota se completó el 2026-09-06: 56 issues entre Desktop, Web y
Mobile cubren fases 9–42 y el bloque UX 16A; permanecen sin assignee por decisión
del usuario. Mapa completo en `BACKLOG.md`.

**REPARTO DIFERIDO:** el usuario confirmó que todas las olas permanecen sin
assignees hasta que el equipo las reparta posteriormente. No se infieren personas
por autoría Git. Esto no bloquea continuar por dependencias del roadmap.

## C. Siguiente núcleo técnico: Edge + Arduino + Desktop

### Fase 9 — Contención y seguridad Edge legacy — IMPLEMENTADO EN REPOSITORIO

Auditoría read-only, inventario, configuración sensible sin valores, matriz de
riesgos, dependencias y prohibición de ejecutar el legado como servicio
productivo documentados en `EDGE_LEGACY_AUDIT.md`. La copia recuperada está
sanitizada según el scan estático. La rotación/revocación en sistemas reales no
pudo confirmarse y permanece como acción operacional externa obligatoria.

### Fase 10 — Arquitectura Edge ↔ Desktop ↔ ecosistema — IMPLEMENTADO COMO DISEÑO

`HD-002` cerró ownership sin crear un cuarto repo: Edge y Firmware serán
componentes aislados del repositorio coordinador. `HD-003` completó RACI,
secuencias y propuesta de ownership serial, MQTT/API, source of truth, offline y
lifecycle; `DEC-032`–`DEC-035` fueron aceptadas. Topics, payloads y protocolo
exactos se versionarán en fases posteriores.

### Fase 11 — Modernización Edge — IMPLEMENTADO EN SIMULACIÓN / MQTT LOCAL

`HD-004` completó el diseño del runtime reproducible para Jetson: proceso core
owner del serial, cámara aislada, SQLite durable local, configuración segura,
lifecycle, reconexión, health, observabilidad y simuladores. `HD-005`, `HD-006`
y la implementación simulada `HD-007` están cerrados.
`edge/` ya contiene paquete independiente, SQLite durable, codec v1, fakes,
supervisor y coordinadores de sesión/commands/ACK/telemetría/outbox, probados en
simulación. El enlace físico integra owner único, stream, handshake, heartbeat,
routing y reconexión; comandos, SQLite v3/batches/freshness y sync API fake con
ACK parcial conservan idempotencia y ambigüedad. El composition root simulado
tiene lock, supervisores, MessageBus fake y shutdown integral. Failure injection,
backpressure/soak, inversión de ports e ingress Desktop completan **101/101 Edge**.
La instalación DEV Windows aislada/offline fue validada; el adapter HTTPS Sync
v1 existe y está compuesto localmente. Linux/Jetson, serial real y servicios
desplegados siguen pendientes y no forman parte del cierre simulado.
Detalle: `EDGE_IMPLEMENTATION_STATE.md`.

La extensión WB-007 incorpora localmente el adapter MQTT Paho 2.1.0 con
MQTT 3.1.1, mTLS, sesión persistente y ACK manual posterior a persistencia. La
suite por defecto suma **119 tests (116 pass + 3 omitidos)** y el harness
cross-repo opt-in pasa **1/1** contra broker efímero con PKI/ACL de test. Broker
institucional, Linux/Jetson y operación real siguen pendientes.

### Fase 12 — Arduino único — IMPLEMENTADO EN HOST / HARDWARE GATED

`HD-005` auditó de forma read-only el I/O recuperado. `HD-008` implementó en
`firmware/` un core C++17 independiente con HAL para las doce keys, codec/parser,
sesión, commands, telemetría y safety, verificado con fakes, GCC, sanitizers y el
oráculo Python. No contiene pins ni copia PoolKit/GPIO legacy. La composición de
placa, drivers, presupuesto de memoria, wiring, calibración, flash y HIL siguen
**PENDIENTES / HARDWARE GATED**.

### Fase 13 — Protocolo físico definitivo — CONTRATO ACEPTADO / HOST IMPLEMENTADO

`protocol/v1/SPEC.md` define framing/versionado, sessions/capabilities,
command/correlation IDs, ACK accepted/completed, ERROR, timeout, retry,
deduplicación, expiration monotónica, heartbeat, watchdog, failsafe y `all_off`.
Fixtures, referencia y codecs independientes Edge/C++ están probados sin
hardware; el runtime Firmware produce frames que valida el oráculo Python.
`DEC-039`–`DEC-043` están Accepted. Adapter serial real, compilación de placa y
validación física continúan gated.

### Fase 14 — ACK y reported state — COMPLETADA / SIMULATION ONLY

Edge y Firmware están conectados por un harness subprocess determinista que usa
los codecs y bytes reales. Core proyecta completed/error/expiry y STATE
correlacionados sin confundir sent/accepted/completed ni inferir reported state.
La confirmación física real permanece pendiente hasta HIL.

### Fase 15 — Calibración física — PENDIENTE / HARDWARE GATED / DIFERIDA

Calibrar bombas, sensores y nivel; validar wiring, seguridad eléctrica y comportamiento real.

### Fase 16 — Integración Desktop ↔ Edge ↔ Arduino — IMPLEMENTADA EN SIMULACIÓN

`HD-010` retiró HardwareThread/serial/PoolKit/GPIO del flujo Desktop activo,
conservó Automation/dosing sobre Services y añadió gateways fail-closed, ingress
de comandos e ingestión Core idempotente de telemetría. El bridge simulado
preserva UUID hasta Edge/protocolo y cero/missing/UTC/source identity en Core.
Transporte autenticado real, HIL y deployment siguen pendientes/gated.

`HD-011` completó el harness unificado, acotado y sin auto-pull que ejecuta
referencia v1, Edge, firmware host C++, peer cross-runtime y Desktop/Core con
MariaDB temporal. Matriz y evidencia: `CONTRACT_SIMULATION_HARNESS.md`.

### Fase 16A — Base visual Desktop y UX Automation — IMPLEMENTADA

Se adelantó una base visual coherente antes de continuar Web: tema global,
Automation por tarjetas, editor condicional con parámetros técnicos internos y
estados vacíos no modales en Inicio, Historial y Automation. Evidencia y límites
en `DESKTOP_UX_REDESIGN.md`. Este bloque no sustituye UX hardware, Responsive/
HiDPI ni el pulido integral de fases posteriores.

Una iteración de regresión publicada desde `c23950c` corrigió modales que
minimizaban la ventana propietaria, estados vacíos y exportación de Historial,
escalas pH/ORP, layout de Automation, selects/buscador, tarjetas/rangos de
hortalizas y espaciado de modales. No declara completada la validación
Responsive/HiDPI multiplataforma.

## D. Persistencia distribuida

### Fase 17 — Sync / Offline / Outbox — IMPLEMENTADO LOCALMENTE / DEPLOYMENT GATED

Eventos, reintentos, idempotencia, reconexión, deduplicación, resolución de
conflictos y tolerancia offline. `SYNC_OFFLINE_AUDIT.md` inventaría los tres
stores y gaps. El contrato base `WB-002` fue aceptado y publicado; HD-012 ya no
está bloqueado. `SYNC_OFFLINE_DESIGN.md` fija ownership, catálogo de eventos,
receipts, cursor, retry y retención; la implementación comienza por contratos y
stores aislados. No existe endpoint desplegado ni operación productiva todavía.

Primer slice IMPLEMENTADO Y PUBLICADO en `e26eeb2` + `42aea37`:
`protocol/sync/v1` contiene schema, fixtures para los nueve eventos y negativas
canónicas; el validador Python Edge los verifica, incluida la key `ph`.
Segundo slice IMPLEMENTADO Y PUBLICADO en Web `ac28063`: validador PHP estricto,
nueve eventos OpenAPI especializados y el mismo corpus golden. Tercer slice
IMPLEMENTADO Y PUBLICADO en Desktop `6df323e` + `3724aaa`: Core v5 separa batch
idempotente, event log aceptado y receipt terminal, y correlaciona la intención
de dosing con el `command_uuid` físico de Edge sin fabricar una orden central;
fresh/33 integridad/upgrades v2→v5 pasan aislados. Cuarto slice IMPLEMENTADO Y
PUBLICADO en Web `18e37bd`: endpoint batch, idempotencia batch/evento, receipts
parciales y proyecciones atómicas de los nueve eventos sobre Core v5. Quinto
slice IMPLEMENTADO Y PUBLICADO en Web `fc9a3ef`: feed catch-up combinado con los
mismos envelopes MQTT v1, cursor HMAC scoped y binding fail-closed de dispositivo
Core. Sexto slice IMPLEMENTADO Y PUBLICADO en Edge `a37c903`: commands y dosing
recuperados convergen en el mismo inbox MQTT byte-idempotente y el cursor del
feed se conserva en SQLite únicamente después de procesar toda la página.
El transporte HTTPS estricto quedó IMPLEMENTADO Y PUBLICADO en `fb78dce` y
SQLite v4 conserva retry/receipts desde `70383d5`. Séptimo slice IMPLEMENTADO Y
PUBLICADO en `300ff0d`: Edge mapea su outbox a los nueve eventos canónicos,
compone telemetría durable y conserva identidad/orden por secuencia. Aplicación
de receipts parciales y backoff quedó IMPLEMENTADA Y PUBLICADA en `464f7f3`.
La composición HTTPS de upload+catch-up quedó IMPLEMENTADA Y PUBLICADA en
`ec99d8d`. Web `aab53d0` y Edge `84d83cb` añaden el harness aislado contra
Laravel real y SQLite temporal; valida response perdida, retry/restart,
duplicate, conflicto, receipts mixtos y cursor durable. `acdce82` expone los
thresholds de retry y receipts rechazados mediante health/logging seguro. La
matriz HD-012 está completa; seguridad productiva, credenciales e
infraestructura siguen PENDIENTES/GATED y nada acredita una API desplegada.

## E. Backend e infraestructura central

### Fase 18 — API central v1 — IMPLEMENTADO PARCIALMENTE / WB-004 PUBLICADO

Auditar y evolucionar el repo Web/Backend; definir OpenAPI, versionado, autenticación, autorización, roles y contratos para telemetry, crops, sensors, actuators, commands, nutrients, automations, history, alerts y health. Mobile será consumidor principal. No crear cuarto repo por defecto.

El diseño aditivo `/api/v1` fue aceptado y publicado en Web. `WB-003` está
implementado y publicado en `659f5a4` + `d69ba23`: once
rutas de catálogos, ciclos y telemetría con autorización, sitio fail-closed,
UUID/UTC, cursor e idempotencia; Web #5 está cerrada. `WB-004` implementa
commands `pending`, intención durable de dosing y CRUD Automation con ETag
fuerte sobre Core v4; está publicado y Web #6 quedó cerrado con evidencia. Los
schemas específicos de eventos sync permanecen bajo ownership de HD-012.

La autenticación humana aceptada quedó implementada y publicada en Web
`9ab7ee3`–`2160cd1`: token de 15 minutos, refresh rotatorio de 30 días, logout,
`me`, revocación de familias y rate limit. Mobile MB-002 verifica su consumo.
Migration en un entorno real, credenciales y deployment siguen pendientes.

WB-007 está **COMPLETADO LOCALMENTE / DEPLOYMENT GATED**. Define
MQTT 3.1.1/TLS solo para intents backend→Edge, con topics
versionados por sitio/dispositivo, QoS 1 no-retained, Core outbox, expiry,
dedupe, ACL y observabilidad; HD-012 conserva receipts/evidencia durable por
HTTPS. Schemas, golden fixtures, validadores independientes,
outbox/worker/publisher Web e inbox/consumer/subscriber Edge ya están
implementados localmente. Ambos adapters exigen mTLS, MQTT 3.1.1 y QoS 1
no-retained; el harness efímero valida juntos publisher Web, broker con ACL,
subscriber Edge y SQLite, incluidas redelivery y negativas. No existe broker
desplegado, credencial real ni autorización para reemplazar legacy.

### Fase 19 — Servidor universidad — DESIGN PUBLICADO / DEPLOYMENT GATED

Web, API, MariaDB central, MQTT broker, reverse proxy, TLS, firewall, backups, logs, DNS, deployment y recuperación. MariaDB no se expone públicamente.

`WB-005` está diseñado, probado y publicado en Web `97f1786`; Web #4 está
cerrada. Separa redes y
roles de proceso, mantiene DB privada, exige HTTPS/MQTTS, mínimo privilegio,
secretos externos, backups con restore drill, observabilidad y promoción por
artefacto inmutable. Runtime, servidor, DNS,
certificados, RPO/RTO, manifests y deployment permanecen **PENDIENTES/GATED**.

## F. Clientes

### Fase 20 — Integración/migración Web — WB-006 IMPLEMENTADO Y PUBLICADO

Migrar contratos legacy a DB/API modernos, seguridad, estado real de comandos, automatizaciones, alertas y cámara.

WB-006 tiene auditoría/diseño y los slices Dashboard, Comparación,
Notificaciones e Historial/PDF publicados hasta `8b57ba4`. Landing y Gestión de
hortalizas están implementados y publicados en `c3d763e` +
`9f28504`: usan catálogo/rangos Core, `crop_key`, autorización administrativa y
una transición idempotente/atómica del ciclo activo. SCADA de lectura está
implementado y publicado en `8e12a19` + `95d80d2`: muestra
desired/reported/availability por separado. Sus mutaciones Core están publicadas
en `45480fa` + `153bb06`: registran commands y dosing `pending` por
UUID/keys, sin MQTT, calibración ni ACK inventado. El siguiente corte audita la
frontera de retiro; rutas/procedures consumidos por Mobile no se eliminan sin
migración y evidencia de cero uso. El rollback legacy sigue explícito.

La reauditoría final migró también el cultivo del encabezado de Gestión de
usuarios (`8c76f22`) y dejó el manifiesto de retiro en `1df6039`. WB-006 cumple
su criterio con adapters temporales explícitos; eliminar legacy queda
diferido hasta migrar Mobile y comprobar consumidores.

### Fase 21 — Integración/migración Mobile — CORTE IMPLEMENTABLE COMPLETADO / DEPENDENCIAS PENDIENTES

Consumir API central segura, eliminar contratos directos con infraestructura, manejar permisos, estado, automatizaciones, alertas e historial.

MB-001 quedó implementado, verificado y publicado en Mobile
`9e4eef9`–`f4bb635`: configuración por entorno con placeholders inertes, MQTT
legacy deshabilitado por defecto/off en release, inventario completo y CI JDK
17/SDK 36 con 10/10 unit tests, lint y assemble. Mobile #2 está cerrado. La
dependencia Web de MB-002 está publicada en `9ab7ee3`–`2160cd1`. Mobile
`86b7762`–`2e6cb0c` implementa y publica migration Room 3→4 sin password,
Keystore AES-GCM, refresh/logout/expiry/revocación, backup seguro y 19 pruebas
nuevas. Los 29 tests totales, lint y assemble pasan en CI `35036523635`; Mobile
#3 está cerrado. MB-003 está implementado, verificado y publicado en
`b59726b`–`0b7f10c`: cliente de dominio `/api/v1`, DTOs/envelopes estrictos,
Bearer/site scoping, Problem Details, UUID/UTC/cursor opaco y cuatro pantallas
sobre keys canónicas, sin singleton/rutas/IDs legacy. El source tree suma 40
tests; CI `35060435836` pasa `testDebugUnitTest`, `lintDebug` y `assembleDebug`,
y Mobile #4 está cerrada. MB-004 está implementado, verificado y publicado en
`2f8907f`–`92c9862`: commands/dosing pasan por API, la UI separa intención,
lifecycle, disponibilidad y reported state, y se retiraron MQTT/HiveMQ/config.
CI `35081160677` pasa tests/lint/assemble y Mobile #5 está cerrada. MB-005 está
implementado, verificado y publicado en `64d5566`–`1a1c594`: elimina fallbacks
de duración, unidades y rangos, modela cero/missing/freshness y presenta UTC en
zona local. CI `35131675188` pasa test/lint/assemble y Mobile #6 está cerrada.
MB-006 está implementado, verificado y publicado en `b6e5be7`–`6700725`: cache GET
network-first persistente y scoped por usuario/sitio, freshness/max-age, retry
cancelable, invalidación, restore offline read-only y estados live/cache/stale
visibles. Las mutaciones físicas no usan cache ni cola offline. Hay 55 tests en
source; CI `35138093458` pasa test/lint/assemble y Mobile #7 está cerrada.
MB-007 separó Automation, historial y señales
availability/freshness de las alertas durables producidas por HD-016. Mobile
`95f4e1a`–`16fbf50` publica/verifica el cliente Automation versionado; CI
`35811253177` queda verde. La base UI `4143d75`–`e61abdc` está publicada y CI
`35813115448` pasa 62 tests, lint y assemble. `47fd766` completa
edición versionada e historial de ejecuciones; `907af45` retira eventos y
notificaciones demo, consume commands/ejecuciones autorizados y explicita el
bloqueo histórico de alertas. El checkpoint `4bf12e6` cierra esa base y CI
`35814618710` pasa los 66 tests, lint y assemble. HD-016 añade en
`378818d` listado/filters/cache de alertas y ACK humano solo online; `0c8f450`
actualiza continuidad. El source suma 73 tests y el manifiesto compartido pasa
de 24 a 26 operaciones. CI `36112739068` valida test/lint/assemble y Mobile #8
está cerrada.

## G. Distribución Desktop

### Fase 22 — Desktop Linux instalable — COMPLETADO / VERIFICADO / PUBLICADO

Paquete normal para Ubuntu/Jetson con icono, entrada de menú, `.desktop`, launcher, dependencias, configuración, logs, actualización y desinstalación. El usuario no debe ejecutar Python ni activar un venv manualmente. Evaluar `.deb`/AppImage solo tras validar PyQt, OpenCV y Jetson.

`3bbc5c3` selecciona `.deb` por arquitectura, instala aplicación/dependencias
privadas bajo `/usr/lib`, launcher y desktop entry globales, y configuración y
logs XDG por usuario. Incluye perfiles `amd64` Desktop y `arm64` Jetson, pruebas
install→upgrade→remove y smoke Qt/segunda instancia. `86b9da4` hace determinista
el aislamiento HOME/XDG del lifecycle. CI `35835803417` valida y publica ambos
artefactos nativos; Desktop #25 y Epic #35 están cerrados. ARM64 no sustituye
validación de JetPack, cámara o hardware real.

## H. Ecosistema operacional

### Fase 23 — Integración completa del ecosistema — COMPLETADA / VERIFICADA / PUBLICADA

Desktop, Web, Mobile, servidor, Edge y Arduino sobre contratos compatibles.
La dependencia histórica HD-027 → MB-009 es circular porque MB-009 depende de
MB-007/MB-008 y estas requieren fases 24–28 posteriores. Antes de implementar,
la auditoría debe separar el spine integrable actual de capacidades futuras sin
rebajar sus criterios ni fabricar datos/ACK.

`DEC-068` resuelve el ciclo: HD-027 depende de HD-012, WB-006 y MB-006; MB-009
consume la evidencia del spine durante el hardening posterior. El diseño y la
matriz verificable están en `ECOSYSTEM_INTEGRATION_DESIGN.md`.

Slices A–D están publicados. CI unificada `35916704220` verifica Desktop
`0ca56c9`, Web `6f986b8` y Mobile `0fa9ccd` en seis pasos: contratos canónicos,
Sync HTTPS, MQTT mTLS/ACL, simulación Desktop/Edge/Firmware/Core, 83 tests Web y
Mobile test/lint/assemble. El artifact de evidencia v1 registra
`outcome=passed`. Desktop #32 está cerrado; deployment, infraestructura y HIL
permanecen fuera del alcance y bajo sus gates.

### Fase 24 — UX hardware — COMPLETADO / VERIFICADO / PUBLICADO

Health, online/offline, stale/freshness, estado de comandos/dispositivos y errores comprensibles.

HD-014 (`18cceec`) materializa un modelo de presentación independiente de PyQt/DB/serial,
banners y estados por tarjeta en Actuadores/Sensores/Inicio, separación de
desired/reported/lifecycle, timeout no terminal y autorización fail-closed.
Pasan 126/126 pruebas Desktop, `pip check` y compilación. La continuidad está
publicada en `01019aa`; CI `35944146180` pasa amd64/arm64 y Desktop #19 está
cerrada.

### Fase 25 — Historial, auditoría y observabilidad — COMPLETADO / VERIFICADO / PUBLICADO

Logging estructurado, correlation IDs, histories, health, conectividad, rotación y trazabilidad.

HD-015 reutiliza IDs de dominio en vez de crear correlaciones paralelas.
Desktop registra command/telemetry/Automation en texto o JSON redactado; Edge
deriva health y métricas de estado durable y ofrece trazas locales acotadas sin
payload; Web registra request lifecycle API v1 y publish/retry/reject MQTT. El
diseño, matriz y runbook viven en `OBSERVABILITY_DESIGN.md` y
`OBSERVABILITY_RUNBOOK.md`. Desktop/Edge `60e545d` y Web `4c2e5bc` están
publicados y verificados. El lock del paquete Linux quedó endurecido hasta
`2445a75`; CI `36077207934` pasa amd64/arm64 y Desktop #20 está cerrada.

### Fase 26 — Alertas/notificaciones — COMPLETADA / VERIFICADA / PUBLICADA

Fuera de rango, stale, Edge/Arduino offline, timeouts, fallas Automation/dosing y nivel crítico.

Core v6 (`0adcd2b`) agrega alertas, eventos, ACK humano e intentos de
notificación; `6625d55` implementa política/dedupe/cooldown/recuperación y
`b0545ab` integra productor y UI Desktop. `7ec4818` preserva namespaces de actor
Core/API. Web `ac90b2b` expone listado/ACK y `285aca9` congela las 26 operaciones
Mobile. Mobile `378818d` consume el dominio durable con cache GET y ACK online.
Core 39/39, Desktop 145/145 y Web focal 7/7 pasan. CI Desktop `36112737787`
valida paquetes/runtime amd64 y arm64; CI Mobile `36112739068` valida los 73
tests del source, lint y assemble. Desktop #21 y Mobile #8 están cerradas.

### Fase 27 — Seguridad integral — IMPLEMENTADO / VERIFICADO / PUBLICADO

Hardening formal de API, MQTT, dispositivos, DB, cámara, dependencias, permisos, auditoría y backups. La seguridad también es transversal desde fases anteriores.

La auditoría y el threat model están documentados en
`SECURITY_THREAT_MODEL.md`. `DEC-073` resolvió el HARD GATE: API legacy y
Chatify API quedan default-off con rollback explícito; API v1 y Chatify Web
permanecen activos.

Los controles compatibles están publicados en Desktop `8c78b60`–`29d5421`,
Web `56e40c0`–`0a36aa3` y Mobile `3f64c67`: fronteras/rate limits Web, guard
productivo y headers; bloqueo cleartext Mobile; permisos POSIX Edge, throttling
Desktop, CI/audits/SHA pins/Dependabot y runbook `SECURITY_OPERATIONS.md`.
`SEC-001`/`SEC-002` están mitigados. CI Web `36226234286`, Mobile
`36226234133`, Linux `36226228937` y ecosistema `36226692936` están verdes.
Infraestructura, restore drill y revocación reales siguen **DEPLOYMENT GATED**.

### Fase 28 — Cámara/streaming endurecido — IMPLEMENTADO / VERIFICADO / PUBLICADO

`DEC-074` acepta WebRTC cifrado con WHIP/WHEP y relay/SFU/TURN universitario,
sesiones efímeras, Edge saliente, sin grabación y acceso inicial
Admin/Operator. Existen contrato v1, proceso Edge aislado con
lifecycle/backpressure y demand adapter HTTPS, broker/API/SCADA Web y consumer
Mobile con cleanup y transporte fail-closed. Desktop dejó de poseer la cámara
física y presenta un estado remoto explícito. Está publicado en Desktop/Edge
`3f57e60`–`55e6a10`, Web `3af4c52`–`1f38eee` y Mobile
`a301406`–`698dda9`. CI Web `36290575986`, Mobile `36290989457`, Linux
`36290572707` y ecosistema `36290572717` están verdes; Desktop #23, Web #9 y
Mobile #9 están cerradas. Captura, encoder/publicador WHIP, relay, Jetson, PKI,
capacidad y deployment reales continúan **PENDIENTES / GATED** y no se reportan
como validados.

## I. Smart Rules deterministas

### Fase 29 — Smart Rules / Rule Engine — IMPLEMENTADO / VERIFICADO / PUBLICADO

Reglas verificables como `temperatura > umbral → ventilador ON`, con hysteresis, debounce, cooldown, prioridad, conflictos y safety. **No es Machine Learning.** Requiere Edge/Arduino, reported state y observabilidad estables.

La unidad ejecutable es Desktop #24 (`HD-019`) coordinada por Epic #37
(`HD-E05`). Auditoría y diseño están cerrados en `SMART_RULES_DESIGN.md`;
`DEC-075`/`DEC-076` fijan alcance y precedencia. Core v7, migration, integridad,
Repository y Service están implementados y verificados. Edge SQLite v5, runner
headless y pull HTTPS transaccional están implementados en `bd28534`/`da9bddf`
con 183 tests. Web `be7e19b` publica el snapshot scoped/revisionado y Desktop
`42d45f8` aporta la UX administrativa. Desktop 166/166 + 42/42 SQL y Web
205/205 + build pasan. El checkpoint `8496ac7` y el fix de harness `9c3db2a`
están publicados. CI Web `36348998650`, Linux amd64/arm64 `36348998846` e
integración transversal `36349505082` están verdes; Desktop #24 y Epic #37
están cerradas. No existe validación física ni deployment.

## J. Calidad de producto

### Fase 30 — Responsive / HiDPI — COMPLETADA EN ALCANCE OPERATIVO

La matriz original propuso 1366×768–4K. DEC-079 acepta 1080p 100/125 % y
2K 125/150 % de uso, con revisión Windows/Linux reportada. 1366/4K físicos
quedan fuera de esta entrega; no se afirma HIL/JetPack ni soporte físico de
perfiles excluidos.
La base visual adelantada de Fase 16A no constituye esta validación
multiplataforma. La unidad ejecutable es Desktop #26 (`HD-021`); debe producir
una matriz reproducible y distinguir evidencia automatizada/offscreen de
validación visual real en Windows, Linux y Jetson.

El baseline software publicado `880d745` ya habilita HiDPI antes de `QApplication`,
acota formularios sin scroll, refluye Inicio y añade evidencia automatizada para
los cuatro perfiles. Pasa 170/170 Python y 42/42 SQL. La CI Linux
`36376725105` es verde en amd64/arm64 y publicó la matriz offscreen. Permanece
**PENDIENTE** la matriz gráfica real Windows/Linux/Jetson; un runner arm64 no
sustituye una Jetson con monitor. Ver `RESPONSIVE_HIDPI_VALIDATION.md`.

El usuario entregó el 2026-10-10 un reporte y 43 capturas de 1080p 100/125 % y
2K 125/150 %. `89bdb2d` implementa las correcciones: scroll por página,
Inicio reorganizado, sidebar según fuentes, notificaciones comprensibles,
accesibilidad local y regresiones de modales/login/Historial/Automation.
Pasa 178/178 Python y 42/42 SQL; ver `DESKTOP_VISUAL_REVIEW_20261010.md`.
**DETENIDO PARA REVISIÓN GENERAL**, sin push ni cierre de Desktop #26; no
avanzar a la siguiente fase hasta aceptación/evidencia.

La segunda revisión `0f9c026` atiende 13 regresiones nuevas, ambos roles,
presentación de cámara fullscreen y capacidad de respuesta con lecturas fuera
de UI; 185/185 Python y 21/21 focales Linux. El benchmark sintético no valida
latencia de DB/Jetson real. Se mantiene la pausa para revisión del usuario;
detalle en `DESKTOP_VISUAL_FOLLOWUP.md`.

La tercera revisión `e92020e` responde a nueve capturas: gráficas a la izquierda,
cámara/gauges individuales a la derecha, textos sin gradientes heredados,
hortalizas sin dobles fondos y utilidades fuera de navegación. **188/188 Python**
y **23/23 focales Linux**; ambos roles. Ver `DESKTOP_VISUAL_ROUND3.md`.
Se conserva la pausa para aceptación, sin push ni cierre de HD-021.

`22bc594` amplía la cámara al ancho completo de su columna, gauges a 132 px
mínimos y sensores a 160 px mínimos; **23/23 focales Windows** y ocho renders
de Inicio (ambos roles). Mantener revisión del usuario; no implica nueva
ejecución Linux/DB ni cierre de fase.

### Fase 31 — Pulido técnico — ACTUAL / AUDITORÍA PENDIENTE

Checkpoint2026-11-07: respuestas remotas inválidas aisladas con retry idempotente,
cache/pending conservados y diagnóstico recuperable.887 Edge/plataforma PASS;
solicitud local/StoreError/bugs siguen críticos. Siguiente retención30d segura:
auditar dependencias/confirmación original, sin borrar pendientes ni pruebas
causales activas. Cámara/HIL/dosing/aceptación/A19–A21 siguen pendientes; #27 OPEN.


Checkpoint2026-11-07: fallo permanente API/MQTT no termina núcleo local;
Sync/feeds preservan pendientes y health degraded_remote conserva readiness
local.877 Edge/plataforma PASS sin ampliar timeout/tareas/esquema. Siguiente
clasificación de ProtocolViolation remoto/local; retención30d confirmados sin
purgar pendientes/cámara/HIL/dosing/aceptación siguen pendientes. #27 OPEN.


Checkpoint2026-11-07: feed/tick compuestos LOCALMENTE en ciclos existentes,869 Edge
por plataforma PASS. Misma cantidad de tareas, copia recibida al final, calendar
admitido con API caída y restart sin COMMAND repetido. No HIL/serial real ni
ACK ficticio. Siguiente aislamiento de fallo remoto permanente y continuidad
antes de aceptar A17; #27 sigue OPEN. Ver DESKTOP_CALENDAR_RUNTIME_COMPOSITION.md.


Checkpoint2026-11-06: historial policy del runner preparado en Sync existente.
Proveedor Web8e1dc41 publicado/CI SUCCESS; productor local856 Edge por plataforma
PASS, sin schema/worker/DB nuevos. Espera causal antes de LIMIT, recuperación
indexada y metadata sin replay/ACK físico. Siguiente composición de feed/tick
al worker existente, después de CI del consumidor. Retención30d confirmados,
cámara/HIL/acciones restantes y aceptación pendientes; A19–A21 tras Desktop.
Ver DESKTOP_CALENDAR_POLICY_SYNC_DESIGN.md y CURRENT_STATE para estado exacto.


Política de cuentas B aceptada DEC-089: Web abf4922 publicado protege bajas
lógicas/último admin concurrente y aprobación con membresía atómica explícita.
Web df73bfc publicado/CI39722815597 verde ambos: perfil/password propios,
detector wait Linux/npm audit corregidos. Web fc619d7 publicado añade lista/
consulta/alta administrativa por sitio con grant atómico y dedupe mínimo sin
fingerprint de password;374 Laravel,8 MariaDB Windows/Linux y96 Desktop PASS.
CI propia39726180266 verde ambos intento1 (374 Laravel/8 MariaDB/20 frontend).
4786844 publicado añade edición/estado/baja lógica/reset de OTRAS cuentas con ETag,
servicios/reglas compartidas, grant/revocación atómicos y último admin protegido.
402 Laravel/10 MariaDB Windows/Linux/96 Desktop PASS; sin nuevo schema/roles/
reset propio; CI propia39727051115 SUCCESS ambos intento1. Consumidor342c93c
publicado con5d500de prepara nueve operaciones de cuentas/perfil sobre misma sesión, scope fijo
propio sin WRITE administrativo al operador, secretos fuera de DTO/persistencia
y versiones/rechazo/incertidumbre sin replay.33 nuevas+guarda CI,670 regresiones
Windows/Linux PASS. CI propia39747876073 FAILURE ambos solo cuota uploader,
pruebas/runtime ejecutados PASS; sin verde integral/borrados/reruns.
4ae3648 publicado con12a2ad3 prepara owner/controller reutilizando BackgroundCall, intento
single-use y READ automático tras WRITE/conflicto, sin retries ni secretos en
DTO/persistencia.37 nuevas+guarda CI;708 regresiones Windows/Linux PASS.
CI39854211919 FAILURE ambos solo cuota uploader; suites/runtime ejecutados PASS,
sin verde integral.16b78f6 publicado condd476fa conecta formulario Mi cuenta EXISTENTE por
inyección opcional al mismo owner, GET/PATCH versionado y refresco automático;
poll visible preserva borrador/versión, legacy name y apariencia local.
24 nuevas+guarda CI;847 regresiones y24 finales Windows/Linux PASS sin skips.
CI39857630592 FAILURE ambos solo cuota uploader; suites/runtime ejecutados PASS,
sin verde integral.8d7b592 publicado con918a46d conecta lista/alta/edición/baja/reset Usuarios
por inyección al mismo owner/sesión, formularios existentes, filtros/cursor/UUID,
páginas50, refresh automático y sin replay. Reset de OTRA cuenta separado de
PATCH; no permisos extra al operador ni hash/password persistido.
35 nuevas+guarda CI;881 regresiones y70 finales Windows/Linux PASS sin skips.
CI39867051872 sobre918a46d FAILURE ambos solo cuota uploader; suites/runtime
ejecutados PASS, sin verde integral. e020d77 publicado con8a9543b/4265613 completa UI password propio
en Mi cuenta con actual+nueva/confirmación, mismo owner/sesión y PUT/ETag;
confirmado/incierto pide login normal,422 conserva sesión/borrador, sin replay
ni PATCH implícito/reset admin propio.17 nuevas;902 regresiones y195 finales
Windows/Linux PASS sin skips; render Linux120% inspeccionado.
CI39923970396 propia de4265613 FAILURE ambos solo uploader/cuota, pruebas y
runtime ejecutados PASS. Auditoría Main2026-10-23 encontró Historial/PDF solo
DB directa; e1504da prepara puerto API opcional en vista/exportador existentes,
sin Main. Cámara sin owner humano común; no activar root incompleto.
Gate funcional resuelto2026-10-23 por DEC-090: cerrar sesión/ventana B no apaga
el cultivo; desconecta identidad/vídeo y espera trabajo iniciado. Apagado seguro
explícito autorizado y autonomía Edge siguen pendientes. Core legacy sin cambiar.
Historial/PDF opcional probado1203+179 Windows/Linux PASS; falta alinear mapa
vacío de feed/schema Web, cámara compartida y composición Main/espera. Coste
O(N), no prueba de carga de producción; DESKTOP_API_HISTORY.md. DEC-088 sigue
obligatoria. Detalle CTRL-01 §7. No nuevo login/backend ni adopción Core.
No cierra B/#27 ni sustituye offline obligatorio.
Actualización del corte: push autorizado hasta2e91119/d45ebbc cumplido.
3132ded previene QWidget parcial y retira owners en tests;56 focales ambos/
1981 principal Linux PASS. Runtime paquete39971990580 PASS ambos, sin repetir
segfault Qt ARM del corte anterior; run FAILURE solo cuota, no verde integral.
DEC-090 incluye fuente de cámara independiente y viewers Web/Mobile aun sin
Desktop. Web d45ebbc publicado corrige logout global accidental por familia auth,
con migration aditiva no aplicada realmente;411 Laravel/12 MariaDB ambos PASS.
Edge14 pruebas cámara sintéticas PASS; fuente/WHIP/servicio real pendientes.
Webde771ea/Mobile196229b publicados alinean mapa vacío/parser sin relajar ingestión;
415 Laravel por plataforma/85 Mobile+lint/build PASS. Web39972003927 verde.
Spine39971990571 falla4 contratos por pin
Web antiguo, alineado localmente con guard;169 Windows/163 Linux focales PASS.
Push posterior b37e404/de771ea/196229b cumplido: Web/Mobile CI verdes y paso
funcional spine39988987270 PASS; fallo solo cuota uploader. a8e1475 LOCAL prepara
cámara con la misma sesión humana, stop/expiry sin logout y owner/espera de media
fuera de Qt. Summary acepta puerto opcional;345+125 Windows/Linux PASS sin skips.
Actualización posterior2026-10-23: cámara/Home publicados y runtime/tests de
su CI40019922356 PASS ambos; fallo solo uploader/cuota, no verde integral.
Main API ya selecciona composición común con configuración API explícita,
login/CA worker y salida coordinada sin seis OFF/captura Edge. Sin configuración
compartida sigue entrada legacy, no es fallback ante una caída API. Cierre espera
trabajo iniciado, descarta runnables no reclamados y conserva PDF/media/modales;
no otro runtime. Wiring8cc27c2 publicado con5085ea2: CI40024818286 ejecución
ambos PASS, fallo solo cuota. cc29cd4 publicado conecta recuperación Web y prueba7
casos con HTTPS/Laravel/Core v7 temporales;85 finales Windows/Linux y38 Laravel
PASS. Su CI propia40037547116 sobre0e48062 pasa ejecución2136/2083 enumerados
y falla solo cuota uploader. Faltan operación real y DEC-088;
ver DESKTOP_API_MAIN.md. No cierre de #27 ni
evidencia física por estos tests; CURRENT_STATE registra el corte.

Ampliación aceptada2026-10-21 (DEC-088), **obligatoria antes de cerrar #27**:
operación local Jetson sin servidor de sensores/actuadores/cámara y usuario
maestro de recuperación limitado, incluido reinicio offline; autonomía
reglas/horarios Edge y sync durable sin replay. Implementación/aceptación aún
pendientes. Alcance en DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md y A13–A18; no
trasladarlo a una issue posterior ni activar hardware por este registro.
2026-10-23: canal IPC aceptado DEC-091, diseño7e9337f y774f3e0 publicados.774f3e0
prepara proyección pura con24 pruebas nuevas;208 enumerados/204 PASS/4 skips
Windows/Linux. Sin listener/UI/WRITE ni cambio SQL; completar identidad/edad de
STATE persistido, recuperación y canal autenticado antes de declarar pantalla
offline disponible. Detalle en DESKTOP_LOCAL_OFFLINE_DESIGN.md.
c4ce197 publicado completa metadatos/edad de STATE con SQLite v6 aditivo y cache
monotónica.479f2a1 corrige clasificación de handshake incompleto antes de
validar capabilities.227 enumerados/223 PASS/4 skips Windows/Linux y harness
Sync v1 real1/1 PASS. No listener/UI offline ni deployment; perfil de
recuperación/canal autenticado siguen pendientes. DEC-092 Accepted concreta
perfil/recursos;72d6ee2 publicado añade probe opt-in, no
autenticación.233 enumerados/229 PASS/4 skips Windows/Linux. Perfil y pruebas
en DESKTOP_LOCAL_RECOVERY_PROFILE.md; no nueva issue ni permisos activos.
8b83755 publicado implementa credencial, sesiones/intentos y SQLite v7 aditivo;
263 enumerados/259 PASS/4 skips Windows/Linux; scrypt real+store temporal PASS.
Sin composition/IPC/UI offline ni provisión real. Siguiente slice: canal
autenticado solo lectura, no control físico ni cierre de #27.
95aeecf publicado implementa ese adapter/fuente con validación peer Linux y contrato
acotado;290 enumerados:286 PASS/4 skips Linux root,268 PASS/22 skips Windows.
Sin arranque/provisión. Cliente publicadoe116de8 valida también servidor antes
de transmitir contraseña;19 focales PASS Windows/Linux y Edge295 enumerados:
291 PASS/4 skips Linux root,268 PASS/27 skips Windows.74f0d0b publicado conecta
entrada/formulario explícito y lecturas automáticas con worker existente, sin
depender de Actualizar.143 regresiones:142 PASS/1 skip Windows,143 PASS Linux,
incluido Qt→IPC real→Edge/store temporal. e8fa1e5 PUBLICADO completa composición de
arranque Edge opt-in en mismo owner/store/link; sin cuenta crea solo health
UNPROVISIONED, no listener. Endpoint fallido no detiene cultivo; cleanup drena
hash/canales antes de DB/lock. Edge313:281 PASS/32 skips Windows,309 PASS/4 skips
Linux root; cliente/UI/fronteras34:33 PASS/1 skip Windows,34 PASS Linux.
CI de9f7c28e pasa verificaciones nativas/ecosystem, uploader/cuota bloqueado.
93f959b PUBLICADO prepara provisión interna con worker compartido, generación y
auditoría atómicas;17 nuevas y Edge330 enumerados Windows/Linux PASS con skips
previstos, scrypt real temporal PASS ambos.097d9a2 PUBLICADO completa canal/CLI
root-only/TTY/IPC separado, autoridad sudo DEC-093; un owner/store/worker.
Edge353 enumerados Windows/Linux con skips previstos, focal no-root36 y CLI
real/scrypt temporal PASS. CI40079357703 decc7eda1 pasa ejecución ecosystem y
falla solo uploader/cuota. Próximo slice: auditar intención local/registro central
aditivo antes de resultados Sync y antes de exponer WRITE, sin repetir ejecución.
Sin cuentas/directorios reales, deployment/WRITE/cámara implícitos.
Ver DESKTOP_LOCAL_READ_IPC.md y DESKTOP_LOCAL_PROVISIONING.md.
Actualización2026-10-24: auditoría/fix publicados; Web CI verde y ecosystem
funcional PASS con cuota uploader bloqueada. Contrato puro de registro local
Web591f9f9/Desktop5527208 preparado LOCAL, no endpoint/persistencia/WRITE.
DEC-094/DESKTOP_LOCAL_COMMAND_CONTRACT.md: siguen schema aditivo fresh+upgrade
temporal y exclusión de despacho antes de productor/consumidor; no otro backend.
No otra issue ni cierre de #27.

Checkpoint final: `f61704e` completa Preferencias; `76f3302` corrige fuente
grande. 200/200 Python
y 31/31 focales Windows/Linux. DEC-078 define cuenta propia; DEC-079 ajusta la
aceptación a 1080p/2K de uso, excluyendo 1366/4K físicos por decisión del usuario.
Su confirmación Linux queda como reporte, no captura/JetPack inventados.
Publicación y CI `38085836723` confirmadas SUCCESS amd64/arm64; 43/43 UI
contra paquete instalado. Desktop #26 CLOSED / COMPLETED con las excepciones
registradas. La siguiente unidad HD-022 / Desktop #27 comienza por inventario
de deuda, no por deployment ni hardware.

Consistencia, rendimiento, accesibilidad, manejo de errores y deuda residual.

Inicio HD-022: correcciones visuales aceptadas publicadas en `0dc2fd1`, CI
`38088172455` verde. `RELEASE_DEBT_INVENTORY.md` registra deuda inicial por
frontera/criterio, no una auditoría completa ni release listo. Primer slice
local `a01b578` oculta diagnósticos crudos de gestión de usuarios: 207/207 Python
en DB temporal. CAM-01 fue aceptado por el usuario en DEC-080: sesión humana API
separada solo para cámara, login Core sin cambios. Adapter/lifecycle publicado
hasta `d697c7d`; CI `38099983599` amd64 SUCCESS, ARM64 falla por intérprete Qt.
UI + WHEP recvonly aiortc ya publicados hasta `dda4fd1`, 275/275 Python locales
y CI Linux `38104538905` SUCCESS amd64/ARM64, con codecs sintéticos en ambos.
La transversal `38104538873` detectó pins Web/Mobile anteriores a cámara; fix
`a87724a` y checkpoint `b1242db` publicados con autorización, repetición
`38105257873` SUCCESS. Ver `DESKTOP_CAMERA_RECEIVER.md`.
CAM-03 Web `4f24b43` publicado y verificado localmente: origen media/cleanup
confinado, CSP SCADA, límites/TTL y lifecycle; 223 Laravel (2440 assertions),
13 Node y verificador/build PASS. CI `38106924831` backend SUCCESS pero frontend
audit FAILURE; SEC-WEB-01 documenta cadena vulnerable Tailwind 3. Web `20f6f97`
publicado aplica solo parches compatibles y mantiene build/assets/13 Node; audit
sigue bloqueado, no autoriza Tailwind 4 incidental ni desactivar el gate.
Mobile `7edf927` publicado con CSP preservada: CI `38107521544` SUCCESS
Node/JVM/lint/APK, incluidos tests nuevos; host sigue sin JDK/SDK. DEC-081 fue
aceptada; Web `c5c7b8d` publicado implementa Tailwind 4 + compatibilidad UI:
audit 0, 223 Laravel, 20 Node, verificador/build y 40 pares UI sintéticos verdes.
CI propietaria `38115890458` backend/frontend SUCCESS confirma audits, build,
223 Laravel y 20 Node; no es acceptance física. Ver Web/docs/FRONTEND_TAILWIND4_IMPLEMENTATION.md.
Después de ese verde se prepararon pins inmutables Web `c5c7b8d`/Mobile `7edf927`
y una regresión que compara sus manifests desde Git, 6/6 tests + mirrors PASS.
Workflow publicado en `1fa25e6` y checkpoint Web `248985d` con autorización;
spine `38116391101` SUCCESS y artifact confirma las tres refs/seis fronteras.
Desktop 277 (2 skips de codecs), Web focal 84/1617 assertions, Edge 183 (4 skips),
Firmware peer 2 y Android Node/JVM/lint/APK verdes; no hardware ni cierre #27.
ERR-02 `6def269` implementado y publicado: logs acotados de cultivos/rangos y
Historial, límites/tooltips inválidos eliminados, error frente a vacío, retry y
PDF bloqueado tras fallo de gráfica. Diez regresiones; 44/44 focales Windows y
Linux, 287/287 Python con MariaDB temporal y cleanup. CI Linux añade tests en
ambos runners. Seguimiento `626cdbb`: lectura strict opt-in/error seguro en
adapters reales y conexión/UTC, sin cambiar default legacy; 14 regresiones,
41 focales Windows/54 Linux y 291/291 Python finales con DB temporal/cleanup.
Publicación autorizada con `8640143` cumplida: Linux `38118120722` SUCCESS
amd64/ARM64, 106/56 UI/API ejecutadas (1 skip OpenAPI en cada runner), 27
media/controller por arquitectura y runtime/artifacts. Web `04ea933` publicado,
CI `38118123216` backend/frontend SUCCESS; no cambia su código ni Mobile.
Seguimiento `e56dae9` trata las gráficas iniciales: errores de lectura,
conversión, construcción/draw distinguidos de empty, mensaje público fijo y
figures sin manager global pyplot. **8 regresiones nuevas (22 en módulo), 49
focales Windows/62 Linux y 299/299 Python** con MariaDB temporal y cleanup.
Publicado con `88874c7`; CI `38119646178` SUCCESS amd64/ARM64, 114/64 UI/API
ejecutadas (1 skip OpenAPI por runner) + 27 media/controller por arquitectura.
Slice siguiente `614b6a6`: catálogos/info sensores, lectura Hortalizas/
selector y cambio de cultivo confirmado, sin selección optimista ni retry/
rollback fingido. **13 regresiones nuevas (35 en módulo), 62 focales Windows,
75 Linux y 312/312 Python** con MariaDB temporal/cleanup. Publicado con
`88a2533`: CI `38121107833` SUCCESS ambos jobs, 127/77 UI/API (1 skip OpenAPI
por runner), 35 regresiones y 27 media/controller por arquitectura. No HIL.
ERR-03 `411918b` trata login/recuperación/registro con allowlists/logs
acotados, sin cambiar policies ni afirmar rollback/retry de escritura incierta.
**16 regresiones nuevas, 71 focales Windows/80 Linux, 328/328 Python** con
MariaDB temporal/cleanup. Publicado con `12c45ea`, CI `38170104376` SUCCESS
amd64/ARM64: 148/98 UI/API (1 skip OpenAPI por runner), 16 tests identidad/auth,
27 media/controller por arquitectura; no certifica recuperación/entrypoint/HIL.
Ver `DESKTOP_IDENTITY_ERROR_BOUNDARY.md`.
Control/dosificación `f261f39`: Actuadores catálogo/info/status y contexto
nutriente sin diagnóstico crudo/datos antiguos; mutation/tracking preserva
accepted/UUID sin retry/ACK/rollback fingido. Services mantienen flujo/estados,
tracking_error fijo y logs/persistencia de error acotados. Bug de propietario
modal corregido: padre Qt separado de gateway/ID app, capacidad administrativa
conservada, ruta real de ambos roles probada. **22 nuevas regresiones, 99 focales
Windows/121 Linux, 350/350 Python** con DB temporal/cleanup. Publicado con
`769080b`: CI `38172760558` intento 2 SUCCESS, amd64 176/ARM64 126 UI/API
(1 skip OpenAPI por runner), 27 media/controller por arquitectura. Primer
renderer amd64 exit 139 tras tests verdes se conserva como CI-02, causa no
demostrada; ARM64 no se repitió. Ver DESKTOP_CONTROL_ERROR_BOUNDARY.md.
Reglas `fd2bc51`: lectura/presentación sync/queued y CRUD/historial seguros,
error vs vacío, cache inválida y contadores desconocidos ante fallos; cleanup,
allowlists y conflicto tipado sin cambio de versiones/scheduling ni retry.
**13 nuevas regresiones, 109 focales Windows/131 Linux + render responsive,
363/363 Python** con DB temporal/cleanup. Publicado con `a8b24cb`, CI
`38174275713` SUCCESS ambos jobs primer intento: 201/151 UI/API (1 skip por
runner) + 27 media/controller por arquitectura, renders/runtime/artifacts.
CI añade módulo/vistas y PYTHONFAULTHANDLER; no omite renderer ni declara fix
del primer SIGSEGV, no reproducido en 11 runs fuente publicada Linux local.
Ver DESKTOP_RULE_ERROR_BOUNDARY.md. Cierre/PDF `aa0c326` local invalida
identidades antes de cleanup, mantiene OFF sin retry/ACK y protege sesión ante
fallo receptor. PDF staging/replace/cleanup y bug ReportLab colWidths corregido,
writer real/QA 4 páginas/50 filas. **16 nuevas regresiones, 66 focales Windows,
101 Linux + render, 379/379 Python** con DB temporal/cleanup. Publicado con
`835d59a`, `38176226791` SUCCESS ambos jobs primer intento: 227/167 UI/API
(1 skip OpenAPI cada uno), 16 cierre/PDF + writer real y 27 media/controller por
arquitectura, renders/runtime/artifacts. Ver DESKTOP_EXIT_EXPORT_ERROR_BOUNDARY.md.
PERF-01 Usuarios `087d16d` publicado con `0a8d90c`: Home admin carga con worker/queued, identidad
snapshot y exclusión propia/filtros actuales; cancel_delivery descarta entrega,
no SQL ni mutación, no libera slot temprano; relectura coalesced y hide/show.
**8 nuevas regresiones**, event loop activo durante espera y threads separados,
387/387 Python con DB temporal/cleanup, 98 Linux + render. `38178177732`
falla amd64 al salir del renderer tras 235 UI/API OK (1 skip); ARM64 SUCCESS.
No métricas DB/Jetson reales ni PERF global cerrado. Ver
DESKTOP_USER_READ_RESPONSIVENESS.md. Cultivos `a2dd80c` publicado: catálogo/rangos,
selector y relectura postwrite en worker, identity/dialog ownership, coalescing,
guardia de selección y sin retry/rollback ficticio. Escritura sigue síncrona.
16 regresiones nuevas; 405/405 Python DB temporal/cleanup, 95 focales Windows/
Linux + render. Publicado con `03d6d1b`, CI `38179656840` SUCCESS amd64/ARM64,
253/193 UI/API (1 skip por runner), 16 Cultivos/2 lifecycle, 27 media/controller
por arquitectura, renders/runtime/artifacts. Ver DESKTOP_CROP_READ_RESPONSIVENESS.md.
Inicio `5d4319b` publicado: rangos/catálogo worker, generation/identidad y relectura
última petición coalesced para ambos roles; hide/show/close y cleanup fallido
protegidos. QA espera delivery antes de expandir Hortalizas, no UI productiva.
13 regresiones nuevas; 418 Python con DB temporal/cleanup, 103 focales Windows/
Linux + renders; captura Qt Windows trabajador y Linux admin inspeccionadas.
Gráficas/draw siguen sync. Ver DESKTOP_SUMMARY_READ_RESPONSIVENESS.md.
Publicado con `14b8dbb`, `38195887145` SUCCESS ambos jobs primer intento:
266/206 UI/API (1 skip por runner), 13 Inicio y 27 media/controller por
arquitectura, renders/runtime/artifacts. No nuevo SIGSEGV ni rerun.
Avisos `e49a67c` publicado: constructor lazy, lectura worker al abrir ambos roles,
generation/identidad/coalescing/hide/reapertura, error frente a vacío y revisión
humana con guardia/postwrite async sin retry/rollback/resolución física fingidos.
Race viejo open después de acknowledged reproducido con fakes; compat sync
descarta delivery viejo. finished libera controles sin construir tarjetas dos
veces. 16 regresiones, 434 Python/DB temporal/cleanup y 94 focales Windows/Linux;
renders ambos roles, Linux y Qt Windows estados error/revisado inspeccionados.
Ver DESKTOP_ALERT_READ_RESPONSIVENESS.md. Publicado con `cd13bbc`, CI
`38200350594` SUCCESS amd64/ARM64 primer intento: 284/224 UI/API (1 skip por
runner), 16 Avisos + 2 legacy y ambos 27 media/controller, renders/runtime/artifacts.
Sensores `bb67569` publicado: catálogo/telemetría lazy worker, generation/identidad,
refresh coalesced/ticks sin backlog, hide/close sin sondeo y sin lecturas previas
Actualizada tras fallo. Compat sync conservada; zero/UTC/keys/policy intacta,
retry y cleanup protegido. 16 nuevas regresiones, 450 Python/DB temporal/cleanup,
123 focales Windows/Linux y renders ambos roles; Qt Windows cero/fallo y Linux
worker inspeccionados. Ver DESKTOP_SENSOR_READ_RESPONSIVENESS.md. Publicado con
`a7537d3`, `38202311514` SUCCESS ambos jobs primer intento: 304/244 UI/API
(1 skip por runner), 16 Sensores/4 OperationalStatusView y ambos 27 media/
controller, renders/runtime/artifacts. Características `394f17b` publicado: sesión
UI explícita/key/generation, descarte al cierre/última petición/reopen, retry y
owner modal sin reentrada/detach antes de deleteLater. 12 regresiones nuevas,
462 Python finales/DB temporal/cleanup, 115 focales Windows/Linux y 25 timing
finales por plataforma; renders/diálogo Qt Windows/Linux inspeccionados.
Primer full falló 2 aserciones >=3 ticks/80 ms; cambiadas a actividad UI durante
consulta aún bloqueada, no garantía cadence/SLA. Ver DESKTOP_SENSOR_INFO_LIFECYCLE.md.
Publicado con `dc15548`, `38207086514` SUCCESS ambos jobs primer intento:
316/256 UI/API (1 skip por runner), 12 Características, ambos 27 media/controller,
runtime/artifacts y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo.
Lectores Reglas `be21198` publicado: Home admin lazy, service query en worker sin UI,
generation/Core owner/hidden guards, single-flight/coalescing/cache invalidada,
contadores desconocidos y retry, None inválido no empty. Guard pre-interacción
descarta snapshot anterior y bloquea reentrada; WRITE sigue sync/versiones
intactas; READ posterior también al cancelar/fallar, nunca retry WRITE o rollback
fingido. Compat sync conservada, no SLA/single-flight atribuida a esa ruta.
19 regresiones nuevas, 481 Python/DB temporal/cleanup; 151 focales intermedios
Windows/Linux y 70 finales por plataforma, renders responsive/review ambos roles
y loading/ready/error Qt Windows/Linux inspeccionados. Compile/pip/diff PASS.
Ver DESKTOP_RULE_READ_RESPONSIVENESS.md. Publicado con `b69ee14`,
`38211588255` SUCCESS ambos jobs primer intento: 335/275 UI/API (1 skip por
runner), 19 lectores incluidas y ambos 27 media/controller, runtime/artifacts
y amd64 renders/upgrade/remove. Sin rerun ni SIGSEGV nuevo.
Guardas modal/WRITE `912b7c0` publicado: owner Core capturado + epoch de página,
confirmación vieja no envía service tras cambio de sesión/hide/reopen; un modal
activo editor/confirmación/historial, cleanup/factory parcial/reentrada seguros.
Aviso expirado/unknown y READ explícita sin retry WRITE/rollback/ACK fingido.
19 nuevas regresiones; 500 Python/DB temporal/cleanup, 185 focales Windows/Linux
y renders de ambos roles/modales/aviso inspeccionados. Compile/pip/diff PASS.
Ver DESKTOP_RULE_MODAL_LIFECYCLE.md. Publicado con 262a3af, 38217592720 SUCCESS
ambos jobs primer intento: 354/294 UI/API (1 skip por runner), 19 modales y
ambos 27 media/controller, runtime/artifacts y amd64 renders/upgrade/remove.
Catálogos editor async d686ebb publicado: preparación centrada/progreso/cancelar,
ports worker y formulario Qt solo con ambas listas actuales; guards ID/epoch/
petición/modal, single-flight/coalescing/reapertura, error/None vs empty y
retry READ explícito. No cambios de WRITE/versiones/roles/SQL ni snapshot
DB atómico fingido. 17 nuevas regresiones; 517 Python/DB temporal/cleanup,
202 focales Windows/Linux y renders de ambos roles/preparación/error/handoff
inspeccionados. QA inicial falló cleanup Mock.side_effect; script de captura
corregido y solo captura repetida PASS, sin cambiar producción/omitir tests.
Ver DESKTOP_RULE_CATALOG_RESPONSIVENESS.md. Publicado con aab4834:
38222219355 SUCCESS ambos jobs primer intento: 371/311 UI/API (1 skip por
runner), 17 catálogos y ambos 27 media/controller, renders/runtime/artifacts.
Historial ejecuciones ce582e6 publicado: ventana inmediata/loading/cerrar, query
worker con UUID capturado/limit=200, tabla read-only Qt/orden/helpers anteriores,
request/Core ID/epoch/modal y descarte/refresh/coalescing/reopen seguros;
fallo/None/render parcial vs empty y retry READ explícito. 18 nuevas regresiones,
535 Python/DB temporal/cleanup, 220 focales Windows/Linux y renders de ambos
roles/loading/table/empty/error inspeccionados. Compile/pip/diff PASS.
Ver DESKTOP_RULE_EXECUTION_HISTORY_RESPONSIVENESS.md. Publicado con 81ce1ba,
38225873712 SUCCESS ambos jobs primer intento; 389/329 UI/API (1 skip cada uno),
18 historial y ambos 27 media/runtime/artifacts/renders.
TZ-01 datos publicados 8a6e596: pin común pytz 2026.5/IANA2026e en tres perfiles,
sin apt fallback; 21 horarios + 2 packaging nuevos, 558 Python/DB temporal/
cleanup y 53 focales Windows/Linux vendor/venv tipo Jetson. Publicado con
34e3bf9, 38284259117 SUCCESS ambos jobs primer intento; 416/356 UI/API (1 skip
cada uno), 21 horarios/6 calendario/import vendor, ambos 27 media/renders/runtime/artifacts;
no reescribir UTC persistidos ni offset fijo global. Guía DESKTOP_TIMEZONE_DATA.md.
TZ-02 1e526d8: endpoints civiles relocalizados, clipping mensual
anclado al final, fuente OS de reglas Windows/POSIX preservada. Gap/fold calculado
falla READ, no adivina. 27 nuevas regresiones, 585 Python/DB temporal/cleanup,
120 focales Windows y Linux vendor/venv tipo Jetson. Publicado con 3cfc6a6,
38292151664 SUCCESS ambos jobs intento 1: 443/383 UI/API (1 skip cada uno),
27 periodos y ambos 27 media/renders/runtime/artifacts. Ver DESKTOP_TELEMETRY_PERIOD_TIMEZONE.md.
Historial general async local 66bc6b0: Home ambos roles lazy, worker ports/
registros/agregados/labels, Qt render sin READ, identidad/generación/filtro/
coalescing/hide/close/Home, debounce propio; error/None vs empty/retry y PDF
contexto tras diálogo. 22 regresiones nuevas, 606 oficiales/DB temporal/cleanup
antes del ajuste aislado de ancho y 131 focales finales Windows/Linux vendor/
venv tipo Jetson; QA ambos roles/estados inspeccionada. Publicado con 3eb2b02:
38297903083 SUCCESS ambos jobs intento 1, 465/405 UI/API (1 skip cada uno),
22 READ y ambos 27 media/renders/runtime/artifacts. Guía DESKTOP_HISTORY_READ_RESPONSIVENESS.md.
PDF aislado b692c06: captura datos/ID/generación/filtro, renderer Agg+
ReportLab sin Qt/Core/secretos/destino, plantilla de ejes compartida; cancel/
timeout/child drain/reentrada/contexto y commit staging/replace actual seguros.
15 propias, 622 oficiales sin duplicados/DB temporal/cleanup, 98 focales finales
Windows/Linux vendor/venv tipo Jetson; QA PDF semanal/anual/pies/numeración y
review ambos roles. Publicado con 761c33d, 38303472107 SUCCESS ambos jobs
intento 1: 480/420 UI/API (1 skip cada uno), 15 PDF y ambos 27 media/renders/
runtime/upgrade/remove/artifacts. DESKTOP_HISTORY_PDF_RESPONSIVENESS.md.
Gráficas a demanda 54aaea8: Home ambos roles crea/dibuja solo al abrir
con snapshot suficiente, reutiliza sin READ; contexto/sesión/error parcial/
cleanup/rc_context y sync compat conservados. 15 nuevas + 1 guarda PDF evita
finished cancelado habilitando datos incompletos. 637 oficiales/DB temporal/
cleanup antes de la guarda aislada; final 116 Windows y Linux vendor/venv
115 previos + 53 finales cada uno. QA tabla/gráficas/error ambos roles revisada.
Muestra sintética cerrada 3/3 canvases/draw→0/0; no SLA ni volumen real.
Publicado con be71f56, 38320960352 SUCCESS ambos jobs intento 1, 496/436 UI/API
(1 skip cada uno), 15 demand/16 PDF y ambos 27 media/renders/runtime/artifacts.
DESKTOP_HISTORY_GRAPH_DEMAND.md. Copias/JSON 7aa6a55: worker READ freeze
tuples, captura referencias PDF sin scan Qt, batches 512 cancelables/BytesIO,
protocolo/contenido sin truncar; sync lists/renderer intactos. 14 nuevas, 651
oficiales/cleanup antes del test extra child, 130 finales Windows y cada perfil
Linux, incluido proceso real 513 filas/24 páginas. Peak sintético padre 80k
22.81→4.69 MiB, no RSS/Jetson/SLA. Publicado con a889c3f, 38323036901 SUCCESS
ambos jobs intento 1: 510/450 UI/API (1 skip cada uno), 14 copias y ambos 27
media/renders/runtime/artifacts. DESKTOP_HISTORY_SNAPSHOT_VOLUME.md.
Staging 6b16b41: payload open/write<=1MiB/close/unlink worker, receipt
Lock/Event/ready queued, contexto/claim/os.replace Qt y acknowledge/finally;
cancel/lease/busy/destrucción sin stage huérfano, sync compat intacta.
18 nuevas, 670 oficiales/DB temporal/cleanup, 148 focales Windows/Linux cada
perfil; bloqueo sintético write250ms corregido con timer vivo, no SLA real.
Publicado con 5031915, 38325214996 SUCCESS ambos jobs intento 1, 528/434 UI/API
(1 skip cada uno), ambos 27 media/renders/runtime/artifacts; ARM perdió cuatro
módulos/34 tests (CI-03), sin pérdida en suite oficial local. Fix 1dc30d2
restaura lista legible/guarda y 60f3086 amplía a Avisos. No rerun ni cobertura
fingida del run previo. DESKTOP_HISTORY_PDF_STAGING.md. Compact READ
60f3086: solo 7 columnas/tuples, mismos rows/bounds/order/horario/adapters,
full API intacta; 13 unit/2 integration, 685 oficiales antes de nueva guarda,
upgrade v6→v7/fresh/cleanup PASS. 239 focales Windows/Linux cada perfil y
13/26 de cobertura/Avisos finales; peak fake80k 62.70→19.06 MiB, no SLA.
Publicado con 87d78f5, 38327422582 SUCCESS ambos jobs intento 1: 549/489 UI/API
(1 skip cada uno), cuatro módulos ARM/guard confirmados, 15 scripts y ambos
27 media/renders/runtime/artifacts. CI-03 corregida con evidencia propia;
DESKTOP_HISTORY_COMPACT_READ.md. Stream dc5c4a2: contextmanager propio,
un SELECT/fetchmany512/unbuffered, transformación directa, sin full raw list;
iterator/conexión descartados incluso unread/error/salida, sin prefix parcial.
Getters/valores/bounds/order/horario intactos, no SQL paging. 10 unit/2 DB reales,
698 oficiales/cleanup, 251 focales Windows/Linux por perfil; peak fake80k
19.07→11.11 MiB, no RSS/SLA. Publicado con 535464a, 38330053483 SUCCESS ambos
jobs intento 1: 559/499 UI/API (1 skip cada uno), diez stream ambos y ambos 27
media/renders/runtime/artifacts; DESKTOP_HISTORY_STREAM_READ.md.
PDF page-volume 0dc3b51: child sin segunda lista completa de referencias,
slices23/header/orden/paginación/layout/protocolo intactos. Cinco nuevas,
703 oficiales/cleanup, 256 focales Windows/Linux por perfil, QA byte-identical
24 filas/3 páginas + render/inspección/headers/pies/filas PASS. Guía
DESKTOP_HISTORY_PDF_PAGE_VOLUME.md. Publicado con 7407771, 38333106002 SUCCESS
ambos intento 1: 564/504 UI/API (1 skip cada uno), cinco page-volume ambos y
ambos 27 media/renders/runtime/artifacts. Frames dd605e3 libera callable/
traceback de error/cause/context sin cambiar typed diagnostics, queued/cancel/
slot; siete nuevas/weakrefs GC-disabled, 710 oficiales/cleanup y 417 Linux cada
perfil. Windows416/417 único fallo gutter previo, reproducido7407771/current.
Fix gutter38cfeb8 usa margen real Qt11 frente a fijo10, fallback0 para
layout ausente, nueva9/11/15 ambos roles y <=1 original. 36 finales Windows/
Linux cada perfil y 11 packaging Windows/Linux PASS; VisualFollowup/Home smoke
añadidos ARM/triggers/guard. DESKTOP_BACKGROUND_RETENTION.md y
DESKTOP_SIDEBAR_NATIVE_GUTTER.md. Publicados con 86100f5, 38372793520 SUCCESS
ambos intento1: 572/527 UI/API (1 skip cada uno), siete retención/nueva gutter
ambos y ambos27 media/renders/runtime/artifacts. ERR-04 local2e5aab1 acota
ValueError Mi cuenta con allowlist6/log sin datos privados/fallback no confirmado;
ambos roles, actor/CRUD/writer existentes intactos, cinco nuevas/716 oficiales/
cleanup y116 focales Windows/Linux por perfil. DESKTOP_PROFILE_ERROR_BOUNDARY.md,
push/CI propios pendientes; no saneamiento universal ni cambios de permisos.
Resultado/snapshot/JSON/payload/ReportLab/PDF final completos aún; no streaming
end-to-end/SQL paging/RSS/SLA global, sync compat writer sin cambiar.
Rename/logging Qt y syscalls disco/red siguen con límites; no fsync/cancel universal.
READ/JSON/PDF completos siguen en memoria. Draw visible/volumen total/SQL
paging/metadata disco/escrituras por auditar;
no figuras Qt vivas en worker ni snapshot DB atómico/SLA global fingidos.
OS-local vs Automation/IANA no unificado silenciosamente.
Calendarios persistidos antiguos y alineación OS/sitio requieren revisión
explícita antes de operación real; el pin no corrige automáticamente cursors.
#27/PERF-01 abiertos, no HIL/servidor/framework/contratos nuevos.
DESKTOP_ISSUE27_PROGRESS.md distingue este punto Fase 31 de manuales/validación/
aceptación pendientes de fases 32–34; no porcentaje ni piloto operativo fingido.
No redacción universal.
CI-02 reaparece en `38178177732`, fase de salida localizada; sonda confirma
11 widgets nativos sobrevivientes a close/main. Fix `219a8a9` mantiene
QApplication hasta cleanup DeferredDelete, 2 regresiones Windows/Linux y 10
renders Linux exit 0. Publicado con `03d6d1b`: `38179656840` SUCCESS ambos jobs
primer intento; ownership fix verificado, mecanismo exacto SIGSEGV no probado,
conservar ambos fallos/vigilancia. Sin rerun silencioso ni cambio Qt/OS.
Ver DESKTOP_RENDERER_LIFECYCLE.md.
Otras lecturas/draw siguen síncronos:
PERF-01 no queda resuelto. No cambio de contratos/SQL,
hardware o UI de éxito ni saneamiento universal. Ver
`DESKTOP_PRESENTATION_ERROR_BOUNDARY.md`; PERF-01 sigue pendiente.
Cámara/relay/HIL y transporte físico
productivo permanecen pendientes; no se cierra #27 por este módulo.

Seguimiento visual solicitado el 2026-10-15: `c51fc54` corrige los cierres de
Nueva automatización/Nueva regla adaptando clicked(bool); dos regresiones de
clic/editor real. `01b9d5b` compatibiliza paletas de campos/acciones de acceso,
Actualizar sin relleno, registro alineado a la derecha y distintivo compacto
del cultivo; seis regresiones visuales. 724 oficiales/cleanup, 99 focales
Windows nativo y ambos perfiles Linux, seis finales por perfil tras aislar la
fixture de dosis; capturas nativas sintéticas revisadas. Local/push y CI propia
pendientes junto a ERR-04. DESKTOP_THEME_REVIEW_20261015.md; no nuevo framework,
contrato, permisos, HIL, aceptación humana ni cierre de #27/PERF-01.

Seguimiento de publicación: los cinco commits 2e5aab1/549caa6/c51fc54/01b9d5b/
4bb4512 ya están en origin; CI38697424027 SUCCESS ambos intento1, SHA4bb4512,
585/540 UI/API (1 skip cada uno), cinco perfil/ocho temas-clics confirmadas,
15 scripts y ambos27 media/renders/runtime/artifacts. Nuevo15fd367 separa
escritura y entrega del temporal PDF: libera bytes/memoryviews antes de esperar
a Qt, sin cambiar receipt/guardas/rename/cancel/cleanup. Seis nuevas, 730
oficiales/cleanup, 128 focales Windows/Linux por perfil; muestra al ofrecer
archivo8MiB 8 400 486→10 297 bytes trazados, no peak/RSS/SLA/end-to-end.
DESKTOP_HISTORY_PDF_STAGE_RETENTION.md. Push15fd367/51f118f cumplido;
propia CI38699565376 SUCCESS ambos jobs intento1, SHA51f118f, 591/546 UI/API,
seis retención confirmadas en ambos, 15 scripts y ambos27 media/renders/
runtime/upgrade/remove/artifacts. Nuevo f2f44b3 local: input JSON a temporal
worker por lotes512 y stdin por handle, sin bytes JSON completos en padre.
11 nuevas, 741 oficiales/cleanup y139 focales Windows/Linux vendor/venv PASS;
compilación/pip check/diff PASS; protocolo/renderer/PDF
sin cambios. Muestra100k filas: live-at-spawn6.31MB→21–39KB Python trazados,
no RSS/end-to-end ni menor latencia demostrado; coste I/O/espacio temporal.
DESKTOP_HISTORY_PDF_INPUT_STREAM.md; pushf2f44b3/a9186cc cumplido, propia
CI38825858316 SUCCESS ambos intento1, 602/557 UI/API, 11 input nuevas ambos,
15 scripts y ambos27 media/renders/runtime/upgrade/remove/artifacts. Snapshot/
JSON hijo/PDF final completos aún; volumen total/SQL paging/draw/metadata
disco/escrituras/fases32–34 siguen abiertos.

Auditoría de WRITE: Mi cuenta ya usa worker; Cultivos aún hace write sync en
Qt. Carrera hide/show mismo usuario reproducida y corregida en4cee604 local con
usuario+epoch/request one-shot/timer hijo/confirmación de contexto. 12 nuevas
y74 focales Windows/Linux por perfil, 753 oficiales/cleanup y compilación/
pip check/diff PASS; sin SQL/contratos/retry/rollback nuevos.
Una variante local con hook destroyed produjo access violation nativa y se
descartó tras comparación baseline/variante sin hook; timer hijo pasa las
mismas suites. No Qt/OS culpable demostrado ni rerun que oculte el fallo.
DESKTOP_CROP_SELECTION_LIFECYCLE.md; push4cee604/78fcf9b cumplido, propia
CI38828001544 SUCCESS ambos intento1, 614/569 UI/API, 12 nuevas confirmadas
en ambos, 15 scripts y ambos27 media/renders/runtime/upgrade/remove/artifacts.
Es guarda previa, no latencia SQL resuelta. Sucesor d1a661c WRITE Cultivos publicado:
BackgroundCall para Home defer_load, port/ID sin QWidget/actor mutable, slot
ocupado hasta terminar incluso tras hide/show, relectura y confirmación de
usuario/epoch sin retry/rollback fingido. Aceptación al dispatch, no abort por
ocultar/destruir aunque el pool aún no empezara; compat sync conservada.
12 nuevas, 765 oficiales/cleanup y86 focales Windows/Linux por perfil;
compilación/pip check/diff PASS; DESKTOP_CROP_WRITE_RESPONSIVENESS.md.
Pushd1a661c/a7cd978 cumplido: propia CI38830040398 SUCCESS ambos intento1,
626/581 UI/API, 12 WRITE nuevas ambos y ambos27 media/renders/runtime/artifacts.
Guarda Usuarios1546073 publicada: altas/edición/desactivación usuario/epoch/parentage,
single-root y no reentrada; 19 nuevas, 784 oficiales/cleanup y75 focales Windows/
Linux por perfil PASS. Hash/SQL siguen síncronos, bootstrap compatible;
DESKTOP_USER_MODAL_LIFECYCLE.md. Push1546073/7f20ae9 cumplido: propia
CI38832353569 SUCCESS ambos intento1, 645/600 UI/API, 19 lifecycle cada
arquitectura y ambos27 media/renders/runtime/artifacts; sin rerun/SIGSEGV nuevo.
CI-04 anterior reproducido también ena7cd978: corregido/publicado039d07d,
paleta explícita de test/normalización local, sin cambiar UI ni filtro global.
Regresión nueva en procesos frescos con ambos órdenes; 76 focales Windows y
cada perfil Linux, 29 invertidas Windows y17 invertidas por perfil Linux PASS.
Solo tests/CI/compile/pip check/diff; sin repetir MariaDB por este slice.
DESKTOP_VISUAL_TEST_ISOLATION.md. Push039d07d/9964f0a cumplido: propia
CI38835196285 SUCCESS ambos intento1, 646/601 UI/API y regresión en ambos,
15 scripts y ambos27 media/renders/runtime/upgrade/remove/artifacts. Sin rerun/
SIGSEGV nuevo. Nuevo16c9fae publicado: desactivación Home defer_load en worker,
port/ID/allowlist puros, slot por página/pending hasta relectura y contexto sin
retry/rollback fingido. Cerrar/hide/destruir no aborta WRITE aceptado (incluso
en pool); SQL/último admin/compat sync intactos. 16 nuevas, 801 oficiales/cleanup
y92 focales Windows/Linux por perfil PASS; compile/pip check/diff PASS.
DESKTOP_USER_WRITE_RESPONSIVENESS.md. Con4cf69c4: propia CI38836808930 SUCCESS
ambos intento1, 662/617 UI/API, 16 nuevas ambas arquitecturas y ambos27 media/
renders/runtime/artifacts; sin rerun/SIGSEGV nuevo. Edición/hash async1bf954d
publicada, snapshot frozen/slot común por página hasta relectura/contexto/bool sin
fila privada en delivery. Post-commit read fallido no implica rollback/retry;
SQL/standalone/alta intactos. DESKTOP_USER_EDIT_RESPONSIVENESS.md. CI-05 test-only
b8f78b7 publicada corrige espera fija60ms tras oficial819
con un fallo; control negativo/espera acotada/caso lento conservan thread/busy/
WRITE retenido/relectura. Final820 oficiales/cleanup y123 focales Windows/Linux
por perfil, compile/pip check/diff/staging PASS; no contenedor restante ni rerun
remoto. DESKTOP_QT_PROGRESS_PROBE.md. Pushb8f78b7/1bf954d/8da5d43 cumplido:
propia CI38876751940 SUCCESS ambos intento1,681/636 UI/API,18 edición/16
desactivación/13 Cultivos/19 lifecycle ambas y ambos27 media/renders/runtime/
artifacts; sin rerun/SIGSEGV nuevo. Alta gestionada async sucesora local99d2baf,
snapshot frozen/rol capturado/hash+SQL worker/mismo slot hasta relectura/
guardas/bool sin fila privada. Bootstrap/standalone/SQL/permisos intactos.
19 nuevas,839 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup/ausencia de
contenedor restante y142 focales Windows/Linux por perfil, compile/pip check/
diff/staging PASS.
DESKTOP_USER_REGISTRATION_RESPONSIVENESS.md. Publicada con d61316f: propia
CI38880774819 SUCCESS ambos intento1,700/655 UI/API,19 nuevas ambas y ambos27
media/renders/runtime/artifacts,15 scripts; sin rerun/SIGSEGV nuevo.
Duplicar Automatizaciones async e68b8ce publicada con08c5c02: puerto/UUID puros,
slot independiente/pending hasta relectura/contexto/bool sin fila privada.
Copia pausada/sin próxima ejecución/creador original intactos; fallo post-commit
no implica rollback/retry.17 nuevas/146 focales Windows/Linux por perfil PASS;
856 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup/ausencia de contenedor,
compile/pip check/diff/staging PASS. DESKTOP_RULE_DUPLICATE_RESPONSIVENESS.md;
propia CI38882119558 SUCCESS ambos intento1,717/672 UI/API y17 duplicación ambas,
15 scripts y ambos27 media/runtime/renders/artifacts, sin rerun.
Crear Automatizaciones pausadas181655f publicada con 2ddf6e5: snapshot frozen plano de
definición/creador/días, writer/pending común con duplicación hasta relectura,
usuario/epoch, bool/mensaje sin fila privada; servicio/SQL/pausa/next_run intactos.
Cierre no aborta WRITE aceptado, fallo post-commit/READ no implica rollback/retry.
19 nuevas,875 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup/ausencia de
contenedor y165 focales Windows/Linux por perfil, compile/pip check/diff/staging
PASS. DESKTOP_RULE_CREATION_RESPONSIVENESS.md. Propia CI38885230796 SUCCESS
ambos intento1,736/691 UI/API,19 creación por arquitectura y ambos27 media,
15 scripts, pipeline runtime/renders/artifacts verde. Revisión UI solicitada
2026-10-16 publicada3652ffe con28eccb6: login real desde Agregar sin identidad vía selector
conservando clave/login, cursores EnabledChange, geometría del botón Cultivos
y logout temático.12 nuevas,887 oficiales/cleanup y216 focales finales por perfil
Windows Qt windows explícito/Linux vendor/venv PASS, compile/pip check/diff/
staging PASS; fallos intermedios/fixture corregido en DESKTOP_REVIEW_20261016.md.
CI propia38889298917 SUCCESS ambos intento1,748/703 UI/API,12 revisión por
arquitectura,15 scripts y ambos27 media/runtime/renders/artifacts. Seguimiento
ca8a0e8 publicado con8bd1201 centra/proporciona Actualizar respecto a Cambiar cultivo sin volver
a recortar el segundo: grupo adaptable y fuente/padding comunes. Una regresión
nueva (13 en módulo),88 focales finales Windows Qt windows explícito/Linux
vendor/venv PASS; compile/pip check/diff/staging PASS. No SQL/callbacks/guardas
o control físico nuevos. Propia CI38933934180 SUCCESS ambos intento1,749/704
UI/API (1 skip OpenAPI cada uno),13 revisión ambas,15 scripts y ambos27 media/
runtime/renders/artifacts; sin rerun. Guía anterior; no valida creación Smart sucesora.
Creación pausada Smart Rules async5d486d2 publicada con044939d: snapshot frozen definición/
Decimal/creador, puerto sin QWidget/getter, writer/pending común hasta relectura,
guardas usuario/epoch y bool/mensaje con UUID/pausa/versión (sin next_run_at).
Servicio/SQL/standalone y expected_version de otras operaciones intactos;
cierre no aborta WRITE aceptado, fallo post-commit/READ no implica rollback/retry.
19 nuevas,907 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup y197 finales
por perfil Windows Qt windows explícito/Linux vendor/venv, compile/pip check/
diff/staging PASS. DESKTOP_SMART_RULE_CREATION_RESPONSIVENESS.md; propia
CI38936085755 SUCCESS ambos intento1,768/723 UI/API y19 nuevas ambas,15 scripts
y ambos27 media/runtime/renders/artifacts, sin rerun. No valida edición sucesora.
Edición Smart async1970225 publicada con48aea7a: tarjeta copiada antes del editor, snapshot
frozen UUID/expected_version/estado/definición/Decimal/actor y puerto sin QWidget.
Conserva activo/pausado y creador persistido, writer/pending común hasta READ,
usuario/epoch y bool/mensaje con UUID/estado/version+1, conflicto/not-found
públicos. No retry/rollback post-commit ni abort de WRITE al cerrar. Servicio/
SQL/standalone intactos.19 nuevas,926 oficiales fresh Corev7/MariaDB10.6 temporal/
cleanup y216 finales por perfil Windows Qt windows explícito/Linux vendor/venv,
compile/pip check/diff/staging PASS. DESKTOP_SMART_RULE_EDIT_RESPONSIVENESS.md;
propia CI38938948050 SUCCESS ambos intento1,787/742 UI/API y19 edición Smart
ambas,15 scripts y ambos27 media/runtime/renders/artifacts, sin rerun.
No acredita edición Auto sucesora, con contrato/calendario propios, sin inventar
expected_version ni reescribir su política.
Edición Auto asyncb97bb4f publicada con9beb14e: tarjeta copiada antes del editor, snapshot
frozen UUID/estado/definición/días/Decimal/actor y puerto sin QWidget. Servicio
conserva calendario/hora de procesamiento, SQL conserva creador; no se añade
expected_version ni guarda optimista. Writer/pending común hasta READ,
usuario/epoch y bool/mensaje con UUID/estado/versión positiva/next_run explícito.
No retry/rollback post-commit ni abort al cerrar; servicio/SQL/standalone intactos.
21 nuevas,947 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup y237 finales
por perfil Windows Qt windows explícito/Linux vendor/venv, compile/pip check/
diff/staging PASS. DESKTOP_AUTOMATION_EDIT_RESPONSIVENESS.md; propia CI38940720034
SUCCESS ambos intento1,808/763 UI/API y21 nuevas confirmadas ambas,15 scripts y
ambos27 media/runtime/renders/artifacts. Sin rerun; no acredita toggle sucesor.
Habilitar/pausar Auto y Smart async24e2501 publicados confd07e8a: UUID/estado deseado frozen
antes de pool y versión solo Smart; puerto sin QWidget/getter. Auto conserva
calendario/hora de procesamiento/next_run sin expected_version; Smart conserva
conflicto/not-found y no-op con versión sin aumentar. Writer/pending hasta READ,
usuario/epoch y bool/mensaje público por familia, no retry/rollback post-commit
ni abort al cerrar. Aviso no confirma ejecución física. Servicio/SQL/standalone
intactos.22 nuevas,969 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup y259
finales por perfil Windows Qt windows explícito/Linux vendor/venv, compile/pip
check/diff/staging PASS. DESKTOP_RULE_TOGGLE_RESPONSIVENESS.md; propia CI38949242042
SUCCESS ambos intento1,830/785 UI/API y22 nuevas confirmadas ambas,15 scripts y
ambos27 media/runtime/renders/artifacts. Sin rerun; no acredita eliminación sucesora.
Eliminación Auto y Smart async17a1578 publicada con11166b2: confirmación Qt/No predeterminado,
target copiado/snapshot frozen antes de modal/pool, UUID y versión solo Smart,
sesión actual tras modal. Auto conserva borrado lógico/next_run limpio sin
expected_version; Smart conflicto/not-found/versión+1. Ambos conservan historial,
reloj del repository/SQL/servicios/transacción, no parada/ACK físico. Writer/
pending hasta READ, usuario/epoch y bool/mensaje por familia; sin QWidget/getter
en worker, no retry/rollback post-commit ni abort al cerrar. Standalone sync
con target anterior al modal.23 nuevas,75 iniciales,992 oficiales fresh Corev7/
MariaDB10.6 temporal/cleanup y282 finales por perfil Windows Qt windows explícito/
Linux vendor/venv, compile/pip check/diff/staging PASS; sin fallos nuevos.
DESKTOP_RULE_DELETE_RESPONSIVENESS.md; propia CI38973294768 intento1 ARM SUCCESS808
UI/API/27 media/artifact; amd64 FAILURE853 UI/API por CI-06 (WRITE aún encolado al
afirmar llamada), GeneratorExit secundario.23 eliminación confirmadas ambas,
15 scripts amd64 PASS; no acreditar etapas runtime/renders/media saltadas. Sin rerun.
Guardas modal dosis c6b24cb publicadas: tres negativos con puertos falsos, actor
original válido y guardas de contexto, invalidación latched por cambio observado/
hide/close/done, modal one-shot y busy hasta notificar. No reentrada/adopción de
sesión nueva; ActuatorView cierra raíz única al ocultar. No cancela solicitud
aceptada ni confirma aplicación.17 nuevas,1009 oficiales fresh Corev7/MariaDB10.6
temporal/cleanup y135 por perfil Windows Qt windows explícito/Linux vendor/venv
PASS; servicios/SQL/calibración/gateway y envío Qt síncrono intactos. No worker
físico. DESKTOP_DOSING_MODAL_LIFECYCLE.md. Fix test-only CI-06 publicado2474542:
misma reproducción en archivefd07e8a, espera writer/pending/READ sin quitar
aserciones, nueva retenida crear/editar × ambas familias;153 finales por perfil
PASS. Suite1009 precede nueva prueba test-only, no oficial1010. Guía
DESKTOP_RULE_CATALOG_TEST_SYNC.md. Publicados con1add2a9: propia CI38976160243
SUCCESS ambos intento1,871/826 UI/API (1 skip por job),17 dosis/1 retenida catálogo/
23 eliminación ambas;15 scripts y ambos27 media/runtime/renders/artifacts PASS.
Código d242de9 guardas toggle manual: tres negativos, sesión original,
busy hasta aviso, tarjeta/revisión y entrega vieja tras hide/cierre/sesión;
None DEV conservado y seis SAFE_OFF sistémicos sin cambios.19 nuevas,1029
oficiales/cleanup,154 por perfil Windows/Linux; ajuste test/config de workflow
verificado después con69 finales por perfil PASS. Propio push/CI cumplidos abajo.
DESKTOP_ACTUATOR_TOGGLE_LIFECYCLE.md. Envíos aún Qt síncronos; siguiente diseño
de operación completa/ownership/admisión/cierre con SAFE_OFF/ticks, solo simulación.
El usuario aceptó DESKTOP_CONTROL_EXECUTION_DESIGN.md/DEC-082 y autorizó
push1520256/e17843a, cumplido; test DB/docs no disparó nueva CI Linux por paths.
Toggle d242de9 publicado con673dbc0, propia CI38979082421 SUCCESS ambos
intento1,890/845 UI/API (1 skip por job),19 toggle/17 dosis/1 retenida catálogo/
23 eliminación ambas;15 scripts y ambos27 media/runtime/renders/artifacts PASS.
Auditoría corrige hipótesis de restore sobre OFF: SQL ya exige estado/timestamp,
no fallo actual probado. Test-only local1520256 añade tres casos DB,1032
oficiales/cleanup y76 focales Windows PASS; sonda secuencial12 PASS solo modelo.
Propuesta: descartar manual no iniciado al logout/salida, terminar iniciado,
seis OFF/close con espera visible; Automation continúa tras logout/barrera.
6b397f6 implementa owner AISLADO, sin wiring: Thread afín/factories,
cola/epoch/barrera, snapshots/receipts públicos y seis OFF/close sin abort/retry.
30 nuevas;1060 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup antes del
ajuste final de arranque,117 finales por perfil Windows/Linux PASS. Sonda OS
Thread.start/join reproducida y corregida antes de commit. Guía
DESKTOP_CONTROL_OWNER.md; push6b397f6/b887f88 cumplido, CI39002637323 SUCCESS
ambos intento1,920/875 UI/API (1 skip cada uno),30 owner en ambos,15 scripts y
ambos27 media/runtime/renders/artifacts PASS. Sin rerun.
Bridge Qt aislado local94e299e: receipts/cache públicos frozen, wake queued
acotada, epoch/generación/reentrada, busy hasta reconcile y shutdown_ready tras
OFF/close+join(0).25 nuevas/142 focales por perfil Windows/Linux y1087 oficiales
Corev7/MariaDB10.6 temporal/cleanup PASS. DESKTOP_CONTROL_QT_BRIDGE.md.
Push94e299e/8749972 cumplido, CI39004595764 SUCCESS ambos intento1,945/900
UI/API (1 skip por job),25 bridge ambas,15 scripts/ambos27 media/runtime/
renders/artifacts PASS. Sin rerun.
Preparación c18e01e: factory Core/servicios compartidos afines, códigos
públicos de seis validaciones sin filas/excepciones ni accepted=False inventado.
20 nuevas (15 sin DB +5 Core temporal); test-only e088c52 añade heartbeat160ms
y espera real en Inicio.1108 oficiales fresh Corev7/MariaDB10.6/cleanup y173
finales por perfil Windows/Linux PASS. Conservar errores de fixtures y test Qt
startup/dose corregidos, no causa específica del retraso original de timer.
DESKTOP_CONTROL_INTEGRATION_PREPARATION.md. Push c18e01e/e088c52/c5edb3d cumplido;
CI39006924900 propia SUCCESS ambos intento1,961/916 UI/API (1 skip cada uno),
15 preparatorias/14 Summary ambas,15 scripts/27 media/runtime/renders/artifacts
verdes, sin rerun. Auditoría2c50a7e publicada con11bc3da: CI39011160167 SUCCESS
ambos intento1,969/924 UI/API (1 skip cada uno),ocho contrato/15 preparación/
14 Summary ambas y resto del pipeline verde. DEC-083 aceptada explícitamente
2026-10-17 tras explicación de RAM/presión/cierre y límites DB/proceso.
c61c982 implementa inbox afín (default32 +un slot inline), presión en
productor no Qt, corte/rechazo, OFF prioritario/drenaje y caches públicos sin
coalescer antes de ingestión.25 nuevas sin DB +dos Core:1143 oficiales/cleanup
y129 finales por perfil Windows/Linux PASS. Publicado con b5a282b; propia
CI39084202831 SUCCESS ambos intento1,994/949 UI/API (1 skip por job),25 inbox/
8 contrato/15 preparación/14 Summary/25 bridge/30 owner ambas; scripts/27 media/
runtime/renders/artifacts PASS, sin rerun. Extensión posterior de delivery Qt
de telemetría implementada aislada:25 nuevas/154 focales por perfil Windows/Linux
PASS, baseline/contadores/reentrada/destrucción/final drain antes de shutdown.
Código fbbacce:1168 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup PASS,
sin skips/fallos; publicado con bdde06a, propia CI39086084333 SUCCESS ambos
intento1,1019/974 UI/API (1 skip por job),25 telemetry_bridge/25 inbox/25 bridge/
30 owner/15 preparación/14 Summary ambas y resto del pipeline verde, sin rerun.
Controller global/reconciliación/cierre AISLADOS63188e8;35 nuevas sin DB
y una Core/189 focales por perfil Windows/Linux y1204 oficiales fresh Corev7/
MariaDB10.6 temporal/cleanup PASS, sin skips/fallos. DESKTOP_CONTROL_CONTROLLER.md.
Publicado con2e37b4d: propia CI39087140651 SUCCESS ambos intento1,1054/1009
UI/API (1 skip por job),29 controller/6 READ en ambos, resto del pipeline verde.
DESKTOP_CONTROL_TELEMETRY_POLICY.md. Sin recuperación durable/ACK/retry físico.
Después se implementó localmente wiring CONJUNTO Main/Home/ActuatorView/dosis/
recovery/tick/OFF/telemetría/cierre con espera visible antes de quit, sin híbrido.
UN owner/factory afín y READ separado, tokens/rol/DEV, busy/retry SOLO READ,
contadores finales y cierre tras join/drenaje/READ.27 nuevas sin DB +una Core
adicional;1232 oficiales finales fresh Corev7/MariaDB10.6 temporal/cleanup y301
focales finales por perfil Windows/Linux PASS. Código4ed09a8 publicado con28b56be;
propia CI39089540692 SUCCESS ambos intento1,1081/1036 UI/API (1 skip por job),
27 activas/cobertura previa y resto del pipeline verde, sin rerun.
DESKTOP_CONTROL_RUNTIME.md. Auditoría posterior reconcilia inventario obsoleto;
tick/ACK de avisos aún WRITE Qt. e9f344a acota diagnóstico periódico,
seis regresiones nuevas/71 focales por perfil Windows/Linux PASS, sin migrar
escrituras ni alterar dominio/retry/cierre. Publicado cona38b2ab; propia
CI39107628390 SUCCESS ambos intento1,1089/1044 UI/API (1 skip por job),8 runtime
ambas y resto del pipeline verde, sin rerun.
Preparación posterior aislada: AlertTickController/Job, recursos frescos en
worker, un job/no cola y cierre tras join. Código f8aa729,24 nuevas sin DB +una
Core; CI-07 test-only20dd1b3.1264 oficiales finales/cleanup y115 focales por
perfil Windows/Linux PASS; publicados condd926e4/propia CI39109315217 verde ambos
intento1. Wiring9a23814 publicado conefe8bfa/CI39112802554 verde ambos selecciona tick worker en Main, lease común
con ACK humano y cierre compuesto control/READ Y avisos/finally.20 nuevas
sintéticas +segundo Core activo, evidencia final CURRENT_STATE. ACK worker
posterior e22e0f9 publicado con77e785b:27 nuevas sin DB +un Core, lease hasta join/entrega,
sesión/generación/relectura/cierre preservados. Propia CI39144022656 SUCCESS
ambos intento1,1161/1116 UI/API. Auditoría residual Historial completada sin runtime
nuevo publicada7387481: DESKTOP_HISTORY_RESIDUAL_AUDIT.md;117 focales Windows PASS.
Sucesor70ab7c3 publicado con2d8ce87:18 nuevas sin DB,293 finales por
perfil Windows/Linux PASS; propia CI39147802369 SUCCESS ambos intento1,
1179/1134 UI/API. DEC-084 Accepted; job PDF puro af9cb77 publicado con0119da5/cac269b,
29 nuevas sin DB/322 finales por perfil Windows/Linux PASS; propia CI39150496148
SUCCESS ambos intento1,1208/1163 UI/API. DESKTOP_HISTORY_PDF_JOB.md. Coordinador
posterior92a0fb0 publicado cone256be6,36 nuevas +dos de logging worker/78 focales
Windows PASS y360 finales por perfil Windows/Linux PASS; propia CI39152302086
SUCCESS ambos intento1. DESKTOP_HISTORY_PDF_CONTROLLER.md. Wiring39cb56c
publicado conda07c43 integra Main/Home/HistoryView/selector/admisión y barrera
conjunta PDF/control/avisos/finally:31 nuevas/391 finales por perfil Windows/Linux
PASS, propia CI39176573535 SUCCESS ambos intento1,1277/1232 UI/API.
DESKTOP_HISTORY_PDF_RUNTIME.md. Auditoría posterior130df9a de retención activa,
sin runtime nuevo: ocho guardas/226 finales por perfil Windows/Linux PASS,
cache tres canvases reutilizada, filas/figuras liberables según contexto/ciclos.
No RSS/garantía global de ausencia de fugas; DESKTOP_HISTORY_ACTIVE_RETENTION.md.
Guardas130df9a/e8e7a5a publicadas por autorización2026-10-19; propia CI39224834906,
conclusión en CURRENT_STATE. Propuesta DESKTOP_HISTORY_VOLUME_DESIGN.md /DEC-085
RETIRADA/Superseded2026-10-19: ninguna implementación de spool/pager/SQL/manual
freeze que revertir. Usuario pidió revisar valor de todas las incorporaciones;
DESKTOP_ISSUE27_FUNCTION_AUDIT.md inventaría35 grupos/65 archivos runtime,
112 regresiones y3 comprobaciones Windows PASS. No nueva arquitectura sin problema
medido. Sigue cierre acotado de flujos/error/rendimiento, manuales y aceptación;
CTRL-01 y límites de UX explícitos, no PERF-01 resuelto por sumar pruebas.
DESKTOP_HISTORY_GRAPH_COOPERATIVE.md, DESKTOP_ALERT_TICK_PREPARATION.md,
DESKTOP_ALERT_RUNTIME_WIRING.md y DESKTOP_ALERT_REVIEW_RESPONSIVENESS.md.
#27/Fase31 OPEN, antes de manuales de Fase32.
Sin cambio SQL, transporte, calibración ni hardware; factory fresca ya
seleccionada desde Main (Disabled producción/Simulated DEV).
No transporte
real ni hardware. No mover lo físico de golpe ni cambiar
actor/versión/transacción/retry/ACK.
Otras escrituras/volumen/paging/disco/draw/fases32–34
siguen abiertas; no hardware/contratos/deployment nuevos.

### Fase 32 — Documentación final — PENDIENTE

Usuario, instalación, operación, mantenimiento, recuperación, contratos y hardware.

### Fase 33 — Testing integral — PENDIENTE

Unit, integración, DB, contratos, hardware-in-the-loop, seguridad y regresión.

### Fase 34 — Validación completa — PENDIENTE

Aceptación end-to-end y criterios operativos del ecosistema.

Ampliación explícita del usuario 2026-10-26, obligatoria en Desktop #27:
equivalencia funcional Web/Mobile/Desktop para automatizaciones/reglas y
dosificación SCADA mediante el flujo/API compartidos; retirar o integrar las
opciones UI transicionales. Matriz de acciones por cliente/rol, validaciones,
horarios/estados y evidencia cruzada; candidata preparada para piloto y aceptación
conjunta. Ver DESKTOP_ACCEPTANCE_MATRIX A19–A21. Todo PENDIENTE; no cerrar #27
solo con Desktop o endpoints listos ni posponer la paridad sin nueva decisión
del usuario. Respeta A13–A18 y las autorizaciones de hardware/despliegue.

Orden aclarado por el usuario: revisar ahora las tres interfaces, después
reanudar y completar el bloque Desktop/B/offline pausado, y luego abordar
A19–A21 y los demás pendientes conjuntos. No priorizar la homologación sobre
el bloque Desktop existente; #27 permanece abierta hasta ambos cierres.

El checkpoint coordinado de software listo para piloto se alcanza al cerrar
Desktop #27 (`HD-022`), Web #10 (`WB-009`) y Mobile #10 (`MB-009`). La
integración contractual cerrada en Desktop #32 (`HD-027`) es su baseline, no
evidencia de infraestructura ni hardware real. Ver
`DEPLOYMENT_READINESS.md`.

## K. Operación real y datos

### Fase 35 — Deployment piloto / operación estable — PENDIENTE

Operar HydroBox en condiciones reales durante un periodo suficiente; medir confiabilidad, incidentes y mantenimiento.

La preparación del runbook ocurre antes de esta fase; el aprovisionamiento real
del servidor universidad y la instalación/validación de Jetson se ejecutan aquí
solo con autorización. `HD-013` debe aportar previamente la calibración/HIL
física necesaria. Ver `DEPLOYMENT_READINESS.md` para componentes, intervención
del usuario y gates.

### Fase 36 — Calidad de datos y dataset histórico ML — PENDIENTE

Freshness, faltantes, outliers, procedencia, timestamps, etiquetas, sesgos, cobertura y análisis exploratorio. Muchos registros no equivalen a un dataset confiable.

## L. Machine Learning / IA predictiva — MUY A FUTURO

ML empieza solo después de plataforma estable, Edge/Arduino confiables, telemetría real, históricos suficientes, observabilidad, API integrada y operación real.

### Fase 37 — Investigación ML/IA — PENDIENTE MUY A FUTURO

Casos de uso, viabilidad, riesgos, métricas y baseline estadístico.

### Fase 38 — Feature engineering y entrenamiento — PENDIENTE MUY A FUTURO

Features trazables, particiones correctas, baselines y entrenamiento reproducible.

### Fase 39 — Validación de modelos — PENDIENTE MUY A FUTURO

Validación offline/operacional, robustez, sesgos, seguridad y criterios de rechazo.

### Fase 40 — Integración segura de IA — PENDIENTE MUY A FUTURO

Predicción/recomendación → Domain Services → `actuator_commands`. Un modelo nunca escribe serial directamente.

## M. Cierre

### Fase 41 — Regresión final post-IA — PENDIENTE

Validación integral, safety y aceptación de producto.

### Fase 42 — Deployment y operación final — PENDIENTE

Despliegue reproducible, monitoreado, mantenible y documentado.
