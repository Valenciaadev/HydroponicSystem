# Órdenes nacidas en Edge: auditoría y siguiente cambio mínimo

## Corte vigente — productor LOCALa7c6886 verificado

Push autorizado Webe3a73e9 y Desktop9e6e55a/32b1b3d cumplido. CI Web40254819556
SUCCESS, Desktop40254826161 spine SUCCESS/nueve etapas; global falla SOLO cuota.
LOCALWeb8ef3c13 da evidencia central al harness; no cambia endpoint de producto.
Productor en MISMO owner/inbox/journal/outbox/Sync, SQLite9: rechazo y hora atómicos,
duplicados conservan decisión; recupera terminales6b sin publicación usando solo
envelope y journal originales. Filtro antes de LIMIT, no nueva cabeza/fecha/UUID.
Mapper exige hash/scope/generación/actuador/decisión e inexistencia de orden física.
Corrupción no es un motivo válido y no permite ACK MQTT.470 Edge Windows/Linux
PASS; harness6 PASS confirma failed central y duplicate tras respuesta perdida/
reinicio sin reproyección ni física. Contratos/compilación/Pint/diff PASS. Sin
nueva migración, worker, API, hardware ni WRITE. DEC-096 implementada localmente.

Siguiente después de push/CI: admisión y recuperación física v2. Frontera aún
incompleta: DesktopCommandIngress reduce envelope a payload y CommandCoordinator
no guarda/comprueba el fence original durante recovery/espera serial. No conectar
v2 a esa ruta. Auditar el guard justo antes del envío, conservar intención/TTL/
evidencia originales y excluir bypass v1 antes de escritor/timer/UI WRITE.

## Corte anterior2026-10-25 — receptor/Core10 local antes del productor

Push9f8cb86/0179c9c cumplido; CI40240775435 spine SUCCESS/nueve etapas, fallo
global SOLO cuota. Receptor Web LOCALe3a73e9 y Core10 local implementan primera
parte DEC-096, con snapshot/UUID/scope/tiempos originales, exclusión de contradicción
física, proyección/recibo atómicos y terminales conservados. Mismos batch/endpoint;
no ACK/uptime ni desired/reported/MQTT ficticios. Catálogo Python/PHP/OpenAPI y
goldens cerrados compartidos, originales intactos. Core10 amplía CHECK, sin nueva
tabla/columna; fresh/verdadero CHECK9→10 temporales35 checks PASS. MariaDB30 PASS
Windows/Linux nativo y suites/contratos en CURRENT_STATE. No DB persistente ni
productor Edge todavía: falta transacción decisión/journal/outbox, mapper y
recuperación limitada de evidencia histórica, más respuestas perdidas/receipts.
No recapturar cabeza ni renovar fechas; no envío v2/WRITE antes de completar
guardas físicas. Este checkpoint local requiere nueva autorización de push.

## Corte anterior2026-10-25 — recepción/rechazo durable v2 en inbox existente

Weba76fa34/Desktop6b78065 PUBLICADOS tras autorización. Web CI40233815483 SUCCESS;
Desktop CI40233823371 FAILURE por timeout1200s de simulación Y uploader/cuota.
Laravel harness6 PASS2.018s/MQTT TLS1 PASS1.803s; posteriores no acreditados. No
rerun ni deadlines ampliados. Investigar primero. No cambios funcionales posteriores.
LOCAL9f8cb86 mejora diagnóstico sin alterar app/contrato: helper de salida en vivo
con redirección explícita Windows/Linux y mismo deadline.2 métodos/10 escenarios
PASS Windows15.973s/Linux15.622s;10 contratos y espejos PASS. No afirmar que esto
resuelve ya la espera original. Estado de reproducción completa en CURRENT_STATE.
Reproducción FINAL local PASS: siete bloques, Protocol18, Edge457/46 skips,
firmware/oráculo39 frames, peer2 y Desktop2359/8 skips450.299s/Core9 temporal.
Contenedores propios limpiados. Nuevo push del diagnóstico aún requiere aprobación.
Diseño DESKTOP_COMMAND_REJECTION_DESIGN.md ACCEPTED / NO IMPLEMENTADO: usuario
aprobó explícitamente la extensión Sync/Core10 tras el rechazo automático inicial.

MISMO MqttIntentIngress para MQTT/HTTPS v2, sin cola/schema/worker/config nuevo.
Comparte solo parser JSON estricto; no relaja validador v1 ni reetiqueta mensajes.
La recepción conserva cuerpo/UUID originales; su recibo de transporte, comprobación
de cabeza automática/scope/actuador/generación/TTL y rechazo/expiración se guardan
en una transacción SQLite. Duplicado no añade recibo ni revive un rechazo tras
reiniciar, devolver a automático o cambiar de transporte. Recovery reevalúa cada
received; errores de persistencia abortan ACK/cursor. Un rechazo válido sí permite
avanzar el feed. JSON inválido no se confunde con una orden válida ya vencida.

Matching v2 todavía queda received: jamás pasa su payload al ingreso físico v1,
que perdería la precondición. No command_inbox físico/serial/external hold/reported
ni resultado/ACK inventado. Solo command.received se sincroniza como transporte;
el rechazo permanece local en inbox/journal. Falta implementar/publicar su semántica sin
falsear command.failed/uptime y conectar handoff/recovery físico con fence original.
Después: productor/timer/restart, exclusión de bypass legacy, IPC/UI WRITE.

457 Edge enumerados: Windows31.114s/46 skips, Linux36.410s/9 skips, ambos PASS.
14 casos nuevos;42 focales PASS1.655s. Harness real Laravel6 PASS8.297s, ahora
incluye rechazo durable/cursor/reapertura/dedupe tras devolución, sin TLS/HIL.
No deadlines ampliados/skips nuevos sobre pruebas existentes. Pruebas/DB/contenedor
efímeros; no deploy Jetson/servidor ni cambios en hardware. #27/Fase31 OPEN.

## Corte anterior2026-10-25 — transporte v2 conserva precondición ORIGINAL

Push autorizado Webbd7e31c/Desktopd7a9d8a cumplido; Web40186266259 SUCCESS.
Desktop40186271717 spine SUCCESS/nueve pasos, job/global FAILURE SOLO uploader/
cuota11:02:32Z: Edge442/10 skips8.496s, Desktop2357/9 skips178.641s; MariaDB26/153
PASS2.77s, autoridad27/registro45 checks PASS, Laravel299/3177 PASS3.88s, harness5/
1.255s y Android BUILD SUCCESSFUL7m31s. Sin rerun/borrado/pago/verde integral.

Webe5dd6d8 LOCAL conecta outbox v2 en la creación atómica preparada, dentro de
la misma transacción intención/snapshot/desired. Mismos cola/worker/puerto TLS y
backoff; ningún servicio/proceso/flag/schema/ruta nuevo. Reconstruye envelope desde
fila y snapshot originales, no cabeza actual/config nueva ni campo de cliente.
Worker valida shape/metadata/versión2/UUID/scope/TTL y bytes deterministas exactos
contra DB antes de publicar; así detecta claves JSON duplicadas que json_decode
ocultaría. No retoca bytes o fechas al reintentar; PUBACK solo sent/transporte,
no ACK/estado físico. Rechaza ausencia de snapshot y origen edge_local; jamás
convierte un v1 antiguo ni adopta su UUID. Fallo de outbox revierte también desired.

Feed existente mezcla v1/v2 según la fila original. Conserva cursor/order/lectura;
filtra sitio/dispositivo de snapshot ANTES de LIMIT, sin lookup de cabeza ni N+1.
Otro scope no se degrada a v1. MQTT apagado no pierde la precondición: permite
catch-up; habilitarlo después no genera otra orden/outbox retrospectivo. OpenAPI
referencia contrato canónico externo, no copia/relaja los schemas compartidos.

26 casos nuevos:23 Feature,1 Unit OpenAPI,1 MariaDB rollback outbox,1 harness.
585 Laravel/4796 PASS Windows29.01s;159 regresiones Linux/841 PASS106.54s y2
focales/7 PASS25.92s para guardas finales.27 MariaDB/162 PASS Windows13.82s/
Linux133.23s; cuerpo MQTT y feed idénticos al snapshot tras intervención.
Harness real6 PASS5.648s: PHP→feed HTTP autenticado→adapter/puro Python conserva
UUID original después de devolución, rechaza ese antiguo ante autoridad nueva y
demuestra que ingreso/catch-up v1 no convierten/despachan v2. No cambio runtime
Edge. Diez contratos/pin PASS0.777s y ocho espejos/manifiesto PASS; compile/Pint/
sintaxis/diff PASS. Errores iniciales de nombres de reloj/topic solo en nuevo
fixture corregidos sin cambiar contrato/validadores; ningún deadline relajado.

Límite de activación: HTTP/SCADA siguen v1 y no llaman a createAuthorityCommand.
Edge todavía no admite v2; se requiere ingreso/rechazo DURABLE y dedupe común a
MQTT/HTTPS, después productor/timer/manual y exclusión de bypass legacy. ACL/
broker/Jetson/HIL v2 no configurados ni probados por un publisher PHP simulado.
No DB real, credenciales, deployment ni hardware. #27 sigue OPEN. Siguiente:
publicar/verificar checkpoint y conectar ese ingreso en mismo owner/store.

## Corte anterior2026-10-25 — intención central y precondición ORIGINAL atómicas

Web4dd112d/Desktop512b7ab+b117c63 PUBLICADOS tras autorización. Web40184480494
SUCCESS backend/frontend; Desktop40184487581 TERMINADA: spine SUCCESS/nueve pasos,
job/global FAILURE SOLO uploader/cuota10:35:30Z. Edge442/10 skips8.660s,
Desktop2357/9 skips180.519s, MariaDB19/109 PASS2.14s, autoridad27 checks y registro45
checks PASS; Laravel perfil267/3063 PASS3.23s, harness5/1.508s y Android BUILD
SUCCESSFUL6m45s. Sin rerun/borrado/pago/verde integral. No cubre el nuevo commit.
Webbd7e31c LOCAL prepara createAuthorityCommand dentro del MISMO
ControlRepository: comparte creador privado/conexión/transacción con v1, no otra
API/servicio/worker/cola. No rutas ni flag nuevo; HTTP/SCADA siguen llamando v1.

Se bloquea catálogo antes de insertar intención; captura cabeza automática scoped
y snapshot original, actualiza desired y confirma todo junto. Sin cabeza o con
modo local/fallo de persistencia revierte todo. TTL/actuador activo y reversibles
set_state entero0/1; identidad de configuración, no autoridad elegida por usuario.
Repetir UUID exige intención/scope/snapshot YA existentes; no llama a capture ni
usa la cabeza actual, no cambia desired ni adopta filas antiguas v1/edge_local.
Core v9 canónico no cambia; pruebas exclusivamente temporales.

Transporte aún no conectado: v2 no encola v1 con MQTT encendido o apagado. Feed v1
excluye filas con snapshot ANTES de LIMIT para no degradarlas/hambrunar otras.
Append y worker v1 bloquean payload v1 de una intención versionada antes de red.
Guardas de v1 compatibles con Core anterior sin tabla; errores DB no se absorben.
La creación preparada exige v9. Metadata/sent/desired nunca equivalen a ACK físico.

Auditoría para activación, sin fingir barrera completa:

| Camino real | Resultado |
|---|---|
| Web ControlController API y CoreScadaControlGateway | Ambos llaman a ControlRepository::createCommand; un único escritor a conectar tras transporte/ingress v2. |
| AutomationRepository/SmartRuleRepository Web | Guardan definiciones; no INSERT de actuator_commands. |
| Dosing | dosing_requests, fuera del primer WRITE reversible; no convertir ml/run_for a set_state. |
| LocalCommandRegistrationRepository | Importación edge_local histórica, no solicitud central ejecutable. |
| Desktop API B | Consume la misma API; no escritor SQL nuevo. |
| Desktop models/repositories/actuator_repository.py | Legacy Core aún inserta set_state/run_for: deberá excluirse de una instalación con autoridad activada. No se cambia aquí. |
| Web LegacyScadaControlGateway | MQTT transicional de rollback; no puede permanecer habilitado al activar la barrera. |

39 casos nuevos:32 Feature y7 MariaDB.561 Laravel/4700 PASS Windows23.40s;
128 regresiones Linux/739 PASS74.27s.26 MariaDB/153 PASS Windows13.54s y
Linux107.00s; carreras con InnoDB confirman ambas ordenaciones, no sleeps como
prueba. Creación antes de intervención conserva snapshot antiguo; después de
intervención falla sin fila pendiente. Rollback de snapshot/desired y exclusión
feed/outbox/worker probados. Harness real5 PASS5.008s,10 contratos/pin PASS0.746s,
ocho espejos/manifiesto PASS; Pint/sintaxis/diff PASS. No cambios JSON compartidos.

Incidencias: fixture inicial conservaba site_main en vez del sitio sintético,
corregido sin cambiar goldens. Detector nuevo ahora comprueba índice real PRIMARY
o unique según consulta; mismo deadline10s/worker30s. Timeout aislado de worker
anterior no reapareció en suite completa posterior, no causa única confirmada.
Linux Blade no puede escribir montaje readonly: se dirige a /tmp efímero, sin
editar producción/aflojar tests. Cache Pest readonly avisa después de PASS/exit0.

Siguiente: publicar/verificar checkpoint y conectar envelope/feed/publicador v2
desde snapshot original, no cabeza actual. Luego ingress/rechazos durables Edge
sin bypass v1/legacy y solo después activación de escritores/WRITE. Timer/restart,
IPC/UI, cámara/calendarios/HIL/manuales/aceptación siguen pendientes. #27 OPEN;
sin DB real, deployment, provisión, serial ni actuación física.

## Corte anterior2026-10-25 — cadena y publicación Edge preparadas

Push Web6663fd3/Desktop30a8ef3 cumplido en ese orden. Web CI40182634361 SUCCESS;
Desktop40182648686 spine SUCCESS/nueve pasos, job/global FAILURE SOLO uploader/
cuota10:11:53Z. Protocol18, Edge416/9.310s, peer2, Desktop2357/245.149s enumerados;
MariaDB19/109 PASS2.84s y autoridad fresh/upgrade27 checks PASS. Laravel perfil
267/3063 PASS4.70s, harness4/1.831s y Android BUILD SUCCESSFUL8m50s. Sin rerun,
borrado/pago o verde integral. NO cubre los cambios nuevos.

Desktop512b7ab LOCAL prepara SQLite Edge v9 y publicación causal por actuador,
sin otro backend, owner, cola ni worker. Dos tablas de metadata: historial/cabeza;
recibos e intentos se conservan en outbox existente, registro original en inbox.
Migration9 reconstruye inbox dentro de BEGIN IMMEDIATE para ampliar CHECK con
origen local_recovery, copiando TODAS las columnas/estados/fechas/hash originales.
No backfill de autoridad, autores o generación actual para órdenes antiguas.
Fresh/upgrade v8, fallos antes de commit y rollback de migración/datos probados
en SQLite efímero. Core MariaDB no cambia. Preparación de datos no es deployment.

Origen recovery exige actor/hash/UUID/actuador originales y transacción; no se
disfraza de smart_rule. Cambio y cabeza exacta+outbox se guardan juntos. Un
duplicado viejo conserva publicación original sin restaurar cabeza, reutilizar
command_uuid para renovar otra vez falla. Dos inicializaciones concurrentes no
pueden ganar ambas. Los métodos son metadata, no permiso humano ni prueba de hold.

El mismo flush publica máximo un cambio listo después del registro local y su
recibo durable. Filtra predecesor y hecho registrado ANTES de LIMIT; luego valida
identidad/hash/recibos originales otra vez. Solo después de commit del recibo de
autoridad libera resultados recovery. Una cabeza posterior ya guardada no
reescribe publicaciones anteriores. Respuesta perdida/reinicio repite hecho
original, no actuación; API recibe metadata en ruta ya existente. Conflicto/
rechazo/recibo inválido termina esa entrega con diagnóstico fijo y retiene
dependientes pendientes, sin rebase. Otros actuadores/telemetría continúan;
401/403 no hacen fallback y429/transitorios usan backoff/Retry-After previos.

Guarda de activación: origen recovery excluido de pending_commands ANTES del
límite, no entra a recuperación física legacy. CommandCoordinator.submit sigue
rechazándolo; IPC/UI solo lectura. No inicializador/timer/productor humano ni
writer/feed/ingress v2 activados. Ese control necesita la barrera COMPLETA.

26 casos nuevos (21 store/sync/migración,4 HTTPS,1 harness).442 Edge enumerados
completos FINAL Windows397 PASS/45 skips25.910s, Linux434 PASS/8 skips33.796s;
copia Linux nativa temporal/red apagada y paho fijado con hash, sin instalar en
host.69 focales PASS Windows4.001s/Linux5.088s antes de última guarda, luego
suites completas incluyen guarda. Harness real Laravel5 PASS4.157s sobre estado
final; DB temporales y bridge
stdin, no TLS/serial/HIL. Web4dd112d LOCAL prepara el fixture de autoridad y
snapshot de recibos/cabeza, sin nuevo endpoint ni API humana.10 contratos/frontera
PASS0.690s, ocho espejos/manifiesto PASS, compile/Pint/sintaxis/diff PASS.

Incidencias corregidas: conexiones SQLite de dos fixtures Windows quedaban
abiertas porque context manager sqlite3 no las cierra; se usa closing explícito.
Primera suite completa detectó dos expectativas viejas de versión: self-test
ahora9 y versión futura rechazada10, mismas guardas. Son cambios por schema9,
no omisiones nuevas ni deadlines ampliados. No atribuimos timeouts históricos
de arranque Edge a estas correcciones.

Siguiente: publicar/verificar propios commits (Web primero por el pin del bridge),
auditar creadores centrales y fijar snapshot original dentro de creación v2 aun
sin MQTT; después feed/ingress/rechazo durable sin bypass v1, timer/restart e
IPC/UI autorizados. #27/Fase31 OPEN; cámara/calendarios/HIL/manuales/aceptación
pendientes. Ninguna DB del usuario, Jetson, servidor, credencial o hardware tocado.

## Corte anterior2026-10-25 — endpoint de autoridad central implementado

Push autorizado Web2c91463 y Desktop76df5ea/690c3e9 cumplido en ese orden.
CI Web40179030526 SUCCESS backend/frontend; propia Desktop40179043202 terminó
con spine SUCCESS y job/global FAILURE SOLO uploader/cuota09:20:02Z. Protocol18,
Edge416/9.035s, peer2, Desktop2357/249.552s enumerados; MariaDB19/109 PASS2.98s,
fresh/upgrade registro45 checks y autoridad27 checks PASS, Laravel perfil216/2813
PASS3.50s, harness real4/1.603s y Android BUILD SUCCESSFUL8m48s, spine9 pasos PASS.
Sin rerun/borrado/pago ni verde integral. El endpoint permanece LOCAL6663fd3 y NO
está cubierto por esa CI publicada. Pin inmutable/cobertura preparados en CI
Desktop existente, sin nuevos workflows/jobs/artefactos. #27/Fase31 OPEN.

POST /api/v1/sites/{site_key}/sync/control-authority usa autorización Edge
existente, sync:write y sitio/dispositivo configurados antes del cuerpo o lookup
de recibos. Humano admin no sustituye al dispositivo; credencial revocada no
recupera duplicados. JSON UTF-8 estricto, objeto cerrado/plano, máximo4096bytes,
sin claves duplicadas (incluidos escapes equivalentes) ni enteros coercionados.
Idempotency-Key canónico debe igualar change_uuid. Respuestas201/200 originales;
409 no rebasa,422/413 no persisten,503 sanitizado,429/Retry-After existente.
No desired/reported, órdenes ejecutables, MQTT ni ACK por aceptar metadata.

50 escenarios HTTP nuevos y un contrato OpenAPI: initialize→local→renew→return,
recibo histórico/respuesta perdida, UTC no causal, autorización antes de parsing,
28 mutaciones compartidas, revocación real bearer, scope/body/config, idempotencia,
4096 exactos/4097, JSON malformado/UTF8/surrogate/profundidad/claves repetidas,
actor recovery/ámbito/actuador/facto ausente, command único en todo historial,
rollback INSERT/UPDATE cabeza y Core v9 ausente sin auto-migración. Comprueba
commands/outbox/estados físicos intactos, no solo HTTP status.

Laravel completo529 PASS/4586 aserciones Windows30.26s. Focal contrato/API/OpenAPI
86/1645 PASS Windows3.72s y Linux70.30s sin red. Warning Linux de cache Pest al
finalizar en vendor readonly, exit0; no permisos modificados. Pint/sintaxis/diff
PASS. Diez pruebas contratos/pins/frontera PASS1.567s, ocho checks espejos/
manifiesto PASS y parser PowerShell PASS. Sin SQL ni dependencias nuevas;
repository transaccional solo actualiza su comentario. Pruebas previas MariaDB
fresh/upgrade/rollback/concurrencia conservadas abajo, no repetidas sin cambios.

Próximo tramo: persistencia causal y publicación ordenada en SQLite/outbox/Sync
Edge ya existentes; no otro store de ejecución, owner, backend o worker. Primero
registro de intención local y recibo durable; después transición y recibo durable,
preservando cuerpo/UUID ante reinicio/respuesta perdida y bloqueando dependientes
cuando haya conflicto. Después writers/feed/ingress v2 y rechazo durable, timer/
restart/admisión IPC/UI. No activar WRITE humano ni hardware antes de completar
la barrera. Cámara/calendarios/HIL/manuales/aceptación siguen pendientes.

Contraste de código para ese tramo: `SyncCoordinator.flush_once` ya registra
un hecho local acotado antes del batch; `SqliteEventStore.register_command`
conserva payload/hash originales y outbox dentro de transacción. Reutilizar
esa transacción/flush y el adapter HTTPS `CentralApi`, no otro worker. El origen
local admitido actualmente es `smart_rule`, NO recuperación humana: no etiquetar
una orden humana como regla para eludirlo. Toda ampliación de admisión/actor debe
ser explícita y probada antes de conectar IPC WRITE. Este corte no la implementa.

## Corte anterior2026-10-24 — Core v9 y almacenamiento central preparados

Push autorizado Web5e203a7 y Desktop05165e3/00f6232 cumplido, Web primero para
el pin compartido. Web CI40153085531 SUCCESS:478/4336, cuentas MariaDB12/100,
frontend/audit/build PASS. Desktop propia40153096908 TERMINADA: spine SUCCESS,
job/global FAILURE SOLO uploader/cuota. Protocol18, Edge416/9.131s, peer2,
Desktop2357/251.685s, MariaDB registro5/34, Laravel216/2813 PASS;
harness real4/1.504s y Android BUILD SUCCESSFUL9m17s, spine8 pasos PASS. No rerun.

Web2c91463 LOCAL implementa `ControlAuthorityRepository` todavía SIN ruta ni
writer activo. Desktop76df5ea LOCAL prepara fresh Core v9/migration009 aditiva, tres tablas:
hechos/recibos inmutables, cabeza scoped y snapshots originales de órdenes.
Catálogo bloqueado incluso al inicializar; recibo exacto resuelto ANTES del
predecesor. Duplicado antiguo no retrocede la cabeza ni cambia su timestamp.
Actor local_recovery y scope se contrastan con registro DEC-094 ya admitido;
un command original no renueva dos veces en todo el historial. Snapshot exige
transacción de creación y cabeza automática, conserva la versión original
incluso con MQTT apagado. Helper NO conectado a escritores antiguos, sin backfill,
despacho, desired/reported o ACK. No prueba todavía temporizador ni I/O manual.

Fresh y upgrade v8→v9:27 checks PASS, conserva orden v1/fechas/outbox y no rellena
generaciones. Core oficial COMPLETO:42/42 integridad, esquema y limpieza PASS,
upgrades v2→v7 y registro fresh/v7→v8 (45 checks) PASS; autoridad incluida en
verificador oficial. Rollback probado de DATOS (hecho+receipt+cabeza y nueva orden
con snapshot); DDL MariaDB NO es transaccional ni se anunció downgrade automático.

MariaDB API Windows19/109 PASS16.70s (cinco previos+14 nuevos), Linux14/75
PASS99.18s. Casos: inicialización/sucesores concurrentes con espera real InnoDB,
recibo perdido, duplicado histórico, actor/scope incorrectos, reutilización de
comando, falla en INSERT/UPDATE cabeza, snapshot congelado, falta de cabeza/local,
rollback y status físico separado. PHP full478/4336 PASS33.79s; Pint/diff PASS.
Linux readonly advirtió al escribir cache Pest al terminar, tests/exit0; sin
permisos vendor alterados ni timeout ampliado. No código Edge runtime modificado.

Incidencias: primer harness paralelo tuvo un timeout de worker (12/13), seguido
de13 PASS7.53s. Se reforzó bombeo de ambos stdin y prueba explícita de contención,
sin usar ese PASS como demostración de solapamiento. Detector INNODB_TRX devolvió
cero aunque SHOW PROCESSLIST mostraba consultas Statistics. Contraste directo
SHOW ENGINE INNODB STATUS confirmó DOS transacciones LOCK WAIT sobre índice
actuators_uq_actuator_key, con thread IDs exactos. Detector pasó a esa evidencia,
conservando deadline10s/worker30s y resultado201/409 o201/200. Windows13/72
PASS10.82s antes del caso adicional UPDATE; suite final19/109 y Linux14/75 arriba.
Esto explica el fallo del detector, no atribuye todos los timeouts históricos a
una causa única. No aserciones debilitadas ni reintentos CI.

Contratos/frontera10 PASS0.698s, ocho espejos/manifiesto PASS; cuatro bloques DDL
fresh idénticos a migration009 y siete parsers PowerShell PASS. Primera ejecución
Python restringida quedó detenida: cancelados solo procesos propios del verificador;
ejecución nativa autorizada pasó. No se interpretó como fallo de producto.

CI existente reutiliza fixture MariaDB con opción All para las dos suites y añade
v9 fresh/upgrade al spine; pin inmutable Web2c91463. No workflow/job/artefacto nuevo.
Próximo tramo: endpoint de autoridad en misma API con autorización Edge/site/device,
JSON UTF-8 estricto/4096bytes, receipts originales y conflictos; luego publicación
ordenada Edge/SQLite existente, writers/feed/ingress v2, timer/restart e IPC/UI.
NO human WRITE, servidor, Jetson, credenciales ni DB del usuario modificados.

## Corte anterior2026-10-24 — contrato de autoridad preparado, todavía inactivo

Push4a7a68c/e5eba23 cumplido; propia CI40151191083 sobree5eba23 terminó con spine
SUCCESS y job/global FAILURE solo uploader/cuota. Edge400/9 skips8.888s,
Desktop2356/9 skips244.731s, Protocol18/peer2/MariaDB registro5/34 PASS;
harness real4 PASS1.287s, Android BUILD SUCCESSFUL8m53s y spine8 pasos PASS.
Sin reintentos remotos, borrados o pago. No cubre los contratos nuevos.

Web5e203a7/Desktop05165e3 LOCALES implementan schema/fixtures espejados y
validadores puros de control-authority v1 + command-request v2. Especificación
canónica: `Web/docs/sync/control-authority/v1/README.md`; copia JSON Desktop en
`protocol/control-authority/v1/`. No listener, API activa, DB nueva, temporizador,
producer, writer MQTT o permiso humano añadidos. No cambia v1/DEC-094/serial.

Una generación opaca UUID enlaza al predecesor exacto por sitio/dispositivo/
actuador. Inicialización, intervención y devolución automática son cambios
distintos; otra orden humana NUEVA puede renovar, repetir UUID/polling no.
Receipt validado liga UUID/hash original, no ACK ni vigencia de cabeza actual.
Precondición en command-request v2 debe guardarse al crear la solicitud; una
versión anterior o local falla aunque el mensaje conserve TTL. Cambiar también
la versión al devolver a automático invalida órdenes creadas durante el periodo.
No ordenar relojes/UUIDs, rebasar silenciosamente ni convertir v1 recibido a v2.
Estos tests no prueban que una DB ya lo persista o que un actuador lo ejecute.

Verificación:16 pruebas nuevas Python y16 PHP con mismos goldens/hashes,28
mutaciones inválidas compartidas y10 escenarios causales.478 Laravel/4336 PASS
Windows19.62s;31 focales PHP Linux/308 PASS20.96s (contrato, registro y MQTT).
El perfil Linux readonly emitió warning de cache Pest al terminar; tests PASS,
sin hacer escribible vendor. Edge416 completos: Windows372 PASS/44 skips25.975s;
Linux en filesystem nativo409 PASS/7 skips20.456s. Contratos/frontera10 PASS0.663s,
ocho checks de espejo/manifiesto PASS; compileall/Pint/diff PASS. Sin frontend,
SQL, dependencias, Core persistente, Mobile, hardware o Jetson modificados.
CI existente agrega mirrors/pin inmutable de Web y su test; no workflow nuevo.

Incidencias de esta verificación (no ocultar): primer test Python intentaba
fracción .1, no admitida por ISO parser Python3.10/v1; contrato nuevo se concretó
sin fracción/con3/con6, preservando precisión canónica existente y sin cambiar v1.
Primera llamada PHP restringida no pudo abrir bootstrap; ejecución nativa
autorizada pasó sin instalar/cambiar vendor. Linux desde montaje Windows:
dos timeouts de arranque simulado (admin parent y endpoint fallido),416 casos/
95.848s; ninguno en el contrato nuevo. Contraste temporal nativo inicial omitía
services/local_read_client.py y terminó con ocho errores29.104s, incluidos fallos
al cargar ese cliente. Incluir services corrigió la copia, no los tests, y416
pasó20.456s. Se mantuvieron
debug, asserts, deadlines y skips. El contraste muestra sensibilidad al entorno,
no demuestra causa única ni resuelve definitivamente la incidencia de arranque.

Pendiente de autorización push de ambos repos y CI propia. Después: storage
durable/recibos/cabeza por actuador y precondición original con instalación/upgrade
temporal; solo después endpoint/orden de publicación, v2 ingreso/rechazos,
timer/restart y admisión IPC/UI. No hay WRITE humano ni aceptación física nueva.

## Corte anterior2026-10-24 — registro publicado; auditoría de arbitraje

Desktopecc259d/00ec5a2 PUBLICADOS en feature/db-v2; registro original y recibo
durable antes de resultados implementados. La auditoría histórica de secciones
1–3 describe el punto anterior al registro, no su ausencia actual. Evidencia
de esa implementación: DESKTOP_LOCAL_COMMAND_STORAGE.md. CI propia40146797973;
resultado exacto en CURRENT_STATE. Este corte NO habilita control humano local.

### Lo comprobado en el código actual

- DEC-076 y CommandCoordinator::submit: un command external crea un hold por
  actuador de300s por defecto. SmartRuleRunner lo consulta antes de solicitar
  una orden. No es un bloqueo entre dos órdenes externas ni entre transportes.
  Fix local4a7a68c añade esa consulta también ANTES de reenvíos del coordinador
  de origen smart_rule; no habilita autoridad humana ni cancela I/O ya iniciado.
- DesktopCommandIngress es interno, sin autenticación humana. MQTT/HTTPS
  catch-up pasan por él como external; v1 no distingue manual de calendario.
  La recuperación humana solo autoriza lecturas; no reinterpretar external
  como local_recovery ni habilitar run_for/dosificación por analogía.
- MqttIntentIngress conserva solicitudes no despachadas para recuperación.
  CommandHandoffBlocked también las difiere: usar ese error para rechazar una
  orden por autoridad permitiría que reapareciera después. Haría falta un
  rechazo durable diferenciado y su resultado central, no solo otro mensaje UI.
- CommandCoordinator::recover_pending reintenta con UUID/TTL/sesión originales.
  No arbitra external contra external ni compara una revisión por actuador.
  Fix4a7a68c solo añade el hold externo para smart_rule. Una orden posiblemente
  enviada no puede declararse cancelada ni reemplazada solo por perder respuesta.
- MQTT v1 valida expires_at, identidad y UUID, no una generación de autoridad.
  Catch-up comparte inbox/dedupe; ninguno prueba que una solicitud central
  todavía vigente sea posterior a una intervención local. Comparar relojes
  servidor/Jetson o confiar en que la cola ya se vació no resuelve esa frontera.
- La tabla actuator_authority_holds existente solo conserva actuador, UUID,
  hold_until y updated_at. No contiene propietario local, generación o fence
  remoto. El registro de hechos aceptado por DEC-094 no añade esos permisos.

Diagnóstico reproducido con el fixture real SmartRuleRunnerTests, SQLite
temporal, FakeClock/FakeSerialTransport y sesión física simulada activa:
dos órdenes external distintas fan ON→OFF son admitidas pese al hold activo.
Sin ACK, avanzar800ms y llamar recover_pending produce estados de wire
`1,0,1,0`. No prueba un fallo del Arduino ni ejecución física, pero demuestra
que ese hold NO es arbitraje entre escritores ni una barrera contra reintentos
anteriores. No se envió ninguna orden local_recovery ni se cambió runtime.

### Política funcional aceptada — implementación WRITE todavía pendiente

Respuesta explícita del usuario2026-10-24: «Sí, cinco minutos y devolución
automática». DEC-095. La política siguiente está aceptada, no implementada;
el mecanismo de precondición/versionado aún debe concretarse y probarse.

Mantener la precedencia safety física y la clase external de DEC-076. Para el
primer control humano local limitarse a set_state de water_pump/led_lamp/fan:

1. Una orden local autenticada admitida reserva **solo ese actuador durante
   cinco minutos**, reutilizando la duración por defecto actual. Durante ese
   periodo reglas/calendarios no lo cambian y las solicitudes centrales de ese
   actuador se rechazan de forma durable/visible, no se encolan para ejecutarse
   después. Los otros actuadores y la cámara siguen operando normalmente.
2. Al vencer se devuelve automáticamente a la automatización con información
   actual, sin obligar a pulsar Actualizar o devolver control. No reproducir
   ocurrencias perdidas. Cerrar UI/sesión no envía OFF ni adelanta ese vencimiento;
   tampoco mantiene encendido un actuador contra sus límites físicos.
3. Antes de admitir la intervención resolver la evidencia de órdenes ya
   iniciadas del mismo actuador. Si su resultado es incierto, consultar y mostrar
   pendiente/no disponible; no enviar una orden contradictoria fingiendo cancelación.
4. Rechazar después también solicitudes remotas antiguas todavía en tránsito.
   Concretar una precondición/versionado de autoridad verificable por API y Edge,
   sin deducir prioridad por UTC. MQTT v1 estricto no admite campos silenciosos:
   revisar el contrato aditivo antes de implementarlo; sin vía legacy que eluda
   esa barrera. Hasta demostrarla, WRITE humano continúa deshabilitado.

Se descarta exigir una liberación manual como flujo normal: impediría que las
reglas recuperaran ese actuador sin otra acción. Un UUID repetido o el polling
de sensores no renuevan el periodo; otra orden humana nueva requiere admisión
autenticada propia. Aceptar esta política no autoriza hardware,
deployment, provisión real ni cambios incompatibles de contratos.

Verificación de la base sin modificar código:52 casos focalizados PASS Windows
3.013s/Linux aislado sin red4.009s (runner, MQTT ingress, catch-up, registro Sync,
ingress Desktop).24 adicionales de application_flow/physical_session PASS
Windows1.044s: evidencia incierta/QUERY, TTL, retries y sesiones anteriores.
No son pruebas del control humano aún ausente. Para implementarlo:
probar conflictos/concurrencia y UUID estable, respuesta perdida, rechazo sin
replay, vencimiento y cambios de reloj, reinicio/rotación/logout, órdenes ya
iniciadas, scope por actuador y sincronización central del rechazo sin fake ACK.
No se añade otro coordinador, DB, cola, worker ni botón de actualización.

### Corrección local de DEC-076 durante esta auditoría

4a7a68c añade nueve líneas al coordinador existente, sin SQL/contrato nuevo.
Antes, una regla ON pendiente podía reenviarse desde recover_pending tras un
external OFF, aunque el runner ya respetara el hold. La regresión nueva falló
en assertFalse(recovered.sent) sobre el código anterior. Ahora conserva la
intención/autor/estado/contador, no reenvía COMMAND mientras exista hold del
mismo actuador y deja progresar expiración/QUERY de resultados inciertos.
No afecta otros actuadores ni permite enviar si falla la lectura de autoridad.
No pretende cancelar bytes ya entregados/en espera dentro del transporte,
arbitrar external contra external ni implementar la futura prioridad humana.

Tres regresiones nuevas: reopen+hold+QUERY sin fake terminal, scope por actuador
y error del store sin bypass.79 focales PASS Windows4.317s. Suite completa400
enumerados: Windows356 PASS/44 skips29.282s; Linux393 PASS/7 skips61.652s.
Compileall/diff y contratos/frontera9 PASS0.503s. Sin cambios a fixtures/espejos
compartidos, DB persistentes,
Web/Mobile, hardware o Jetson. Propia publicación/CI de4a7a68c aún pendientes.

Incidencia conservada: primera suite Linux400 tuvo un timeout READY del runtime
simulado (66.219s); ya había ocurrido en el corte397.20 ejecuciones focalizadas
instrumentadas PASS41.032s, y suite completa repetida con health/exception tracing
PASS61.652s. Las excepciones impresas por ese tracing corresponden a casos que
inyectan fallos deliberados; el runner final no reportó fallos. No hubo cambio a
deadlines, tests omitidos, runtime o fixtures para conseguir el PASS. No se logró
reproducir con diagnóstico ni determinar una causa estable: NO dar esa incidencia
por resuelta ni atribuirla a SO/carga. No se reejecutó CI remota.

### Siguiente contrato técnico acotado (diseño; no implementado)

Auditoría read-only Web66b1333: ControlRepository::createCommand guarda intención
y llama MqttIntentOutbox en la misma transacción; SyncCommandFeedRepository
reconstruye el envelope desde actuator_commands, incluso sin MQTT habilitado.
Por eso la precondición debe guardarse **al crear** cada solicitud central y
conservarse tanto en MQTT como en catch-up. No adjuntar la versión más reciente
al publicar/releer: convertiría una orden vieja en vigente de forma silenciosa.

Preparar generación durable por actuador, reconocida por la misma API con
identidad Edge. Cambiarla al iniciar una intervención y al devolver control:
de lo contrario una solicitud creada durante el hold podría llegar justo después
y pasar. Sin cambio a desired/reported ni despacho por publicar esa generación;
el registro histórico DEC-094 mantiene su significado y esquema intactos.
Orden/reintento de publicación deben impedir regresión tras reconexión; una
respuesta perdida no crea otra intervención. MQTT v1 queda estricto, sin campos
injertados: evolución explícita y acotada para ejecución con precondición.
Órdenes sin esa evidencia no pueden eludir el arbitraje una vez activado.
Concretar DTOs/fixtures, rollout, conservación ante restart y recibo de rechazo
antes de SQL/productores; no otro backend, réplica general o flujo humano API.

## Auditoría histórica anterior al registro

2026-10-24. Desktop base `1ff9034`, Web base `de771ea`.
Estado: **auditoría completada; registro local propuesto, no implementado ni aceptado por este documento**.
Actualización posterior2026-10-24: usuario autoriza preparar el contrato y
publicar el checkpoint; DEC-094 acepta ese alcance, no WRITE. Contrato puro
Web591f9f9/Desktop5527208 preparado localmente; DESKTOP_LOCAL_COMMAND_CONTRACT.md
describe evidencia, CI previa y siguiente unidad. Las secciones siguientes
conservan el corte de auditoría anterior, no un registro de ejecución ya activo.
#27/Fase31 sigue abierta. Ningún acceso WRITE local, despliegue o hardware habilitado.

## 1. Resultado verificable

La recuperación de lectura y su herramienta sudo no bastan para activar control.
Falta conservar y registrar la intención original local antes de sincronizar sus
resultados. Subirla como nueva solicitud central sería incorrecto: podría volver
a despacharse. No hace falta otro servidor, DB, coordinador o botón de actualización.

| Frontera auditada | Evidencia de código | Consecuencia |
|---|---|---|
| Admisión física Edge | `edge/src/hydrobox_edge/application/command_coordinator.py::submit` persiste request, TTL, wire/session y origen antes de I/O; solo admite `external`/`smart_rule` | Reutilizar ese owner. El registro actual no identifica un operador de recuperación. |
| Proveniencia de reglas | `smart_rule_runner.py` llama submit antes de `record_smart_rule_intent`; `event_store.py` hace UPSERT por actuador | Esa fila mutable no es un historial inmutable por orden ni garantiza la proveniencia antes del primer envío. No reconstruirla por el estado más reciente o por un UUID. |
| Ingress Desktop | `desktop_command_ingress.py` transforma set_state/run_for; no autentica personas | Puerto interno, no endpoint humano local. No exponerlo directamente. |
| Mapper Sync v1 | `sync_v1_mapper.py` tiene lista cerrada de topics; `command.received` solo admite transport mqtt/https | No inventar transport local ni colar un evento desconocido. Los resultados no contienen la intención completa. |
| Ingestión central | `Web/app/Repositories/Core/SyncIngestRepository.php::command` exige UUID preexistente | Un resultado local desconocido acaba rechazado, no registrado. |
| Control central | `ControlRepository.php::createCommand` crea pending, cambia desired_state y añade MQTT outbox | NO reutilizar este flujo para importar hechos históricos. |
| Catch-up | `SyncCommandFeedRepository.php::page` selecciona pending/sent no vencidos sin distinguir origen | Insertar una orden local pendiente sin exclusión explícita puede convertirla en una nueva solicitud ejecutable. No esconderla fingiendo ACK/fallo/vencimiento. |
| Recibos | Ingest crea recibo rechazado terminal; `SyncCoordinator` conserva rechazo y retira item pendiente | Registrar primero; un alta posterior no repara un evento ya rechazado. Mantener UUID, no regenerarlo para eludir deduplicación. |
| Evidencia antigua | Ingest aplica ventana automática de 30 días | No ampliar esa política ni prometer reconciliación ilimitada por este cambio. |

Estas son fronteras de código/pruebas sintéticas, no validación física de la Jetson.
El coordinador evita replay automático entre sesiones físicas; eso no demuestra
que una orden remota antigua no desplace una local reciente: el arbitraje WRITE
continúa siendo un gate independiente.

## 2. Fallo corregido durante la auditoría

Al repetir un batch previamente rechazado, Web devolvía `status=duplicate` con
`error` no nulo. Tanto el adapter HTTPS como el coordinador Edge rechazan esa
combinación. Una respuesta perdida podía dejar el envío pendiente sin poder
consumir su recibo terminal aunque Web ya hubiese guardado el rechazo.

Corrección mínima en `resolveExistingReceipt`: el recibo de éxito previo continúa
siendo duplicate sin error; el rechazo previo continúa rejected con su código.
No modifica el recibo almacenado ni reejecuta proyecciones, crea órdenes, altera
permisos, cambia schemas/fixtures o convierte un error en aceptación.

La regresión Laravel envía un resultado para UUID desconocido, verifica rechazo,
inserta después la orden SOLO en SQLite de prueba y repite el mismo batch:
continúa rechazado, un recibo, cero eventos proyectados y orden aún pending.
El harness Edge→adapter HTTPS→Laravel simula pérdida de respuesta tras commit y
reapertura SQLite: reintenta el mismo resultado, guarda rejected, deja cero items
pendientes y no crea ni cambia ninguna orden de control. Bridge por stdin en vez
de red/TLS real; reloj/credenciales sintéticos, sin serial ni hardware.

## 3. Propuesta acotada para el próximo tramo (aún no autorización WRITE)

1. Conservar en la **misma transacción de admisión local**, antes de I/O, una
   proveniencia inmutable por command_uuid y la intención completa: actuador,
   set_state/estado, UTC admitida y evidencia de sesión física. Para recuperación:
   principal_uuid local/generación del acceso verificado, sin token/password ni
   identidad API inventada. Para reglas: UUID/versión/evidencia, no la fila mutable
   del último actuador. No rellenar proveniencias antiguas que no puedan probarse.
2. Añadir un registro de intención Edge versionado a la API Web existente,
   separado semánticamente de crear una orden ejecutable. Concretar su schema,
   operación OpenAPI, límites y golden fixtures antes de implementar. El principal
   Edge autenticado fija sitio/dispositivo: el actor local es una atribución
   auditada por ese dispositivo, **no una cuenta central ni privilegios nuevos**.
3. Persistir orden histórica y metadata de origen/idempotencia de manera atómica
   en Core. Mantener estado pendiente si no hay evidencia: registrar admisión no
   demuestra envío/ACK. Excluir ese origen de TODO feed/publicador de ejecución,
   independientemente del estado o vigencia. Sin MQTT outbox ni cambios a
   desired_state por importar historia; reported cambia solo con evidencia válida.
4. Mismo UUID + misma identidad y cuerpo canónico devuelve el mismo recibo.
   Colisión con orden central/otro dispositivo/payload distinto es conflicto,
   sin apropiarse de la orden ni modificarla. Revisar también los endpoints humanos
   que buscan UUIDs existentes; coincidencia de payload no autoriza cambiar origen.
5. Edge conserva admisión/registro pendientes durables mientras no haya conexión.
   Solo después de aceptación/duplicado exitoso del registro envía los resultados
   dependientes con los UUIDs originales. Una respuesta perdida repite **registro
   de hechos**, nunca ejecución física. El rechazo de registro queda visible y no
   libera sus resultados como si se hubiese aceptado. No bloquear telemetría ajena.
6. Empezar con set_state reversible y proveniencia local demostrable. Dosificación,
   calibración, apagado global y calendarios necesitan sus contratos/evidencias;
   no admitirlos por analogía. No interpretar esta primera unidad como todo offline.

Core necesitará evolución **aditiva**, con fresh install y upgrade desde versión7
en MariaDB temporal; SQLite Edge necesitaría migración solo si añade estructuras.
Auditoría de implementación posterior2026-10-24: b9a11f0 reutiliza payload/hash
idempotentes de command_inbox para procedencia original, por lo que Edge sigue
v7 sin tabla ni migración nuevas. Ver DESKTOP_LOCAL_COMMAND_STORAGE.md para
estado/evidencia vigente; esta sección conserva la propuesta del corte inicial.
No aplicar nada a DB persistentes ni activar UI WRITE como efecto de aprobar el
registro. No otro repositorio API ni transporte de ejecución.

### Verificación necesaria de esa implementación futura

- Registro repetido/concurrente, mismo UUID distinto contenido/origen/dispositivo,
  y sitio/scope no autorizado; ninguna colisión modifica la orden existente.
- Fallo/rollback de admisión antes de serial: cero envío. Proveniencia disponible
  tras crash entre admisión y primer I/O; no inferir un resultado desconocido.
- Respuesta de registro perdida, reinicio y resultados adelantados: no hay ACK
  falso, resultado rechazado terminal ni segundo COMMAND por sincronizar.
- Órdenes locales pending/sent/terminales ausentes de catch-up y MQTT; UUIDs
  centrales siguen funcionando con sus contratos actuales.
- Sin conexión sigue la ejecución autorizada local sin esperar aceptación central;
  solo la exportación de resultados depende del recibo central.
- Telemetría y resultados de órdenes centrales siguen drenando; pendientes locales
  rechazados quedan auditables, sin loops de replay ni actualización manual obligada.
- No cambiar implícitamente ventana30d, TTL físico, reglas de seguridad o prioridades.

## 4. Evidencia del checkpoint

- Regresión Laravel nueva: FAIL reproducido antes del fix (duplicate vs rejected).
- Después: suite Laravel completa **416 PASS, 3877 aserciones** por plataforma:
  Windows20.76s y Linux185.43s, sin omisiones.
- Sync Laravel/contratos: **18 PASS, 149 aserciones**, Windows2.90s/Linux23.91s.
  Linux sin red, fuentes read-only y storage efímero; warning de cache de resultados
  Pest por vendor read-only, no fallo de las pruebas ni cambio de permisos.
- Harness real Edge/Laravel SQLite temporal Windows: **2 PASS, 1.727s**, incluida
  pérdida de respuesta/restart/rechazo durable. No equivale a TLS/serial/HIL real.
- Fronteras sync/mapper/HTTPS/reglas/ingress: **28 PASS**, Windows1.188s/Linux1.467s.
- Primera variante del fixture usaba command.received incompleto; se sustituyó por
  resultado de expiración válido y reloj controlado, sin inventar transport local.
  Primer comando focal usó cwd equivocado; repetido desde Edge con todos los casos.
  Primera invocación PHP Linux duplicó entrypoint; corregida sin modificar imagen.
- La ampliación a toda la suite Linux dio inicialmente18 fallos de vistas y398
  PASS180.02s: la reproducción focal mostró `Please provide a valid cache path`.
  El tmpfs nuevo de storage no tenía framework/views. Se prepararon esos directorios
  SOLO en tmpfs del contenedor y se repitió la suite; no se cambió producto para
  reparar el entorno ni se omitieron los casos. Repetición completa416 PASS/3877
  aserciones185.43s, incluida la vista SCADA antes fallida. Cache Pest también en
  tmpfs, sin el warning de vendor read-only de la primera corrida focal.

No cambios frontend/Mobile/dependencias, nueva API de registro, migración ni
permisos/secretos reales en esta unidad. Publicación nueva conserva aprobación humana.

CI propia del checkpoint previo `1ff9034`, corrida40088922331 terminada: paso
ecosystem PASS; job/global FAILURE únicamente uploader/cuota11:27:07Z. Protocol18,
Edge353/6 skips6.951s, peer2, Desktop2353/9 skips229.928s, Web131/2152 aserciones,
Android BUILD SUCCESSFUL8m51s, mirrors/Sync/MQTT mTLS/contrato7/ecosistema6 pasos
PASS. Esa CI NO incluye Web754c685 ni Desktop084e147 locales. Pin Desktop nuevo
exige publicar Web primero. Sin rerun, borrar artefactos, pagar o afirmar verde integral.
