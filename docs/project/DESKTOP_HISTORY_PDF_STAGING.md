# Desktop — PERF-01: escritura temporal PDF fuera de Qt

2026-10-12. Solo exportación diferida de Home administrador/trabajador.
Renderer, contenido/JSON, SQL/schema, periodos, contratos, roles y WRITE
de dominio intactos. No figuras Qt en worker ni nuevo destino en el child.

## Auditoría y diseño

La exportación ya renderizaba en background, pero su callback Qt escribía
todo el PDF a un archivo temporal y lo cerraba antes de os.replace. Una
demora sintética de 250 ms en ese helper produjo: enter=0, leave=250 y
timer Qt=250 ms. Es una reproducción de bloqueo, no benchmark de disco real.

Home ahora utiliza un único job para render y staging. Recibe funciones/
datos puros, Event, directorio padre elegido y un emisor de señal queued,
nunca QWidget/figuras. El child Agg/ReportLab continúa sin destino/Core/
secretos. El worker crea un NamedTemporaryFile exclusivo en el mismo padre,
escribe bloques memoryview de hasta 1 MiB, comprueba Event entre bloques y
rechaza escrituras cortas. Cierra completamente el archivo antes de ofrecerlo.

Un PDFStageReceipt plain, protegido por Lock/Event, conserva el ownership:
writing → ready → claimed/done → retired. Qt recibe una señal queued, exige
receipt actual, request/ID/generación/filtro/snapshot actual y reclama el
archivo una única vez. Solo entonces ejecuta os.replace hacia el destino y
registra saved. En finally confirma al worker incluso tras rechazo o error.
La comprobación y reemplazo final no se separan en dos hilos para no autorizar
un reemplazo que ejecute más tarde sobre una sesión ya cambiada.

El worker retiene el slot hasta confirmación y cleanup. Si canceló la vista
antes de claim, retira el receipt y limpia su propio stage. Una señal tardía
no puede reclamar un archivo ya retirado. No se devuelve un Path huérfano
que BackgroundCall descarte al cancelar entrega. QObject.destroyed conecta
un callback solo de Event, sin métodos de QWidget: destruir la vista también
cancela trabajo pendiente y libera su stage sin necesitar callback Qt vivo.
La conexión se retira cuando termina el job; no se acumula por exportación.

Después de claim el worker espera la confirmación, sin unlink concurrente
bajo os.replace. Lease de ready sin claim: 120 s, no timeout destructivo para
un archivo que Qt ya usa. Hide/close/refresh conservan invalidación/cancel y
el slot ocupado; no permiten otro export hasta concluir. Error público fijo,
log solo tipo/operación/outcome; cleanup con warning tipado si no puede retirar
el stage. No str(error), datos, target ni rutas privadas publicados.

`commit_history_pdf` permanece como helper síncrono de compatibilidad; Home
ya no lo usa. HistoryView(defer_load=False)/writer síncrono siguen intactos.
No reescritura del helper BackgroundCall ni cambio de semántica SQL/WRITE.

## Evidencia y límites

18 nuevas regresiones: cancel/publish/claim/ack/retire/lease y claim protegido,
fallo de entrega/timeout/short-write/documento incompleto/cleanup warning,
write lento con timer Qt activo y rename solo Qt, tamaño/threads, reentrada,
hide con slot retenido, fallos de escritura/crear stage/rename, sesión/filtro/
refresh/hide/close/provider cambiados entre stage y commit, destruir vista
durante write o tras ready queued, y cierre anidado en error. Los helpers
sintéticos escriben únicamente en TemporaryDirectory y comprueban target
anterior y ausencia de stages propios. No delete recursivo ni scan global.

Focos finales Windows nativo y Linux vendor/venv system-site-packages:
148/148 cada perfil, incluidos Historial/read/copies/PDF real/cierre/
presentación/visual/Home ambos roles. Compile/pip/diff PASS. 670/670 oficiales,
fresh Core v7/DB temporal/cleanup PASS. Sin layout o
renderer nuevo; no artefacto PDF nuevo que cambie el diseño aceptado, ni nueva
aceptación humana/JetPack. QA externa perf01-staging: archive a889c3f + mounts
explícitos, Linux sin red/.env y wheel pytz pinneado; no dependencias nuevas.

Publicación previa autorizada 7aa6a55/a889c3f cumplida: 38323036901 SUCCESS
amd64/ARM64 intento 1, SHA a889c3f. 510/450 UI/API (1 skip OpenAPI cada uno),
14 copias/JSON y ambos 27 media/controller, runtime/renders/upgrade/remove/
artifacts. Sin rerun ni SIGSEGV nuevo en ese corte. No cubre este sucesor
local; nuevo módulo en triggers y ambos jobs CI, publicación requiere gate.

Seguimiento: 6b16b41/5031915 publicados con autorización, CI 38325214996
SUCCESS ambos jobs intento 1, SHA 5031915: 528/434 UI/API (1 skip cada uno),
ambos 27 media/renders/runtime/artifacts. Audit detecta CI-03: cuatro módulos/
34 tests omitidos en ARM al editar su comando en este slice. No convertir su
verde en prueba de coverage conservada. Fix local separado 1dc30d2 restaura
baseline/guarda; compact READ local 60f3086: DESKTOP_HISTORY_COMPACT_READ.md.
No rerun del SHA defectuoso, no bug Qt/OS demostrado por la pérdida de tests.
Después 1dc30d2/60f3086/87d78f5 publicados, propia CI 38327422582 SUCCESS
ambos jobs intento 1: 549/489 UI/API (1 skip cada uno), guard/cuatro módulos
restaurados confirmados; CI-03 corregida, conservar pérdida histórica.
Stream READ dc5c4a2/535464a publicado, 38330053483 SUCCESS ambos jobs intento 1:
DESKTOP_HISTORY_STREAM_READ.md. PDF page-volume0dc3b51/7407771 publicado,
38333106002 SUCCESS ambos intento1: DESKTOP_HISTORY_PDF_PAGE_VOLUME.md.
Framesdd605e3/gutter38cfeb8 publicados con86100f5/38372793520 SUCCESS ambos
intento1: DESKTOP_BACKGROUND_RETENTION.md y DESKTOP_SIDEBAR_NATIVE_GUTTER.md.
Mi cuenta y temas/clics publicados con4bb4512/38697424027 SUCCESS ambos intento1:
DESKTOP_PROFILE_ERROR_BOUNDARY.md y DESKTOP_THEME_REVIEW_20261015.md.
Sucesor15fd367 libera el documento y memoryviews después de cerrar el
temporal, antes de ofrecerlo/esperar a Qt. Seis nuevas, 730 oficiales/cleanup
y128 focales Windows/Linux por perfil; sin cambiar receipt/rename/guardas.
DESKTOP_HISTORY_PDF_STAGE_RETENTION.md; publicado con51f118f,
CI38699565376 SUCCESS ambos intento1, 591/546 UI/API, seis retención ambos
y ambos27 media/renders/runtime/artifacts. Sucesor input JSON worker:
DESKTOP_HISTORY_PDF_INPUT_STREAM.md; publicado cona9186cc, propia
CI38825858316 SUCCESS ambos intento1, 602/557 UI/API, 11 nuevas ambos.
No rehacer staging ni confundir retención poswrite con streaming del render.

La finalización os.replace, guardas y logging siguen en Qt y pueden costar
tiempo en almacenamiento lento/red. Open/write/close/unlink también pueden
bloquear en el worker: Event se observa entre syscalls, no los interrumpe.
No deadline universal, fsync/durabilidad frente a corte eléctrico o cleanup
garantizado tras kill/pérdida del proceso; puede quedar un stage en esos casos.
No eliminación automática de archivos desconocidos. Snapshot/JSON hijo/PDF
final completos en memoria; input JSON padre ahora temporal worker por lotes.
SQL paging/volumen total/draw visible/escrituras de dominio/
documentación/aceptación aún pendientes. No SLA de cada click ni rendimiento
real Jetson certificado. #27/PERF-01/CTRL-01/OPS-01 abiertos; Web/Mobile sin
cambios, no DB persistente, hardware/servidor/secretos/deployment ni ACK fingido.
