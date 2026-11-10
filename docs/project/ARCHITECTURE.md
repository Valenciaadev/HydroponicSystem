# HydroBox — Arquitectura

2026-11-09: CLI cámara admite candidato local explícito, mismo CameraAssembly y
GStreamerCapture con by-id/roles, demanda remota deshabilitada sin grants ni API.
Fallo MEDIA es fatal en local; otros perfiles conservan degradación. Core de
preparación usa mismo store/IPC y admite auth opcional, sin transports físicos.
Software probado sintéticamente, no instalado ni habilitado en Jetson. Detalle y
CI vigente en DESKTOP_CAMERA_LOCAL_RUN_PROFILE/CURRENT_STATE. Los cortes de abajo
describen su evolución; no interpretar «CLI gated» histórico como código actual.

Cámara compone opcionalmente MEDIA/auth con CameraRuntime existente mediante
CameraAssembly y ports explícitos, no elige captura/WHIP ni otro proceso. Constructor
sin I/O; config4campos no descubre devices. Error listener esperado se limpia antes
de continuar remoto; stop/cancel drenan todos los owners. NativeFixture Core
compuesto+UID cámara distinto+Qt/PyAV prueba salida de visor independiente de
publicación remota SIMULADA. Producción CLI/captura/relay/HIL todavía no activados.
Ver DESKTOP_LOCAL_CAMERA_PROCESS_COMPOSITION.md/CURRENT_STATE.

Core opcional conecta LocalCameraAuthority/auth1 dentro de LocalReadWorker,
misma autoridad humana/access/reloj/SQLite/site-device. EdgeConfig exige par
socket/UID cámara separado de readers/admin/private; default None. No otra tarea
supervisada, proceso o contrato. Callback admin habilita lectura3 y auth después
de provisionar. Fallo listener no detiene núcleo; cleanup drena canales/access.
MEDIA en proceso cámara aún espera composición. Ver diseño CORE_COMPOSITION.

Recuperación compone preview solo opt-in en Desktop: cliente3 y tickets por slot
humano original, LocalCameraPlayback QObject único con receiver y cleanup fuera
de Qt, dialog tabla+vídeo sin otra captura. Poll50ms, margen RGB100ms y gate tras
trabajo Qt. Pending de Main incluye cleanup; lecturas/control no esperan ese
cleanup. IPC2 conserva default sin par socket/UID cámara separado. Core/cámara
runtime aún NO compuestos;4 E2E nativos sintéticos incluyen vista y reconexión.
DESKTOP_LOCAL_CAMERA_PREVIEW.md/CURRENT_STATE detallan evidencia/límites.

Desktop prepara LocalCameraControlClient explícito IPC3, manteniendo canal/token
originales y ticket efímero separado. LocalCameraReceiver valida endpoint/UID antes
de enviar ticket, framing puro/boot/scope/bytes y deadline original tras I/O y
native; un worker y un RGB máximo. LatestFrame conserva deadline incluso tras
take para retirar la copia Qt sin depender de nuevos frames o del decoder.
WHEP sin deadline no cambia. Codec canónico copiado en .deb, sin importar Edge.
Opt-in aún sin UI/config/CLI, ninguna captura ni servicio nuevos. Pruebas reales
Unix/PyAV con H264 sintético, no hardware. DESKTOP_LOCAL_CAMERA_RECEIVER.md.

Productor Unix MEDIA preparado en proceso cámara existente, port LocalPreview
sin I/O, cuatro streams acotados independientes, renovación500ms fuera de captura
y deadline original por cuadro. Reutiliza endpoint seguro, auth-client y captura
existentes; sin otra DB/captura/proceso ni composición CLI. Pruebas Linux de dos
UIDs/procesos reales con H264 sintético, sin red/dispositivos; no preview UI/HIL.
Ver DESKTOP_LOCAL_CAMERA_MEDIA_PRODUCER.md/CURRENT_STATE.

Framing MEDIA local puro preparado: header512 + prefix4 + AU<=2MiB, scope/boot
exactos y deadline absoluto monotónico (mismo host/namespace), sin secrets ni
arrival+TTL. No sockets, decoder/UI o captura compuestos; no acredita E2E1s.
Diseño DESKTOP_LOCAL_CAMERA_MEDIA_DESIGN.md/CURRENT_STATE detalla límites y pruebas.

Proceso cámara prepara UnixLocalCameraAuthClient async: un stream auth, cuatro
leases ligados a conexión, validación antes de enviar ticket, deadline desde
inicio de RPC250ms, cierre drenado y fallo cerrado/selectivo. Sin otra tarea,
password, media o dependencias. No compuesto; futuros adapters deben consultar
permiso por cuadro y borrar imagen al vencer. Diseño DESKTOP_LOCAL_CAMERA_AUTH_CLIENT.md.

Autorización cámara entre procesos: codec auth1 cerrado4KiB y adapter Unix
opcional en Core existente, sin media/login/control. UID de servicio separado
de humanos, SO_PEERCRED antes de crear tarea y una conexión de servicio gestiona
hasta4 leases fuera del cupo humano. IPC3 opt-in emite ticket desde MISMA sesión/
canal;1/2/versionado por conexión intactos. No composición/config/CLI ni clientes
nuevos activados. DESKTOP_LOCAL_CAMERA_AUTH_IPC.md/CURRENT_STATE detallan pruebas.

Permiso local de cámara preparado internamente (DEC-102): Core mantiene solo
referencia opaca a su sesión/canal original y cuatro capacidades efímeras hash;
ticket5s de un uso, lease<=1s y restante absoluto8h. Cámara no hereda el bearer
humano ni permiso de actuadores. Pendientes wire compatible/adapters Unix/media/
composición; sin nuevo listener activo, tablas o proceso. Diseño y evidencia en
DESKTOP_LOCAL_CAMERA_AUTH_DESIGN.md/CURRENT_STATE; no afirmar preview offline listo.

Actualizado:2026-11-08

CameraRuntime preparado para consumo continuo en run: consulta remota limitada
por monotónico/poll_seconds, idle/retry interrumpibles, parada y permisos
revalidados tras open/read. Captura poseída se conserva ante cleanup fallido.
Sin composición/activación ni otro proceso/tarea persistente. Pruebas/CI propias
en CURRENT_STATE y DESKTOP_CAMERA_RUNTIME_CADENCE.md; no es cámara E2E funcionando.

Preview local: decoder worker-only preparado, PyAV16.1.0 del extra existente a
RGBFrame/LatestFrame, no Qt/captura/red/IPC nuevos ni composición en UI. Cadena
Annex-B invalidada por secuencia o tiempo de captura (incluye drop pre-secuencia),
requiere SPS/PPS+IDR para recuperar. Stop cierra mailbox, nativo drena en worker.
Ver DESKTOP_LOCAL_CAMERA_DECODER.md/CURRENT_STATE para pruebas/CI y pendientes.

Transporte serial Linux preparado bajo port existente: pySerial configura FD,
os.write único/no bloqueante sin suspensión tras admisión; lector add_reader
por generación, lifecycle drenado. No compuesto ni hardware abierto; CLI sigue
fake/disabled. Dependencia3.5 coincide con Desktop. Ver diseño serial y contexto
para evidencia PTY/CI propia; no confundir con HIL/Jetson validado.

Retención de volumen compuesta localmente en SyncWorker existente: gate systemd
de solo lectura, contraste UTC/monotónico y retiro sin await bajo writer físico
desocupado, cuatro lotes/10s sin otra tarea raíz. No API/serial disponible o reloj
incierto puede posponer limpieza sin borrar pendientes. Sin despliegue/HIL.
Ver DESKTOP_RETENTION_RUNTIME.md y CURRENT_STATE para pruebas/CI reales.

Primitiva de volumen: revalidación+poda de telemetría confirmada vieja
en transacción única, marcadores/latest/evidencia intactos y no GC de comandos.
Consulta desde PK de muestras vivas evita barrer marcadores retirados. No
acredita UTC fiable/HIL por sí misma; no otra tarea/DB/servicio.
Ver DESKTOP_TELEMETRY_RETENTION_DESIGN.md y CURRENT_STATE para pruebas/CI propias.

SQLite16 prepara índice parcial de referencia original Smart Rule para proteger
telemetría antes de GC, con fallback de actor legacy. Plan read-only mantiene
últimas lecturas/runtime/intents/comandos sobrevivientes; hash/fechas individuales
revalidados. Sin nuevo proceso ni GC compuesto. Core12 intacto; rollback de índice
y lector15 rechazado. Evidencia/CI propias en CURRENT_STATE y diseño de retención.

SQLite15 añade solamente idx_telemetry_sensor_latest para últimas lecturas en
snapshots/reglas; mantiene consulta, filas y hashes. Sin GC ni nuevo servicio.
Upgrade transaccional14→15, fallo revierte índice/versión; lector14 rechaza15.
Core12 independiente intacto. Ver DESKTOP_TELEMETRY_LATEST_INDEX.md y CURRENT_STATE
para pruebas y publicación propias. Retención30d pendiente, nunca purgar pendientes.

Respuestas HTTP/feeds inválidas se distinguen de solicitud/cache local/corrupción:
RemoteProtocolViolation conserva rechazo cerrado y backoff automático, última
copia/pending/UUID idénticos y health degraded_remote hasta respuesta válida.
887 Edge/plataforma PASS, sin wire/esquema/worker nuevos. No capturar excepción
ProtocolViolation base en bloque. Base b9b6868 publicada/CI SUCCESS; fuente nueva
local hasta checkpoint/CI propia. Ver DESKTOP_REMOTE_PROTOCOL_BOUNDARY.md y
CURRENT_STATE. Retención30d todavía sin GC: no purgar prueba causal activa.

Fallos remotos permanentes contenidos localmente: API/bus cierran su adapter y
esperan intervención sin terminar serial/store/runner, sin reconexión automática
ni fallback. Sync/feeds conservan pendientes y health marca DEGRADED_REMOTE con
readiness local. Store/cleanup/bugs/conflicto/protocolo siguen críticos.877 Edge
por plataforma PASS, sin nuevas tareas/tablas/esquema. Composición4397c69 local;
Siguiente clasificación de respuesta remota inválida vs corrupción local. Ver
DESKTOP_REMOTE_FAILURE_ISOLATION.md y CURRENT_STATE para SHA/CI propios.

Composición local de calendarios verificada869 Edge por plataforma: misma tarea
smart-rule-feed para ambos catálogos, recepción UTC al terminar última página y
CommandRecoveryWorker existente llama al runner hasta1Hz monotónico, sin scans
solapados/tarea nueva. Runtime simulado continúa calendario con API caída y no
repite COMMAND al reiniciar. Sin ACK ficticio ni serial real. Auditoría siguiente:
aislar fallos remotos permanentes del núcleo local conservando StoreError visible.
Estado/SHA/CI en CURRENT_STATE; ver DESKTOP_CALENDAR_RUNTIME_COMPOSITION.md.

Historial de descartes por política preparado en MISMA Sync2/Core12/SQLite14.
Web8e1dc41 publicado/CI SUCCESS; productor Desktop local verificado856 Edge por
plataforma. Journal/cursor/ocurrencia/outbox atómicos, referencias originales con
recibos antes del LIMIT y recuperación indexada sin replay físico. No otro worker,
API/DB/migration ni recaptura de head/fecha/definición. Runner a6f5bed/ec22f3c
publicado/CI SUCCESS aún sin composición; siguiente feed/tick en worker existente.
C02 separado local sin despliegue. Ver DESKTOP_CALENDAR_POLICY_SYNC_DESIGN.md y
CURRENT_STATE para commit/CI vigente. A17/#27 abiertas; A19–A21 después de Desktop.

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

Corte vigente:3371dc1/69f58a3 PUBLICADOS; paquetes41639369277 SUCCESS y
Ecosystem41639369271 SUCCESS. Nueva unidad LOCAL061f6e0 separa captura y salidas en
CameraRuntime existente: port local autenticado por componer, demanda/publisher
remotos como dos tareas acotadas, un frame pendiente. API/relay lentos no bloquean
captura local; expiración/rotación solo retiran publicación remota. Cierre drena
captura/HTTP iniciado sin entregas tardías. No otro proceso/DB/listener/schema.
584 Edge Windows529/55 skips yLinux575/9 skips PASS. Falta transporte/decoder/
auth de preview Desktop y adapters reales. Perfil recibido:L4T36.4.7/ARM64 y
GStreamer1.20.3; faltan plugins/caps V4L2, no exigir encoder NVENC en Orin Nano. DESKTOP_LOCAL_CAMERA_FANOUT.md. Cortes inferiores históricos.

Último corte:14de0da/f873176 PUBLICADOS, Ecosystem41616991076 SUCCESS.
El temporizador causal/ancla durable y reglas por generación ya están publicados.
La unidad LOCAL3371dc1 compone control IPC v2 y Desktop en el mismo owner/
acceso/coordinador/store/escritor/socket y BackgroundCall, sin proceso/cola/DB
nuevos. V1 permanece read-only, versión fijada por canal y v2 con scope explícito.
Solo tres set_state reversibles; prioridad/resto y comando pendiente se leen sin
inventar reported_state. Timeout no reenvía: siguiente login explícito consulta
por UUID; rotar generación no expone comandos de la anterior. EOF antes de
admisión revoca; después se drena sin OFF. Desktop v2 requiere Edge actualizado,
sin degradar protocolo/repetir secretos. Solo serial fake disponible; sin
hardware/provisión/servicio Jetson ni schema nuevo (SQLite9/Core10).
DESKTOP_LOCAL_CONTROL_IPC.md detalla wire/lifecycle y evidencia. Falta su CI;
luego cámara local y calendarios, no deployment. Checkpoints inferiores históricos.

Estado vigente:41de50f/cb69547 PUBLICADOS. MQTT/HTTPS comparten el ingreso
fenced original y el único escritor protegido; v1 remoto no elude autoridad por
otro UUID. CI Web41605333478 y Ecosystem41605332878 SUCCESS. Ver CURRENT_STATE
y DESKTOP_FENCED_PHYSICAL_ADMISSION; los checkpoints inferiores son históricos.
Nueva unidad local interna prepara admisión manual autenticada en el mismo
coordinador/store/acceso de recuperación: actor del servicio, comprobación tras
cola, cadena causal/registro/hold/intento atómicos y recuperación solo QUERY.
Sin cambio en schema9/10, protocolo o IPC read-only. No compuesta/WRITE UI,
timer/devolución, deployment ni hardware por esta preparación. Ver
DESKTOP_LOCAL_AUTHENTICATED_ADMISSION.md. No interpretación de metadata como ACK.

Actualización local2026-10-25 (DEC-096): el mismo endpoint/batch Sync acepta
command.rejected con decisión original previa al despacho y snapshot central
inmutable; proyecta failed/expired sin evidencia física inventada. Core10 amplía
solo el CHECK del catálogo, conservando34 tablas/una vista. Fresh/upgrade temporales
verificados; ninguna DB persistente migrada. El contrato PHP/Python está preparado,
receptor/SQL y productor/recuperación Edge a7c6886 ya PUBLICADOS en MISMO
inbox/journal/outbox/Sync. Hora/precondición originales y
recibos por evento sobreviven reinicios; histórico sin publicación se recupera
con evidencia original, no con cabeza actual.470 Edge Windows/Linux/harness6 PASS.
CI40260138713 Web SUCCESS; Desktop40260167294 spine SUCCESS/global falla SOLO cuota.
LOCALb2a0907 prepara admisión/recovery fenced en mismo coordinador/escritor:
referencia original, guarda tras cola dentro de la tarea de I/O y commit atómico
antes de transporte. Tras intento incierto y autoridad inválida solo QUERY,
sin replay/ACK/rechazo inventado.495 Edge por Windows/Linux verificados.
MqttIntentIngress todavía no lo conecta: sigue received. No exclusión global
de bypass v1/legacy ni WRITE por esta preparación. Ver
DESKTOP_FENCED_PHYSICAL_ADMISSION.md. No activa escritor humano v2, timer,
IPC WRITE, adapter físico real ni handoff automático. Ver
DESKTOP_COMMAND_REJECTION_DESIGN.md y CURRENT_STATE para evidencia y límites.

Este documento separa estrictamente lo que existe de la arquitectura objetivo. Las flechas objetivo son conceptuales mientras no exista un contrato versionado. El inventario verificable de keys, estados y adaptaciones cross-repo vive en `CONTRACTS.md`.

**Destino offline aceptado, no implementado:** DEC-088 / #27 requiere que la
pantalla en Jetson conserve sensores actuales, estado/control seguro y cámara
local sin API/Internet, con recuperación propia limitada tras reiniciar offline.
Edge conserva ejecución autónoma y SQLite/sync; no se crea otro backend SaaS ni
se reintroduce serial en UI. Es excepción explícita a identidad online B, no
fallback silencioso a usuarios Core. Canal/provisión/seguridad/cámara local y
calendarios/HIL siguen pendientes; ver DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md.
Auditoría2026-10-23: DESKTOP_LOCAL_OFFLINE_DESIGN.md define IPC Unix aceptado
dentro de Jetson y reutiliza store/coordinador, sin otro backend. Identifica dependencia
central de órdenes preexistentes para Sync v1, separación de demanda local/
remota de cámara y calendario pendiente. DEC-091 aprueba el canal, no sus
parámetros ni activación.774f3e0 publicado añade DTOs/proyección pura read-only,
sin socket/UI/SQL; sensores requieren identidad+evidencia monotónica y UTC,
STATE v5 queda unverified por no conservar identidad física.208 Edge enumerados/
204 PASS/4 skips Windows/Linux sin red, evidencia de ese corte.
c4ce197 publicado conserva identidad física/edad de STATE mediante SQLite v6 y
cache monotónica del router, con upgrade/filas antiguas no verificadas.479f2a1
publicado difiere órdenes durante negociación, sin cambiar validación posterior.
227 enumerados/223 PASS/4 skips Windows/Linux; sin listener/UI offline ni HIL.
Perfil de recuperación DEC-092 Accepted, todavía sin activación.
72d6ee2 publicado solo añade probe sintético opt-in; no carga hashes en runtime/CI.
233 enumerados/229 PASS/4 skips Windows/Linux con tests del probe, no auth real.
8b83755 publicado implementa credencial/sesiones/intentos con SQLite v7 aditivo y
hasher por puerto, un worker acotado.263 enumerados/259 PASS/4 skips Windows/
Linux; scrypt real con SQLite temporal PASS ambos. Sin composition/IPC/UI ni
credenciales reales; conserva el único owner/store. Provisión OS pendiente.
95aeecf publicado conecta servicio/fuente a adapter Unix read-only con SO_PEERCRED,
allowlist, framing/recursos acotados y permisos/inode validados. Sin arranque
automático/cliente UI/provisión;290 enumerados:286 PASS/4 skips Linux root,
268 PASS/22 skips Windows (18 Linux-only). Detalle DESKTOP_LOCAL_READ_IPC.md.
e116de8 publicado añade cliente Desktop síncrono sin dependencia Edge/Qt/API/DB ni
activación Main. Comprueba también servidor/path/kernel UID antes del secreto,
valida DTOs6+6/correlación y cierra solo su conexión ante error/cancelación.
17 pruebas nuevas de cliente y5 IPC:19 focales con fronteras PASS Windows/Linux;
Edge295 enumerados:291 PASS/4 skips Linux root,268 PASS/27 skips Windows.
Sin polling propio/relogin automático/control físico; entrada UI todavía pendiente.
74f0d0b publicado conecta UI de recuperación explícita al mismo root de Main,
config no secreta opt-in, BackgroundCall/un slot y polling1s. Sin API configurada
pero con par local explícito no construye Core; error API nunca hace fallback.
Muestra6+6 con evidencia de respuesta, no ACK/control; cierre conserva Edge/otros
visores y drena su worker.143 regresiones enumeradas Windows142 PASS/1 skip,
Linux143 PASS; incluye Qt→IPC→Edge/store temporal. Sin activar servicio Edge,
provisión real/WRITE/cámara. Diseño/evidencia en DESKTOP_LOCAL_READ_IPC.md.

e8fa1e5 PUBLICADO compone opcionalmente ese canal en el owner Edge existente, sin
proceso/store/reader duplicado. Config par explícito de socket/UID; exige SQLite
privado y directorio IPC separado ya seguro. Sin credencial provisionada no
escucha ni crea cuenta. Endpoint fallido no detiene el cultivo ni reintenta bind;
cierre drena hash/canales antes de liberar DB/lock. Sin serial, solo evidencia
ausente/no verificada. Suite Edge313:281 PASS/32 skips Windows,309 PASS/4 skips
Linux root; no provisión administrativa/deployment ni pyserial físico activados.
CI de UI9f7c28e pasó verificaciones nativas/ecosystem, cuota bloquea artifacts.

93f959b PUBLICADO prepara alta/rotación interna, con generación esperada, un worker
compartido con login y transacción/auditoría atómicas. No endpoint administrativo,
autoridad OS/CLI o cambio de SQLite v7. Edge330 enumerados Windows/Linux y
scrypt real/DB temporal PASS ambos. Autoridad sudo/UID0 aceptada DEC-093; contrato/
TTY/canal administrativo separado097d9a2 PUBLICADOS, no desplegados.
Opt-in separado root-only: directorio0700/socket0600, un cliente y frames/deadlines
acotados. CLI verifica servicio antes de frase oculta en TTY; mismo acceso/worker/
store para crear/rotar y lectores. Edge353 enumerados Windows/Linux PASS con
skips previstos; CLI/IPC/scrypt temporal Linux PASS. No configuración/credencial
real, control local, calendario/cámara ni serial físico por esta implementación.

DEC-094 autoriza preparar registro de hechos locales sin volver a ejecutarlos.
Web591f9f9/Desktop5527208 PUBLICADOS definen contrato/validadores puros UUID/actor,
digests y recibo separado de ACK. Desktopd92f07c/Webc3a538a PUBLICADOS preparan Core v8
aditivo y exclusión por origen del feed/MQTT/selector Core, con recibo inmutable.
Fresh/upgrade temporales verificados. Web66b1333 PUBLICADO añade endpoint en misma API,
auth Edge/site/device antes de duplicados y orden histórica+recibo atómicos;
sin MQTT/desired/ACK.35 HTTP/5 MariaDB por plataforma y harness Python/PHP3 PASS.
Desktopb9a11f0 PUBLICADO guarda cuerpo/actor originales y sitio en el payload
idempotente de command_inbox antes de I/O, sin otra tabla/migración (SQLite v7).
Reglas aportan UUID/versión/evidencia; no backfill ni traslado de historia a otro
sitio/dispositivo.377 casos Edge Windows/Linux con skips previstos verifican
rollback, reinicio y fronteras previas. ecc259d LOCAL integra registro y recibo
durable con Sync/HTTPS existentes: SQLite Edge v8 añade enlace nullable en outbox
para retener solo resultados dependientes antes de LIMIT, sin tabla/worker nuevo.
397 Edge Windows/Linux y harness real4 PASS; no serial/COMMAND por registrar.
Sin DB real, deployment ni WRITE manual habilitados; DESKTOP_LOCAL_COMMAND_STORAGE.md.
El despliegue Web nuevo
requiere Core v8 explícito antes de activarlo, no migración automática.

## A. CURRENT ARCHITECTURE

**Cuentas online B:** política aceptada DEC-089, no otro backend/login. Web
abf4922 publicado comparte bajas lógicas/último administrador y aprobación con
membresía explícita entre entradas Blade; conexión auth, no Core. Schema y
perfil propios publicados en Web df73bfc: columnas nullable sin
inferir nombres, GET/PATCH profile y PUT password sobre Sanctum existente,
ETag UUID:versión, reglas compartidas y revocación transaccional. Gestión API
administrativa fc619d7 publicada: GET lista/UUID y POST alta con grant
atómico en auth; comprobante mínimo sin payload/password fingerprints, repeat
completado409+Location sin reescribir credenciales. Scopes solo admin y frontera
de sitio explícita.4786844 publicado añade edición/estado/baja lógica/reset de OTRA
cuenta con versión fuerte y servicios compartidos. Sin nuevo schema/cambio de
rol/reset propio; revocación transaccional, último admin y token revalidados
bajo bloqueo. CI propia39727051115 verde ambos intento1:402 Laravel/10 MariaDB/
20 frontend. Consumidor Desktop342c93c publicado con5d500de usa la misma APIHumanSession con
DTO/versiones, GET por página y nueve operaciones, perfil con scope fijo para
ambos roles sin abrir administración al operador. Sin retry/persistencia/Qt;
password propia confirmada/incierta desprende solo su generación.670 regresiones
API/vistas Windows/Linux PASS. CI propia39747876073 FAILURE ambos solo cuota
uploader,1910/1865 UI/API ejecutadas PASS+11 omitidas/job; sin verde integral.
4ae3648 publicado con12a2ad3 prepara owner/controller de aplicación y single-use attempt:
BackgroundCall existente, mismo slot WRITE+READ automático, secretos liberados
antes de readback/si no comenzó al cerrar. No aborta WRITE iniciado ni promete
rollback; no replay ni prueba de password por GET. Guardas de generación/actor/
cliente/sitio y aviso de relogin propio, sin entregarlo a otra sesión.
708 regresiones Windows/Linux PASS sin skips. CI39854211919 FAILURE ambos solo
cuota uploader; pruebas ejecutadas PASS, sin verde integral.
16b78f6 publicado condd476fa conecta SettingsDialog existente al owner opcional: GET/PATCH perfil
versionado, refresh automático al guardar/conflicto y poll15s visible; preserva
borradores/versiones, nombres legacy y QSettings local. Hide descarta entrega,
no WRITE iniciado; guards contexto y destrucción reentrante.847 regresiones y24
finales por Windows/Linux PASS. CI39857630592 FAILURE ambos solo cuota uploader;
pruebas/runtime ejecutados PASS, sin verde integral.
8d7b592 publicado con918a46d conecta Usuarios existente al mismo owner/sesión: páginas50 con
búsqueda/rol/cursor server-side, timer15s y refresco automático tras mutación,
sin replay ni adoptar email. Alta/PATCH/baja/reset de OTRA cuenta usan formularios
existentes, UUID/ETag y permisos admin; reset explícito separado del guardado.
Hide libera entrega/payload pendiente, no WRITE iniciado.35 nuevas+guarda CI;
881 regresiones y70 finales Windows/Linux PASS sin skips. CI39867051872 sobre
918a46d FAILURE ambos solo cuota uploader; suites/runtime ejecutados PASS,
sin verde integral. e020d77 publicado con8a9543b/4265613 completa password propio en Mi cuenta, página
interna actual+nueva/confirmación sobre mismo controller/sesión, PUT versionado
sin PATCH implícito ni reset admin propio. Confirmado/incierto exige login normal
solo para su generación, aviso sin credenciales;422 conserva sesión/borrador.
Cierre no aborta HTTP iniciado; secretos sin persistencia ni replay.17 nuevas,
902 regresiones y195 finales Windows/Linux PASS sin skips; render Linux120%
inspeccionado. Main/cámara/cierre/DEC-088 pendientes; no inferencia Core, backfill,
executor/cache/DB. Root futuro retiene owner/espera busy y consume relogin.
Ver DESKTOP_API_ACCOUNTS_AUDIT.md.

Auditoría Main2026-10-23: no es un cambio de formulario aislado. Historial/PDF
tenía solo DB directa; e1504da prepara fuente API opcional y conserva coordinador
PDF existente, todavía sin inyección Main. Cámara legacy posee otro login/grant cuya
expiración cierra identidad, mientras preview API está bloqueado. Main inicia
runtime/tick Core y Home no inyecta los puertos. Push autorizado hasta2e91119
cumplido; CI39971990580 build/runtime PASS ambos, sin repetir segfault Qt ARM
del corte3b8036e. Run FAILURE solo cuota uploader; no se activó Main API ni se
afirma CI verde integral. Spine39971990571 falló4 contratos por pin Web antiguo;
b37e404 publicado alinea SHA Webde771ea/Mobile196229b y su spine39988987270 pasa
la verificación funcional; falla solo la subida de evidencia por cuota.
DEC-090 aceptada2026-10-23 separa cerrar UI de apagar cultivo en B: logout/exit
no pide seis OFF; corta admisión y espera lo iniciado, vídeo/identidad se
desconectan. Autonomía Edge y acción explícita autorizada de apagado aún por
implementar/verificar. Core legacy no cambia por este registro. No inventar
service principal ni usar token revocado; ver CTRL-01 §7.
Historial API: worker recorre páginas100 y proyecta periodos/promedios desde la
misma observación, sin SQL; refresco60s visible y PDF del clic independiente.
Ausencias sin cero ficticio; contexto API/token opaco antes de admisión.1203
regresiones y179 finales Windows/Linux PASS sin skips en su corte.3132ded publicado
evita QObject parcial al rechazar composición y retira owners de tests antes
de temas;56 focales Windows/Linux y1981 principal Linux PASS. Runtime ARM nativo
posterior PASS; no atribuir causa definitiva al segfault por un run. O(N), no
snapshot transaccional ni carga productiva acreditada. Webde771ea/Mobile196229b
publicados alinean objeto vacío de feed/schema/parser, sin cambiar ingestión.
415 Laravel ambos/85 Mobile lint+build y169 Windows/163 Linux consumidores PASS;
ver DESKTOP_API_HISTORY.md. Coordinación Main y aceptación real pendientes.

DEC-090 también exige fuente de cámara independiente de UI. Web d45ebbc publicado
asocia grants API nuevos a familia auth y hace logout selectivo, conservando
SCADA cookie/otras familias de la cuenta; revocación global sigue global. Campo
nullable/indexado no migra ownership histórico: requiere migration y drenaje
antes de activar, no aplicados realmente.411 Laravel/12 MariaDB por plataforma
PASS; CI39972003927 verde ambos. Edge14 tests cámara PASS con fakes; su entrada
aún solo check/self-test,
sin pipeline captura/WHIP real compuesto ni servicio instalado. UI independiente
no equivale a continuidad de vídeo físicamente verificada. Ver Web
docs/CAMERA_CLIENT_LIFECYCLE.md y matriz A10.

a8e1475 publicado prepara owner playback en la identidad humana existente:
APICameraPlayback reutiliza transporte/config/sesión; crea/cierra solo su grant,
sin segundo login ni logout por expiry de media. Generaciones/contexto impiden
adopción por otro usuario; API401 real conserva invalidación auth. El controller
Qt existente pertenece a QApplication en modo compartido; busy/close_admission
y limpieza worker esperan receiver/API, no se destruyen con la vista. Summary
acepta puerto solo para la misma sesión y abre fullscreen sin credenciales;
sin puerto no activa sidecar Core.345 regresiones+125 finales Windows/Linux PASS.
Spine39988987270 de b37e404 pasa6 unidades funcionales; run falla solo cuota.
Web39988963062/Mobile39988975138 verdes; NO cubren a8e1475. Su propia
CI39995850506 de bb56101 pasa AMD64 runtime/tests (uploader cuota), pero ARM64
termina139 al sustituir stylesheet global. Reproducción aislada Windows/Linux
identifica liberación de ventanas cíclicas durante callbacks del repolish nativo.
5abc2c0 publicado retiene temporalmente wrappers allWidgets antes de toda
mutación global; no otro owner/registro permanente ni desactivar GC. Prueba
verifica liberación posterior;64 focales Windows y2034 enumerados Linux
(11 omitidos, mismo orden106 módulos CI) PASS. Su CI39998633550 de1dcf84b pasa
build/runtime/lifecycle ambos,2087/2034 enumerados (11 omitidos/job), prueba
repolish ambos y36 media ARM64; solo falla uploader/cuota. No Jetson físico.

4d8617d publicado compone opcionalmente HomeView con HomeAPIPorts, un agrupador de
puertos existentes sobre la misma APIHumanSession, no otro runtime/executor.
Todos los dominios accesibles y Mi cuenta usan sus fuentes/controllers API;
rol del servidor, sin ProfileService/SQL fallback ni UUID→ID Core. Home exige
root API/PDF compatibles antes de QWidget y conserva contexto para no abrir
formularios o cerrar otra sesión. READ/timers se retiran aun sin showEvent;
espera de owners/READ/PDF/media/frames modales propios antes de destruir Home.
Avisos pertenece a Home aun sin modal. Controller Cultivos mantiene busy
durante entrega y cierra admisión como los demás owners. Factory sin HTTP/TLS,
mutaciones iniciadas sin abort/retry, captura Edge no pertenece a la vista.
487 finales Windows/Linux PASS sin omisiones;16+2 pruebas nuevas. Dos timeouts
Linux anteriores de READ en editor no concluyentes, añadidos diagnósticos sin
ampliar espera. CI propia40019922356 de fc804a1 pasa runtime/tests AMD64/ARM64,
2105/2052 enumerados (11 omitidos/job) y36 media ARM64; fallo solo uploader/cuota.
El caso de READ inicial pasa ambos, no prueba causa corregida del intermitente.

Main API8cc27c2 publicado2026-10-23: configuración común explícita
selecciona APIAuthenticationWindow, CA/login en workers y Home con la misma
sesión humana. Development no omite auth; fallo API no cae en Core. Sin ajustes
compartidos conserva entrada legacy anterior, no satisface B/offline. PDF usa
coordinador existente/token opaco por login. Cierre corta admisión, descarta
runnables aún no reclamados y espera READ/WRITE/PDF/media/modales; luego cleanup
de su familia humana y retorno a login/exit, sin seis OFF ni parar fuente Edge.
No otro executor/runtime/DB/scheduler. CI40024818286 de5085ea2 runtime/tests
ambos PASS, falla solo cuota uploader. cc29cd4 publicado enlaza recuperación Web y
valida7 casos con HTTPS/Laravel/Core v7 temporales, sin simular endpoints. No
otro API ni desplegar el harness: soporte solo tests, fuera del .deb. Configuración
real sin cambiar; autonomía/offline/streaming y aceptación operativa pendientes. Detalle
DESKTOP_API_MAIN.md; CURRENT_STATE conserva evidencia y commits del corte.
Su CI40037547116 sobre0e48062 pasa ejecución2136/2083 enumerados (11 omitidos
por job) y falla solo cuota uploader; no verde integral ni media AMD64 nueva.

### Aplicaciones y datos actuales

DEC-086 acepta B: Desktop debe usar la misma identidad humana API que Web y
Mobile, sin segundo login. Base3ae8d96 publicada conceb16f6/CI39333789520 verde
ambos: cliente HTTPS/auth y APIHumanSession reutilizados por cámara.
cf45fc1 prepara formulario/controlador login en worker sin modificar Main,
publicado con53473c5/CI39335746128 verde ambos intento1. Adapter posterior
a5c0c2f prepara cinco GET de catálogos con sesión compartida/DTO sin IDs Core,
publicado con3e6a080/CI39339937955 verde ambos intento1 (1411/1366 UI/API,
2 skips OpenAPI cada uno). Sucesor c30c98f prepara ciclos/ciclo activo y
telemetría en páginas explícitas;216 finales por plataforma y27 Laravel memoria
PASS, publicado con cbcc761/CI39341538846 verde ambos intento1 (1440/1395 UI/API,
3 skips OpenAPI cada uno). No cubre la extensión Web posterior.
Extensión aditiva Web4cbe5a8 expone POST crop-selection reutilizando la
transacción selectCrop y la idempotencia Core existentes, en vez de dos HTTP
independientes. Publicada/CI39343204713 verde backend/frontend intento1,245
Laravel/20 Node/audits/build.8370c18 publicado con8720cff/CI39388894150 verde
ambos intento1,1470/1425 UI/API (3 skips OpenAPI/job), prepara consumidor con sesión
compartida: WRITE administrativa serializada, POST único+GET activo automático,
resultado incierto distinto de confirmado y controller de proceso con red fuera
de Qt.247 Windows/Linux finales PASS en su corte. No DB/
fallback/Qt en servicio, pager UI ni cambio de actualización automática.
Web874339c/Desktopd6b973c publicados con2a9b55c preparan GET telemetry/summary y
APIMonitoringSource para las tres vistas, misma API/sesión: últimos por sensor,
AVG SQL de todo el historial y10 recientes globales, sin recorrer páginas.
Snapshots frozen con claves/UUID, fechas originales y ausencia distinta de cero;
rangos faltantes None, sin IDs numéricos ni fallback DB. Respuesta acotada NO
implica coste SQL constante/snapshot atómico. Recent nuevo permite all-missing
readings={}; contrato del feed antiguo/ingesta/Mobile no se altera.257 Laravel/
2676 aserciones y268 Desktop por plataforma PASS en su corte. Propias CI
39390425777 Web y39390426376 Desktop verdes ambos intento1 (1490/1445 UI/API,
4 OpenAPI skips/job).91e871c publicado con d567256 conecta api_source opcional en
Inicio/Sensores/Hortalizas/modal de sensor, con workers y timers existentes,
contexto antes de encolar y sin fallback Core. Renderer acepta datos API sin
consulta SQL; API missing no es barra0. Selección comparte controller de proceso,
POST único+GET, key signal separado de ID Core.3db1c52 publicado permite reintentar
render fallido por timer incluso con datos iguales;438 Windows/Linux PASS.
Sin fuente API se conserva ruta Core; Main aún NO inyecta API. En la ruta API
opcional la cámara no abre el sidecar/login antiguo; owner compartido pendiente
de integración Main. Propia CI39393262684 sobre d567256 SUCCESS ambos intento1,
1524/1479 UI/API (4 OpenAPI skips/job),34 nuevas vistas por job/27 media ambos.
Sucesor c13674d publicado con6fb5f99 añade Actuadores/características API opcionales, solo
GET catalog con guardas de sesión/config y worker, sin actor/repositorio/gateway
Core. Timer5s existente refresca página/modal y recupera fallos/vacío; ocultar
o cambiar sesión descarta presentación. Deseado/reportado/null/disponibilidad
separados; API disponible no es Edge conectado/ACK. Comandos/dosis explícitamente
inhabilitados en esa rama aunque padre tenga controller Core: ports WRITE aún
pendientes, no doble intención ni conversión ml→tiempo.521 Windows/Linux PASS,
21 Qt+2 source nuevos; propia CI39394992650 SUCCESS ambos intento1 sobre6fb5f99,
1547/1502 UI/API (4 OpenAPI skips/job),21 Qt Actuadores por job/27 media ambos.
Nuevo c7d5941 publicado conff38b18 prepara APIControl manual: POST202 único commands/dosing y
GET por UUID, misma sesión/rol/scopes/sitio, sin retry ni DB/Qt/gateway Core.
Confirmación de registro API != ejecución física, GET no borra incertidumbre;
DTO conserva evidencia/null/cero y descarta diagnóstico libre del backend.
Dosis decimal(10,3) sin redondeo/conversión ml→tiempo, expires_at UTC explícito
sin TTL nuevo inferido.411 focalizadas por plataforma Windows/Linux y8 Laravel
memoria PASS; propia CI39396289732 SUCCESS ambos intento1 sobreff38b18,
1571/1526 UI/API (5 OpenAPI skips/job), consumidor23 ejecutadas+1 omitida/job.
a811ab3 publicado conabdca0f prepara APIControlController con owner aplicación y un worker
para commands Y dosing. Busy conserva turno hasta I/O/reconciliación/entrega Qt,
también durante señales; doble clic no encola/reemplaza. Desprender vista no
aborta escritura/login. Guardas de generación/UUID/config y textos fijos, sin
ACK fingido ni retry. close_admission solo impide nuevas solicitudes: root aún
debe invalidar sesión/esperar busy/coordinar salida, no SAFE_OFF nuevo.434
focalizadas Windows/Linux PASS en su corte; propia CI39397734807 SUCCESS ambos
intento1 sobreabdca0f,1593/1548 UI/API (5 OpenAPI skips/job),22 controller por job.
73a23fc publicado cona58ef69 conecta writer opcional en ActuatorView/modal dosis, misma sesión
que source, UI/scopes/admin y autoridad revalidada por worker/servidor. Sin
controller sigue lectura, sin fallback/actor/servicio Core. Un slot compartido,
POST único+GET, consultas automáticas sin nuevo timer/cache ni WRITE retry;
READ previo no pisa reconciliación. Modal resuelve nutriente por catálogo API,
bomba y asociación activas/únicas, ml decimal(10,3) sin redondeo ni ms. Vigencia
manual5min coincide con Web CoreScadaControlGateway auditado, no duración física.
Guardas de página/identidad/señales reentrantes; cerrar formulario desprende UI,
no el trabajo o login de proceso.26 Qt+2 helper/1 guarda nuevos;480 focalizadas
Windows/Linux PASS sin skips locales, compile7/pip check/diff PASS. Propia
CI39490648627 FAILURE ambos intento1 por cuota uploader:1621/1576 UI/API PASS,
5 OpenAPI skips/job,26 vistas nuevas/job; media27 ARM64 PASS/media amd64 SKIPPED.
No CI integral verde. Sin cambio Main,
contrato Web/Mobile/schema/deps/hardware. Fuente sin API mantiene Core actual.
Main y las vistas creadas por él todavía usan Core;
no una sesión global API ni migración de dominio completa. Estado y alcance
finito en DESKTOP_API_IDENTITY_MIGRATION.md. El diagrama inferior describe la
ruta actual, no el destino ya implementado. Producción conserva Disabled.

7e309aa publicado conf300aeb prepara tres lecturas Automation humanas sobre API existente,
misma sesión/UUID/versión con DTO frozen/discriminados, sin ID Core, cálculo
de horarios ni WRITE. Páginas explícitas, no listado completo ni pager UI nuevo.
345 focalizadas Windows/Linux y6 Laravel memoria PASS en su corte. Propia
CI39493320734 FAILURE ambos intento1 por cuota uploader,1646/1601 UI/API PASS
(6 skips OpenAPI/job), media27 ARM64 PASS/media amd64 SKIPPED. Limpieza autorizada
de95 .deb/6.72GB cumplida;94 artifacts restantes intactos, sin más borrados ni
uploader desactivado. Subidas aún rechazadas; recálculo según log, no CI verde.
DESKTOP_API_AUTOMATION_AUDIT.md distingue CRUD Automation existente
de CRUD humano Smart Rules originalmente ausente, ejecución global sin filtro/snapshot y
feed/runner de calendarios Edge pendientes. is_enabled no acredita autonomía;
next_run_at null se conserva. No segundo scheduler ni cambio de DEC-035/082.

Web0fda12f publicado añade el contrato humano Smart Rules aceptado2026-10-21:
5 operaciones en la API existente/scopes automation:read/write sobre smart_rules
Core v7, sin migración/otra persistencia. Siempre crear pausada; PATCH/DELETE
solo pausadas con If-Match/lock/version, activa409/stale412, decimales strings
exactos y actor Core null. Feed/schema Edge intactos, sin comandos ni enable.
297 Laravel+3 MariaDB reales PASS locales; propia CI39658334073 SUCCESS
backend/frontend intento1:297 Laravel/2965 aserciones,20 Node/audits/build PASS.
Las3 Core reales no corren en CI standalone. Desktopb6d3083/99eb7e7 docs publicados
sin run nuevo en99eb7e7. Consumidor b8ffcbf publicado con7f58485 usa misma APIHumanSession, DTO Decimal,
una página explícita/GET por UUID y create pausada/PATCH/DELETE versionados,
WRITE único+GET separado sin retry ni falsa confirmación física.387 Windows/
Linux focalizadas PASS, sin DB/hardware. No nueva API/session/scheduler/Core
fallback. Propia CI39664964900 FAILURE ambos intento1 SOLO cuota uploader,
1772/1727 UI/API ejecutadas PASS+9 omitidas/job, scripts31 amd64/media27 ARM64
PASS; media amd64 SKIPPED, sin CI verde integral ni nuevos borrados/reruns.
6e685ea publicado con3e9efe6 prepara controller heredando lifecycle existente con hooks de
dominio y fuente completa/catálogos/DTO frozen.455 Windows/Linux PASS sin skips,
sin DB/contratos/Edge nuevos. Propia CI39689732207 FAILURE ambos intento1 SOLO
cuota uploader:1804/1759 UI/API ejecutadas PASS+9 omitidas/job,32 nuevas/job;
scripts32 amd64/media27 ARM64 PASS, media amd64 SKIPPED. No verde integral.
e7c90a5 publicado con4ad81db conecta UI opcional reutilizando el lifecycle API de Automation,
mismo login/timer/workers y editor con texto decimal exacto, sin Core/fallback
en esa rama.477 Windows/Linux finales PASS, sin enable/pause ni nuevo backend.
Propia CI39691397787 FAILURE ambos SOLO cuota uploader,1821/1776 ejecutadas
PASS+9 omitidas/job; media amd64 SKIPPED. Main sigue Core: B no finalizada ni
DEC-088 offline implementada. APIAlerts203c141 publicado con59a8ff6 prepara GET paginado y
ACK humano sobre misma sesión/API; permiso fijo de revisión para operador/admin
sin abrir WRITE administrativo. Sin actor Core, resolución, retry o GET UUID
inexistente.677 Windows/Linux PASS. Propia CI39696266972 FAILURE ambos SOLO
cuota uploader,1846/1801 ejecutadas PASS+10 omitidas/job; media amd64 SKIPPED.
d6f677c publicado con4d81286 conecta panel Avisos opcional al mismo API/identidad mediante
owner de aplicación con BackgroundCall y reader/timer15s existentes. Páginas100
explícitas, filtros servidor, conteos de página, READ posterior sin retry POST.
Sin Core/lease local, Main nuevo ni resolución/ACK físico.710 Windows/Linux
PASS sin skips; sin aceptación offline o root API ya activo. Ver
DESKTOP_API_ALERTS_AUDIT.md para contrato/evidencia/límite de incertidumbre.
Propia CI39697606288 FAILURE ambos SOLO cuota uploader,1878/1833 ejecutadas
PASS+10 omitidas/job; media amd64 SKIPPED. Auditoría posterior de cuentas en
DESKTOP_API_ACCOUNTS_AUDIT.md: API sin gestión/perfil/password, Web sin campos
personales equivalentes y bajas/provisión distintas de Desktop. Solo propuesta
documentada, NO runtime nuevo ni decisiones funcionales aceptadas por inferencia.
Apariencia sigue local; no otro backend ni sincronizador de preferencias.

d36da49 publicado conc558d5d extiende ese mismo consumidor con create/update de definiciones,
no otra API/backend: POST201 con UUID e Idempotency-Key distintos, create
pausado/version1; PATCH200 con If-Match entero fuerte/version+1. Transporte
clasifica412 como version_conflict. Misma APIHumanSession revalida admin/scopes/
sitio y generación, input JSON desligado antes de auth/I/O. Un WRITE y GET
automático por UUID; registered y current separados porque otro cliente puede
editar entre ambas respuestas. GET coincidente no convierte timeout en éxito
ni repite WRITE. Invalidación conserva clasificación pero descarta payload de
cuenta.24 nuevas+guarda CI,410 focalizadas Windows/Linux y6 Laravel/33 aserciones
memoria PASS; compile4/pip check/diff PASS. No enable/delete, scheduler, Qt,
fallback DB/Core, controller/vistas/Main nuevos ni ejecución física. Su CI
propia39495437655 FAILURE ambos intento1 por cuota uploader,1670/1625 UI/API
PASS (7 skips OpenAPI/job), scripts27 amd64/media27 ARM64 PASS; media amd64
SKIPPED tras uploader. No CI verde ni nuevos borrados/reintentos.

76539fb publicado con053f828 prepara APIAutomationController parentado a QApplication con
BackgroundCall existente, un slot create/update y busy hasta entrega Qt. JSON
desligado antes de encolar, misma API/sesión/generación; callable sin QWidget.
Desprender formulario no cancela WRITE/GET/login; close_admission idempotente no
es logout/OFF y exige futura barrera root. Revalidación tras señales descarta
payload de cuenta/sitio anterior; no retry/overwrite tras412/timeout.19 nuevas
+guarda CI,430 focalizadas Windows/Linux PASS, compile3/pip check/diff PASS.
No wiring UI/Main, enable/delete/scheduler ni cambios de contrato/DB/hardware.
Propia CI39500819490 FAILURE ambos intento1 por cuota uploader:1689/1644 UI/API
PASS (7 skips OpenAPI/job), scripts28 amd64/media27 ARM64 PASS; media amd64
SKIPPED tras uploader. No CI verde ni nuevos borrados/reruns.

f6fa780 publicado con26529ea inyecta fuente/controller opcionales en AutomationView/editor
existentes, misma sesión; sin servicios/repositorios/actor Core en ruta API.
Source drena cursores completos fuera de Qt antes de render, fallo tardío o
duplicados no dan lista parcial. Coste/memoria O(N), conteos consultados no
snapshot atómico ni agregado backend, sin pager/cache/spool nuevo. Reutiliza
timer15s y modales; create pausada y PATCH de campos cambiados/versionado,
ml3 decimales/segundos/zona y subsegundos no editados preservados. READ se
recupera por timer, no WRITE retry; ocultar no aborta writer/login de proceso.
Acciones no portadas bloqueadas también en métodos, no fallback Core. Main
permanece Core; no ejecución de horarios/Edge nuevos.19 nuevas+guarda CI,
654 focalizadas Windows/Linux,96 finales y19 posteriores PASS, compile5/pip
check/diff PASS. Propia CI39509710857 FAILURE ambos intento1 por cuota uploader:
1708/1663 UI/API PASS (7 skips/job), scripts29 amd64/media27 ARM64 PASS; media
amd64 SKIPPED tras uploader. Sin CI verde ni nuevos borrados/reruns.

Web2256351 publicado amplía el GET humano automation-executions: rule_uuid opcional
filtra antes de paginar y projection=history opt-in añade la acción guardada
en cada ejecución (no la regla actual). Default lean anterior intacto, no
esquema nuevo; IDs de la ejecución resuelven keys, no nombres históricos.
Cursores nuevos ligados a recurso/sitio Core/regla/proyección. Desktop5135638
publicado conbf3ab65 consume esa proyección con misma sesión, DTO frozen/página explícita y
guardas; sin modal/Main en ese corte.13 nuevas+guarda CI,406 Windows/Linux y262 Laravel
memoria PASS; contrato OpenAPI aditivo, Mobile sin cambios. Propias CI: Web
39512254928 backend SUCCESS262/2736, frontend FAILURE npm audit2 high;
Desktop39512267271 FAILURE ambos por cuota uploader,1721/1676 UI/API PASS
(8 skips/job), scripts30 amd64/media27 ARM64 PASS; media amd64 SKIPPED.
Sucesor88a370c publicado con4d38cd9 conecta modal a esa API fuera de Qt: límite anterior200
explícito, regla por UUID/acción almacenada, sin leer definición/catálogo actual;
timer15s existente recupera READ/render y datos iguales conservan tabla. Guardas
previas de sesión/cierre/reopen; operator también lee sin writer.12 nuevas,
480 Windows/Linux PASS; sin Main/ejecución/hardware. Webbc289da publicado aplica
solo dos parches compatibles del lock para el audit, sin nueva arquitectura.
Propia CI Web39569533585 SUCCESS ambos intento1 (262 Laravel/2736 aserciones,
20 Node/audits/build); Desktop39569554043 FAILURE cuota uploader ambos,
1733/1688 UI/API PASS (8 skips/job), scripts30 amd64/media27 ARM64 PASS;
media amd64 SKIPPED. No verde integral ni nuevos borrados/reruns.
3f86568 LOCAL reutiliza POST/create para duplicación pausada de definición
seleccionada con nuevo UUID; original intacto. DELETE/If-Match/204 usa mismo
worker/controller/sesión, confirmación actual y READ automático, sin retry ni
404/lista vacía como prueba de borrado tras timeout. Lógico != cancelación
física, historial conservado.496 Windows/Linux PASS; sin Main/enable/backend
nuevo/DB/hardware. Push/CI propios pendientes.

Desktop integra localmente un único ApplicationControlRuntime/ControlController/
ControlExecutor de proceso. Main y Views ya no poseen el gateway activo ni otro
Automation Engine: comandos/dosis/recovery/tick/OFF/suscripción/ingestión/close
usan recursos Core frescos dentro del owner afín. READ/reconciliación se ejecuta
en workers separados sin conexiones compartidas, y Qt espera visiblemente hasta
shutdown_ready/join/drenaje. Producción sigue Disabled, DEV Simulated; no cambia
SQL/contrato ni se activa transporte/hardware. Wiring4ed09a8 publicado con28b56be,
propia CI39089540692 SUCCESS ambos intento1. ACK humano de avisos migrado/publicado
a worker fresco retenido por proceso; no declarar PERF-01 global completo.
Diagnóstico periódico e9f344a publicado cona38b2ab, propia CI39107628390 verde
ambos intento1. Preparación AlertTickController/Job publicada condd926e4 y propia
CI39109315217 SUCCESS ambos intento1. Wiring9a23814 publicado conefe8bfa y propia
CI39112802554 SUCCESS ambos intento1 selecciona ese owner
en Main, crea servicio/recursos frescos en worker y espera su join. Lease común
excluye tick/ACK humano, con tokens exactos y revalidación tras señales. Barrera
compuesta de proceso espera control/READ Y avisos, también en finally/bloqueo de
instancia. Recuperación no borra resultados ambiguos anteriores. No cambio de
dominio/SQL/transporte. Extensión e22e0f9 de ACK usa request/result frozen,
lease/job hasta join/entrega, contexto exacto y avisos ligados a generación READ;
la vista no abandona WRITE al destruirse. Publicada con77e785b, propia
CI39144022656 SUCCESS amd64/ARM64 intento1. Auditoría residual Historial sin
runtime nuevo publicada7387481: DESKTOP_HISTORY_RESIDUAL_AUDIT.md. Sucesor
70ab7c3 publicado con2d8ce87 implementa dibujo cooperativo Qt en cuatro pasos, con contexto/
single-flight/cache y errores guardados, sin figuras en worker.293 finales por
perfil Windows/Linux PASS; propia CI39147802369 SUCCESS ambos intento1.
En el corte previo, rename final activo seguía Qt, snapshot completo en memoria. DEC-084 Accepted:
job PDF puro af9cb77 PUBLICADO con0119da5/cac269b, propia CI39150496148 SUCCESS
ambos intento1,1208/1163 UI/API. Admisión single-use/rename worker/resultado retenido
hasta join, sin Qt/DB; DESKTOP_HISTORY_PDF_JOB.md. Coordinador posterior92a0fb0
preparado con reserva previa al selector/contexto exacto/entrega antiobsoleta y
cierre del componente: DESKTOP_HISTORY_PDF_CONTROLLER.md. Publicado cone256be6,
propia CI39152302086 SUCCESS ambos intento1,1246/1201 UI/API. Wiring activo
39cb56c publicado conda07c43 selecciona UNA instancia desde ApplicationControlRuntime/Main,
HistoryView diferida usa reserva/selector/contexto/permiso/worker; READ incluye
token de sesión emitido. Barrera normal/finally compone PDF Y control/READ Y avisos,
con bloqueo de instancia hasta join. No Qt rename en esa ruta; standalone se
preserva.31 nuevas y391 finales por perfil Windows/Linux PASS; propia
CI39176573535 SUCCESS ambos intento1,1277/1232 UI/API, sin heredar CI de preparación.
DESKTOP_HISTORY_PDF_RUNTIME.md. Auditoría130df9a de retención activa
no cambia runtime: ocho guardas nuevas/226 finales por perfil Windows/Linux PASS,
cache de tres canvases reutilizada y periodos/figuras liberables según contexto.
No prueba global de ausencia de fugas/RSS; DESKTOP_HISTORY_ACTIVE_RETENTION.md.
Snapshot completo/volumen/paging aún abiertos, sin GC forzado ni SQL nuevo.
Guardas130df9a/e8e7a5a publicadas por autorización2026-10-19; propia CI39224834906,
estado final en CURRENT_STATE. DEC-085 RETIRADA/Superseded2026-10-19 por petición
del usuario; DESKTOP_HISTORY_VOLUME_DESIGN.md es solo historia, nunca código
implementado. No nuevo spool/cache/pager ni congelación manual. Auditoría de
utilidad/65 archivos runtime/35 grupos en DESKTOP_ISSUE27_FUNCTION_AUDIT.md,
112 regresiones y3 comprobaciones focales Windows PASS. Arquitectura activa sin
cambios de componentes. Listas visibles con polling15s publicadas4cacfe6;
excepción DEC-084 aceptada2026-10-19 e implementada localmente separa intención
PDF del snapshot/generación de la READ viva, sin nuevo dueño/worker/cache.
Conserva fuente congelada al click y la libera al invalidar/finalizar; sesión,
página, filtro y admisión siguen protegidos. No implica feed push/instantaneidad
ni refresco de listas ocultas. Priorizar aceptación/documentación y fallos
concretos de #27; propia CI del nuevo ajuste pendiente de push autorizado.
DESKTOP_HISTORY_PDF_COMMIT_POLICY.md y
DESKTOP_HISTORY_GRAPH_COOPERATIVE.md.
Detalle:
DESKTOP_CONTROL_RUNTIME.md, DESKTOP_ALERT_RUNTIME_AUDIT.md,
DESKTOP_ALERT_TICK_PREPARATION.md, DESKTOP_ALERT_RUNTIME_WIRING.md,
DESKTOP_ALERT_REVIEW_RESPONSIVENESS.md y CURRENT_STATE.

```mermaid
flowchart LR
    D[Desktop<br/>Python + PyQt5] -->|repositories Domains 1-7 + alertas + Smart Rules| DB2[(MariaDB<br/>hydrobox DB v2<br/>Core schema v8)]
    D -. adaptadores/defaults legacy .-> DB1[(hydrophonic_sys<br/>LEGACY)]
    W[Web/Backend<br/>Laravel 12] --> WDB[(Esquema Web legacy)]
    W -. /api/v1 + auth humana<br/>implementado, no desplegado .-> DB2
    M[Mobile<br/>Kotlin + Compose] -->|auth + dominio API v1<br/>publicado/verificado| W
    W -->|MQTT directo<br/>transicional| B[Broker actual]
    M -.->|MQTT directo retirado<br/>MB-004 publicado/verificado| B
    E[hydrobox-edge recuperado]:::legacy -. referencia; no ejecutar .-> B
    classDef legacy stroke-dasharray: 5 5
```

No se confirmó un despliegue operativo del servidor universitario a partir de
los repositorios. Web conserva su integración legacy y además publica la API
central v1; Mobile publica autenticación y rutas de dominio v1 verificadas en
CI. WB-005 publica el diseño de la
infraestructura objetivo, pero no
existen manifests productivos ni evidencia de servidor, DNS, TLS, secretos o
deployment operativo.

La API v1 Web implementa y publica token humano, refresh rotatorio, logout y
`me` con Sanctum, familias revocables y hashes server-side. Mobile MB-002 está
publicado y verificado contra ese contrato, con Room v4 sin password y tokens
cifrados mediante Android Keystore. No existe una sesión v1 desplegada ni una
credencial real configurada. Resumen, Sensores, Historial y Cultivos ya usan
catálogos/ciclos/telemetría por `site_key`, Bearer y keys canónicas. MB-003 está
publicado hasta `0b7f10c` y verificado en CI `35060435836`.

Dashboard, Comparación, Notificaciones, Historial/PDF, Landing, Gestión de
hortalizas y SCADA Web ya están migrados y publicados en WB-006. En particular,
Landing y Gestión de hortalizas consumen catálogo/rangos por `crop_key`, y la
mutación administrativa transiciona
el único ciclo activo de forma idempotente y atómica. Historial consulta ventanas
UTC, pagina con orden estable y no confunde cero con dato ausente. Los
controllers dependen de ports y los adapters Core componen ciclo activo,
catálogo/rangos y telemetría normalizada.
`HYDROBOX_WEB_DOMAIN_SOURCE=legacy` conserva rollback explícito; no existe
fallback automático. SCADA lee sensores/actuadores Core por keys lógicas y
separa desired/reported/availability. Sus mutaciones Core persisten commands
`set_state` e intenciones de dosing por UUID/keys con estado `pending`; no
publican MQTT, no calibran ni fabrican ACK/aplicación. El control anterior sólo
existe bajo rollback `legacy`.

### API Web v1 actual — IMPLEMENTADA Y PUBLICADA / NO DESPLEGADA

Desktop conserva login Core local. DEC-080 acepta una sesión humana API separada
solo para cámara, sin mapping por ID/email y con tokens en memoria. Adapter/
lifecycle publicado hasta `d697c7d`; UI + receptor WHEP recvonly nativo aiortc
publicados hasta `dda4fd1`, CI Linux amd64/ARM64 verde, Qt5 conservado:
`DESKTOP_CAMERA_RECEIVER.md`. Extra media
opcional; no cambia scopes/contratos ni demuestra cámara/infraestructura reales.

WB-003 añade once rutas Laravel para catálogos, ciclos y telemetría, publicadas
en `659f5a4` + `d69ba23`. WB-004 añade commands, intención durable de dosing,
aplicaciones confirmadas y Automation versionada en `b0b2b4a`. La frontera
usa Sanctum, scopes, roles/membresía humana, principal Edge separado,
Problem Details, UUID/UTC, cursor firmado e idempotencia durable. Laravel usa
una conexión `hydrobox_core` aparte y no duplica el DDL de dominio Core.

Core v7 actual carece de dimensión multi-sitio de dominio. Por `DEC-052`, cada conexión se
liga a un único `HYDROBOX_CORE_SITE_KEY`: configuración ausente falla 503 y un
sitio diferente se oculta con 404. Esto es contención transicional, no una
implementación multi-tenant. Las pruebas se ejecutaron sobre SQLite aislado;
no hubo migration, despliegue ni conexión Web contra MariaDB compartida.

El dominio Mobile MB-003 ya identifica cultivos/sensores mediante keys y UUIDs.
MB-004 retira aliases/cliente MQTT y lleva actuadores/dosing a intents API con
desired/reported/lifecycle separados; está publicado y verificado en CI.
Los adapters Web de rollback continúan legacy. La Web
Core por defecto usa keys/UUIDs e intents pendientes, pero el
transporte/evidencia física objetivo aún no existe. El mapeo y las
incompatibilidades comprobadas están en `CONTRACTS.md`.

La reauditoría WB-006 confirma que ninguna pantalla Web activa consulta
directamente el dominio hidropónico legacy bajo la fuente Core. Las rutas
Mobile, adapters de rollback y procedures siguen alcanzables intencionalmente;
su clasificación vive en `Web/docs/WB_006_RETIREMENT_MANIFEST.md`.

La auditoría estática de `Legacy-Reference/hydrobox-edge` está cerrada en
`EDGE_LEGACY_AUDIT.md`. El Edge recuperado no es ejecutable ni source of truth:
carece de manifests reproducibles, usa MQTT sin TLS visible, compite por el
serial Arduino entre procesos, publica estado sin ACK correlacionado y conserva
flujos directos PoolKit/GPIO/MySQL/cámara. También existe una inversión
confirmada de `BAON`/`BAOFF` entre gateway y firmware candidate; no debe probarse
en hardware real hasta diseñar y simular el contrato definitivo.

La auditoría HD-018 encontró dos caminos de cámara transicionales que no forman
el target: captura Picamera2/OpenCV dentro de Desktop y una IP HTTP fija al
MJPEG legacy desde Web. La implementación publicada ya retiró ambos: Desktop no
posee hardware, Web y Mobile crean sesiones efímeras WHEP, y el proceso Edge
aislado obtiene demanda/grants WHIP por HTTPS. `DEC-074` está **Accepted**. El
relay, captura/publicación física, Jetson y deployment siguen gated.

### Edge moderno actual — IMPLEMENTADO / SIMULATION ONLY

`edge/` es un paquete independiente del Desktop: configuración tipada, health,
SQLite v7 journal/inbox MQTT+commands/outbox/batches/Smart Rules/recuperación local y codec v1
propio contra golden fixtures.
Los coordinadores de sesión, comandos, ACK/ERROR, reported state, telemetría y
sync se prueban con fakes. `PhysicalLink` ya compone un único reader serial,
framing incremental, handshake/capabilities, heartbeat armado, routing, writes
serializados y supervisor con reconexión. Persisten intención antes de enviar,
recuperan pendientes con timers y conservan evidencia real sin inventar ACK ni
expiración terminal ante envío ambiguo o repetir órdenes entre sesiones.

El composition root aplica lock de instancia, supervisores y shutdown ordenado;
puede seleccionar MessageBus fake o el subscriber Paho local. El consumer MQTT v1
persiste los bytes exactos antes del handoff, deduplica por UUID+contenido,
recupera mensajes tras restart y conserva dosing pendiente de calibración;
`handed_off` no significa ACK. Telemetría durable/freshness y sync API fake con
ACK parcial están integrados. Application/domain
consumen codec y reloj por ports/inyección. Failure injection cubre storage,
schema incompatible, shutdown y backpressure/soak. El adapter Paho usa
MQTT 3.1.1, sesión persistente, mTLS verificado, topics exactos y ACK manual
posterior al procesamiento durable. Un harness opt-in ya valida el flujo Web →
broker efímero mTLS/ACL → Edge → SQLite, incluida redelivery; no acredita un
broker institucional. El adapter HTTPS Sync v1 existe y está compuesto, pero no
hay endpoint desplegado. Tampoco existe acceso físico, servicio systemd ni
instalación validada en Jetson. Los
topics de outbox son internos, no contratos cross-repo. Su SQLite no reemplaza
MariaDB Core ni `sync_outbox`. Ver `EDGE_IMPLEMENTATION_STATE.md`. Desktop
dispone ahora de un bridge in-process exclusivamente simulado hacia el ingress
de comandos Edge; no existe transporte productivo.

### Desktop actual

```mermaid
flowchart LR
    UI[PyQt Views] --> S[Services / adapters]
    UI --> AV[AutomationView admin]
    AV --> AS[AutomationService]
    AE[AutomationEngine<br/>timer Desktop] --> AS
    AS --> AR[AutomationRepository]
    AR --> DB[(Automation + Alerts + Smart Rules Core v7)]
    AE --> CS[Actuator/Dosing Services]
    S --> C[(actuator_commands / DB v2)]
    CS --> C
    UI --> OPS[OperationalStatusService]
    OPS --> C
    OPS --> DB
    S --> EG[EdgeCommandGateway]
    CS --> EG
    EG -. DEV in-process simulado .-> EI[DesktopCommandIngress Edge]
    EI --> EJ[(SQLite Edge journal)]
    EI --> A[Protocolo v1 / Arduino simulado]
    ET[Edge telemetry DTO] --> TS[Telemetry ingestion service]
    TS --> DB
    TS --> UI
```

### Alertas actuales — IMPLEMENTADAS / VERIFICADAS / PUBLICADAS

```mermaid
flowchart LR
    EVID[Telemetría, health, commands,<br/>dosing y Automation durables] --> AP[AlertPolicy]
    AP --> AS[AlertService]
    AS --> ADB[(Core v7<br/>alerts + events + ACKs + Smart Rules)]
    ADB --> DV[Desktop panel de notificaciones]
    ADB --> WA[Web API v1]
    WA --> MA[Mobile NotificationScreen]
    DV -->|ACK core_user| ADB
    MA -->|ACK api_user/api_uuid| WA
```

El productor evalúa únicamente evidencia existente; ausencia inicial y estado
`unknown` no abren incidentes. Dedupe/cooldown/resolución viven en Core y no en
los clientes. Desktop y Mobile distinguen alerta abierta, ACK humano y
resolución. Email/push/SMS y la sustitución de la UX Web legacy siguen
pendientes; ningún cliente convierte ACK humano en ACK físico.

Desde `89bdb2d`, Desktop abre esta UI desde Avisos, con tarjetas y
una acción «Ya la revisé». Configuración guarda únicamente preferencias locales
de texto/contraste mediante QSettings. `f61704e` completa paletas predefinidas
y ProfileService para editar nombre/correo/teléfono de la propia sesión Core.
La transacción conserva apellidos, rol, estado y contraseña; cambiar correo
no crea verificación. No modifica identidad API Web ni autoridad de permisos.
Desde `e92020e`, Avisos y Preferencias están fuera de la navegación, en la
esquina inferior izquierda; esto cambia su ubicación, no su ownership.

`0f9c026` mantiene este ownership y añade BackgroundCall para lecturas UI: jobs
sin widgets en QThreadPool, resultado queued en el hilo Qt y una lectura por
frontera. Los services/repositories mantienen sus transacciones y validaciones;
no se traslada scheduling ni control físico. El preview puede ampliarse a
fullscreen, pero Desktop aún no integra reproducción WHEP.

**IMPLEMENTADO:** repositories DB v2 Domains 1–7, alertas durables, commands
`set_state`/`run_for`, dosificación manual, Automation
`once/daily/weekdays`, historial durable, misfire/deduplicación y handoff por
servicios lógicos compartidos al gateway Edge.

**IMPLEMENTADO / SIMULATION ONLY:** `main.py` y Views dependen de gateway Edge;
DEV puede usar fake/bridge, Production queda fail-closed. El ingress Edge
conserva UUID y escribe su journal antes del frame; la ingestión Desktop conserva
zero/missing, UTC e identidad. `sent` solo significa aceptación del gateway.

**LEGACY / INACTIVO:** `models/hardware_thread.py` conserva el flujo histórico
serial/PoolKit/GPIO, pero ningún entrypoint activo lo importa o arranca. El timer
de Automation continúa transitoriamente en Desktop hasta la futura migración
headless aceptada.

**IMPLEMENTADO:** el bootstrap adquiere un lock de instancia por usuario antes
de construir la ventana. Una segunda instancia no llega a ejecutar recuperación
de Automation, timers ni composición Edge.

**IMPLEMENTADO:** las transformaciones de compatibilidad de telemetría (tuplas legacy, UTC/local y periodos) están aisladas de las consultas y de las gráficas; `models/database.py` conserva los contratos públicos consumidos por las Views.

**IMPLEMENTADO:** configuración central de logging rotativo para Desktop, con
salida de consola, nivel configurable y redacción defensiva de valores
sensibles. Conexión Core DB, fallos de Automation y rechazo de telemetría Edge
usan esta frontera; algunos mensajes puramente UI aún usan consola.

**IMPLEMENTADO / EVIDENCE-BASED UX:** `OperationalStatusService` proyecta
health/freshness y lifecycle sin acceder a serial/MQTT ni mutar Core. La UI
distingue `unknown/online/offline/stale`, conserva desired y reported separados,
y solo presenta completed cuando existe timestamp de ACK durable. Un command
demorado conserva `requested|sent` con tono de advertencia; no se inventan
`expired`, error físico ni disponibilidad. El gateway DEV declara explícitamente
SIMULATION. Actuadores, Sensores e Inicio refrescan esta evidencia de forma no
modal y Operator permanece read-only según `DEC-048`.

**IMPLEMENTADO:** `views/theme.py` aplica una paleta global antes de construir
Views y tematiza también diálogos Qt. Automation usa tarjetas y un editor
condicional que oculta timezone/misfire/estado inicial; Inicio e Historial
representan la ausencia normal de telemetría con estados vacíos no modales.
La iteración `c23950c` uniforma controles modales, tarjeta de Automation,
selects, tablas/gráficas de Historial y layouts de Usuarios/Hortalizas.
La iteración `99616b1` unifica alertas HydroBox sin iconos o ayuda nativa,
protege formularios largos mediante scroll y termina de alinear Automation con
la superficie, encabezado y márgenes de las vistas Desktop existentes.
Detalle y límites: `DESKTOP_UX_REDESIGN.md`.

**IMPLEMENTADO / FAIL-CLOSED:** Desktop no ofrece puertos, pins ni un flag para
activar hardware. La preparación actual se limita a `.env` de aplicación/Core;
la configuración física futura pertenece a Edge/Firmware y está descrita en
`HARDWARE_READINESS.md`.

### Arquitectura física histórica respaldada

```mermaid
flowchart TD
    Desktop --> HT[HydroBoxHardwareThread]
    HT --> Arduino[Arduino]
    Arduino --> Env[Humedad y temperatura aire]
    Arduino --> Act[Actuadores]
    HT --> Pool[PoolKit / ESP / Atlas]
    Pool --> Water[pH / ORP / temperatura agua]
    HT --> RPi[Raspberry GPIO]
    RPi --> Ultra[Nivel ultrasónico]
```

El mapeo observado del Arduino candidate es active-low, arranque OFF, FloraMicro→B1, FloraGrow→B2, FloraBloom→B3, bomba de agua, lámpara y ventilador. El ACK `OK:<cmd>` es primitivo.

### Firmware actual disponible

- `Arduino_junto.ino`: **CURRENT CANDIDATE / BASELINE**; no está confirmado como firmware flasheado ni definitivo.
- `probe_code_default_sanitized.ino`: **LEGACY / READ-ONLY** Atlas/PoolKit; no forma parte de la arquitectura objetivo.
- `firmware/`: **IMPLEMENTED / HOST-SIMULATED** core C++17 nuevo; codec/parser,
  loop, HAL, sesión, commands, telemetría y safety, sin pins ni drivers físicos.
- Firmware de placa flasheable: **PENDIENTE / HARDWARE GATED**.

`ARDUINO_IO_AUDIT.md` completa `HD-005` como auditoría read-only. Mapea las seis
keys de sensores y actuadores, los pins/buses observados y los gaps del Arduino
único. Confirma que `BAON`/`BAOFF` está invertido entre el candidate y los
adaptadores legacy, y que los aliases de shutdown Desktop no existen en el
candidate aunque este responda `OK`. Modelo de placa, pinout, niveles,
alimentación, calibración y firmware cargado siguen **TBD / HARDWARE GATE**.

### DB Core actual

```mermaid
flowchart TB
    Catalogs[roles / statuses / crops / sensors / actuators / nutrients]
    Users[users / user_profiles]
    Cycles[crop_cycles]
    Telemetry[measurement_batches / measurement_values / measurement_snapshots]
    Commands[actuator_states / actuator_commands]
    Dosing[nutrient_applications]
    Automation[automation_rules / automation_schedules<br/>automation_schedule_weekdays / automation_executions]
    SyncOut[sync_outbox]
    SyncIn[sync_ingest_batches / sync_ingest_events<br/>sync_event_receipts]
    SmartRules[smart_rules]
    Version[schema_versions]
    Cycles --> Telemetry
    Catalogs --> Cycles
    Catalogs --> Commands
    Catalogs --> Dosing
    Catalogs --> Automation
    Catalogs --> SmartRules
    Automation --> Commands
    SmartRules --> Commands
    Users --> Commands
```

Son 31 tablas y una vista, Core schema version 8 en código; DB existentes no
se migran automáticamente. Origen/recibo local no son cola de ejecución. Automation conserva
definición, calendario, versión y ejecuciones por separado. `dosing_requests`
conserva la intención en ml sin calibración y solo enlaza command/aplicación
cuando Edge y la evidencia física lo permiten; el `command_uuid` físico puede
quedar correlacionado sin fabricar un `actuator_commands` central incompleto.
`sync_outbox` transporta intents
backend→Edge; los tres stores `sync_ingest_*`/receipts conservan hechos
Edge→Core y no se confunden entre sí.
`smart_rules` conserva definiciones deterministas versionadas; Edge mantiene y
ejecuta una copia durable separada, sin serial directo desde Desktop. Web expone
el snapshot habilitado mediante HTTPS scoped con revisión/ETag y Edge solo lo
reemplaza tras validar todas las páginas; una descarga parcial no borra la copia
anterior.

## B. TARGET ARCHITECTURE

Todo este apartado es **PLANNED / PENDIENTE**, salvo las decisiones de dirección marcadas como aceptadas.

La ubicación versionada de Edge y Firmware está **ACCEPTED** en `DEC-031` y ya
existe como `edge/`, `firmware/` y `protocol/` dentro del repositorio coordinador.
Son componentes aislados del Desktop; esto no define wiring ni autoriza hardware.

`EDGE_SYSTEM_ARCHITECTURE_DESIGN.md` completa el diseño HD-003 con RACI,
secuencias online/offline, authority matrix y trust boundaries. Sus decisiones
de source of truth, routing, MQTT y Automation Edge están **ACCEPTED** como
`DEC-032`–`DEC-035`. Topics, payloads, estados y tecnología concreta permanecen
pendientes de diseño/versionado; los diagramas no autorizan deployment.

`EDGE_RUNTIME_DESIGN.md` completa el diseño HD-004. El runtime objetivo usa un
único proceso `hydrobox-edge-core` como owner del serial y un proceso de cámara
opcional aislado (`DEC-036`), SQLite como store durable local detrás de un port
(`DEC-037`) y CPython 3.10 con paquete PEP 621, venv separado y locks con hashes
por plataforma (`DEC-038`). Diseño **ACCEPTED**, implementación **PARCIAL**:
`edge/`, SQLite, simuladores, instalación DEV Windows y composition simulada ya
existen. Servicios systemd, validación Linux/Jetson y adapters reales no están
terminados. No confundir el runtime simulado con operación física/productiva.

### Topología objetivo

```mermaid
flowchart TB
    subgraph Clients[Clientes]
        Desktop[Desktop]
        WebClient[Web]
        Mobile[Mobile]
    end

    subgraph University[Servidor universidad]
        WebBackend[Web / Backend]
        API[API central versionada]
        DB[(MariaDB central)]
        MQTT[MQTT broker]
        Media[Relay / SFU / TURN<br/>WHIP + WHEP]
        Ops[Reverse proxy / TLS / backups / logs]
    end

    subgraph Site[Sitio hidropónico]
        Jetson[Jetson Orin Nano]
        Edge[Edge moderno]
        Arduino[Arduino único]
        Sensors[Sensores<br/>pH · ORP · temp agua · nivel<br/>temp aire · humedad]
        Actuators[Actuadores<br/>3 nutrientes · agua · LED · fan]
        Camera[Cámara]
    end

    Desktop --> API
    WebClient --> WebBackend
    Mobile --> API
    WebBackend --> API
    API --> DB
    API <--> MQTT
    API -. sesiones efímeras .-> Media
    MQTT <--> Edge
    Edge <--> Arduino
    Arduino <--> Sensors
    Arduino --> Actuators
    Camera --> Edge
    Edge -. WHIP saliente .-> Media
    Media -. WHEP cifrado .-> Desktop
    Media -. WHEP cifrado .-> WebClient
    Media -. WHEP cifrado .-> Mobile
    Edge -. sync/offline .-> DB
    Jetson --> Edge
```

La cámara pertenece al proceso opcional `hydrobox-edge-camera`, nunca a los
clientes ni al Edge core. `DEC-074` fija WHIP/WHEP sobre WebRTC cifrado:
Desktop/Web/Mobile deben obtener una sesión efímera autorizada por API y Edge
solo establece conectividad saliente al relay. El diagrama es arquitectura
objetivo; relay, PKI, captura/codec, Jetson y media real no están desplegados.

La relación Desktop↔API/MQTT, el source of truth y el ownership están definidos
en los diseños aceptados. El contrato Sync v1 de nueve eventos ya existe en
Desktop/Edge y Web; Core v7 persiste batches, eventos y receipts, y Web ya
ingiere y proyecta cada evento atómicamente. Web también entrega commands y
dosing vigentes mediante el feed catch-up con los mismos envelopes MQTT v1. El
coordinador Edge ya converge esas páginas en el inbox MQTT durable y avanza un
cursor SQLite solo después de procesar la página completa. SQLite v5 conserva
retry/receipts, Smart Rules y su runtime; el mapper Edge transforma la outbox en batches canónicos,
incluida telemetría compuesta. El adapter HTTPS Edge y su seguridad/transporte
base están compuestos; el coordinador aplica receipts/backoff y el harness
Edge↔Laravel valida la reconciliación con SQLite temporal, response perdida,
restart, duplicate, conflicto, receipts mixtos y cursor durable. El diagrama no
autoriza deployment ni hardware real.

### Arquitectura física objetivo aceptada

```mermaid
flowchart LR
    J[Jetson] --> E[Edge de alto nivel]
    E --> A[Arduino único]
    A --> S[Todos los sensores<br/>incluido ultrasónico]
    A --> X[Todos los actuadores]
```

Jetson gestiona conectividad, sincronización/offline, cámara, observabilidad y runtime de alto nivel. Arduino gestiona I/O físico, safety de bajo nivel y protocolo. PoolKit/ESP y GPIO directo de Raspberry no se conservan por defecto.

### Observabilidad implementada, verificada y publicada (HD-015)

La traza usa la identidad durable del dominio y no una segunda fuente de
verdad: `command_uuid`, `execution_uuid`, `event_uuid` o
`boot_id/batch_seq/index`. `request_id` solo correlaciona el hop HTTP.

- Desktop registra command, telemetry ingest y Automation en texto/JSON
  redactado, conservando su rotación local acotada.
- Web registra lifecycle API v1 por ruta plantilla y publish/retry/reject MQTT
  con IDs y resultados, nunca headers, bodies o payloads.
- Edge conserva health por componente, deriva métricas de SQLite y permite
  consultar metadata acotada del journal con `--diagnostics`/`--trace-id` sin
  iniciar transports.
- Core, inbox/journal/outbox y receipts siguen siendo evidencia; logs y métricas
  son diagnóstico. `sent`, PUBACK y request success no equivalen a ACK físico.

No existe todavía collector, dashboard, retención central desplegada ni
observabilidad de hardware real. Ver `OBSERVABILITY_DESIGN.md` y
`OBSERVABILITY_RUNBOOK.md`.

### Flujo conceptual futuro de comandos

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API / Domain
    participant DB as Command store
    participant MQ as MQTT
    participant E as Edge
    participant A as Arduino
    C->>API: intención autorizada
    API->>DB: command con ID/expiration
    API->>MQ: publicar command
    MQ->>E: entregar
    E->>A: protocolo físico versionado
    A-->>E: ACK accepted / completed o ERROR
    E-->>API: estado/reportado
    API-->>C: estado convergente
```

**IMPLEMENTADO PARCIALMENTE / NO DESPLEGADO:** MQTT v1 ya fija QoS/topics para
intents y Sync v1 fija el envelope de nueve eventos, identidad, orden,
idempotencia y receipts. Core v7 persiste batches, eventos aceptados y receipts
terminales; Web expone el endpoint autenticado que los valida, persiste y
proyecta de forma atómica. El feed catch-up Web ya usa orden/cursor durable sin
mutar estado; Edge ya comparte inbox y dedupe con MQTT y conserva el progreso
del feed en SQLite. SQLite v5 y el mapper ya producen batches con cobertura de
items y persistencia de receipts/retry; el coordinador ya aplica responses
terminales y backoff. El adapter HTTPS estricto ya está compuesto bajo una
sesión supervisada compartida con catch-up. La reconciliación local cross-repo
está validada; seguridad y operación productivas siguen pendientes.
El tramo físico Edge↔Arduino tiene protocolo v1 aceptado.

WB-007 ya audita ese gap y define una solución **IMPLEMENTED LOCALLY / DEPLOYMENT GATED**:
MQTT 3.1.1/TLS como fast path backend→Edge para commands y dosing requests,
con topics `hydrobox/v1/sites/{site_key}/devices/{device_key}/...`, QoS 1
no-retained, outbox Core, expiry y dedupe. Receipts, telemetría, STATE, health y
catch-up durables permanecen en HTTPS sync HD-012. El contrato, golden fixtures,
outbox/worker/publisher Web e inbox/consumer/subscriber Edge están implementados
localmente detrás de ports. Los adapters exigen mTLS y permanecen inactivos por
defecto; un broker mínimo y PKI desechable de test validan certificados, ACL,
QoS, bytes durables y dedupe end-to-end. Ese harness no sustituye una validación
del broker institucional y no existe broker v1 desplegado. Detalle:
`Web/docs/WB_007_MQTT_DESIGN.md`.

`protocol/v1/SPEC.md` contiene el contrato aceptado en HD-006 para el tramo físico
Edge↔Arduino, con framing ASCII+CRC, sesiones/capabilities, commands idempotentes,
ACK por etapas, telemetría y safety. Los codecs independientes Edge y Firmware,
fixtures, simulador y runtime C++ prueban el contrato en host. Un peer C++ por
subprocess conecta ahora `PhysicalLink` con `FirmwareApplication` usando bytes
reales. `PhysicalEvidenceService` proyecta terminales y STATE a Core por
fronteras separadas; `DEC-039`–`DEC-044` están **ACCEPTED**. El adapter productivo
Desktop/API↔Edge, serial real, build de placa y validación física siguen
**PENDIENTES / GATED**; la fase actual es Sync/Offline en audit/design.

Los topics, payloads y aliases MQTT observados en Web/Mobile solo describen el presente legacy. No quedan promovidos por este diagrama a contrato objetivo.

`scripts/verify-contract-simulation.ps1` comprueba esta frontera en host con la
misma fuente de golden fixtures, simuladores inyectables, firmware C++ real en
container y Core temporal. Es evidencia de interoperabilidad simulada, no un
topology/deployment productivo.

### Flujo de Automation implementado y evolución objetivo

```mermaid
flowchart LR
    AE[Automation Engine] --> DS[Domain Services]
    DS --> AC[(actuator_commands)]
    AC --> HE[Hardware / Edge]
    HE --> AR[Arduino]
```

Automation define intención futura/recurrente; `actuator_commands` representa cada orden concreta. El engine no escribe serial. Hardware no decide calendarios. Manual dosing usa servicios comunes y permanece disponible.

Este flujo está **IMPLEMENTADO EN SIMULACIÓN** desde Desktop Services hasta el
ingress/journal Edge y protocolo v1 simulado, con aceptación local sin ACK
inventado. El transporte autenticado real Desktop/API↔Edge y la reconciliación
distribuida permanecen **PENDIENTES**.

### Fronteras de seguridad y operación

- Clientes → API autenticada/autorizada; nunca DB directa.
- API/DB/MQTT en universidad con TLS, permisos mínimos, firewall y backups.
- Edge autentica dispositivo, tolera offline y deduplica comandos.
- Estado físico procede de confirmación; sensor ausente no equivale a cero.
- Cámara requiere autenticación y lifecycle seguro.
- Observabilidad y calidad de datos preceden Smart Rules avanzadas y ML.

El baseline HD-017 publicado añade guards fail-closed Web, rate limits por
riesgo, bloqueo cleartext Android, throttling Desktop y permisos owner-only para
bearer/key/SQLite Edge en producción. `SECURITY_OPERATIONS.md` define rotación,
incidentes y recuperación. Estos controles no acreditan aún servidor, PKI,
Jetson, backup/restore ni revocación reales. Las rutas Web legacy `/api/*` y la
API Chatify permanecen fuera de la frontera v1, pero `DEC-073` las deja sin
registrar por defecto. Dos flags explícitos conservan rollback temporal sin
afectar `/api/v1` ni Chatify Web autenticado; habilitarlos reabre el riesgo y
debe limitarse a una ventana operativa documentada. La CI transversal
`36226692936` verificó este baseline junto con los contratos y runtimes
simulados; no acredita infraestructura ni hardware reales.

## Discrepancias pendientes de decisión

- Web conserva API/MQTT legacy; Mobile ya retiró MQTT directo y verificó la
  migración, pero la API central no está desplegada.
- Desktop ya retiró el acceso físico activo; falta decidir/implementar el
  transporte autenticado real hacia Edge y migrar Automation headless.
- El firmware README nombra un sketch sanitizado diferente al nombre real del archivo.
- No hay evidencia de infraestructura universidad desplegada en estos repositorios.
