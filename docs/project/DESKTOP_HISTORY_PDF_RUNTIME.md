# PDF — integración activa Main / Home / Historial

2026-10-18. Desktop #27 / Fase31 / PERF-01 OPEN, DEC-084 Accepted.
Wiring39cb56c publicado conda07c43, propia CI39176573535 SUCCESS amd64/ARM64
intento1,1277/1232 UI/API (1 skip OpenAPI cada uno),31 pruebas activas confirmadas
en ambos y pipeline/artifacts conservados. Auditoría posterior sin runtime nuevo:
DESKTOP_HISTORY_ACTIVE_RETENTION.md. No repetir este push ni atribuir su CI
a las nuevas guardas de retención todavía locales.
Preparación92a0fb0/e256be6 publicada por autorización explícita. Propia
CI39152302086 SUCCESS amd64/ARM64 intento1, SHA exacto
e256be6b3aec13d46589b03525ffacd2153c4ec9:1246/1201 UI/API (1 skip OpenAPI
por job),36 controller/31 job en ambos. Scripts, runtime/renders/lifecycle,
media y artifacts conservados. Sin rerun; CI-01 Node20 sigue separado.
Esa evidencia NO cubre la integración posterior de este documento.

## Ruta activa implementada localmente

ApplicationControlRuntime crea UNA instancia HistoryPDFController bajo Main.
Home usa HistoryView diferida en ambos roles; selecciona esa instancia, no
BackgroundCall ni signal/claim/rename Qt por página. La compatibilidad standalone
sin dueño de proceso conserva sus rutas previas y sus pruebas. No fallback
automático de la ruta activa a rename Qt.

Main expone el token ControlSession emitido por login, distinto en cada login
incluso con el mismo actor/rol. DEV sin ID sigue teniendo un token válido.
READ captura ese token y generación antes de iniciar su worker: ni su resultado
ni su exportación se pueden adoptar tras relogin del mismo actor. No nueva
autenticación, rol, SQL, transacción, destino o formato PDF.

La vista enlaza contexto/snapshot original, reserva antes de abrir el selector
habitual y revalida después de su retorno. Cancelación/error libera solo la
reserva exacta en finally; ni logout ni destrucción de Home la liberan antes.
Snapshot/filas/valores ya son tuples congelados por READ; captura por referencia
sin recorrido/copia completa en Qt. El destino absoluto solo entra al job.

Enmienda aceptada2026-10-19: PDF captura al click datos/periodo/año; nuevas
mediciones siguen actualizando Historial y no cancelan, incluso si esa READ
falla o todavía está en curso. Ready exige intención original/página/filtro/
sesión emitida/lease, no identidad de snapshot o generación de la READ viva.
Referencia a tuplas existentes, sin copia/DB/worker extra; se libera tras
invalidación o entrega/join. La compatibilidad standalone no cambia.
Qt admite
internamente; no segundo diálogo humano. Preparación, rename, cleanup y
diagnóstico son del worker dedicado, sin QWidget/conexión DB. Antes del permiso
se cancela por refresh MANUAL/filtro/hide/destrucción/logout/exit; después se intenta
exactamente una vez aunque cambie el contexto, también si el cambio ocurre
ANTES del syscall pero DESPUÉS del permiso. No retry/rollback ficticio.

Resultado se entrega únicamente al contexto original vigente tras join real,
con busy durante la entrega. La nueva vista refleja busy global hasta terminar
el trabajo antiguo, pero no recibe su resultado. Error usa mensaje genérico;
rename confirmado con fallo de diagnóstico conserva saved y usa advertencia
distinta, nunca «guardado desconocido». Último resultado/counters de proceso
son acotados, sin rutas/filas/actor ni error privado; no son replay UI.
La presentación modal tiene frontera propia: si pierde su padre QObject o falla,
retiene solo un contador de diagnóstico en el proceso, sin log filesystem Qt ni
repetir el guardado. No acceder a la vista destruida al volver del modal.

## Barrera de salida compuesta

Salida corta admisión PDF antes de señales y protege reentrada durante inicio
del cierre. Mantiene Qt/diálogo vivo hasta:

- control/READ, seis OFF y drenaje de telemetría ya admitida;
- avisos/ACK ya iniciados y su join;
- retorno del selector o PDF/cleanup/diagnóstico/join y entrega real.

No comparte ejecutor ni abandona el PDF por detener los timers hijos de Home.
Si control termina primero, muestra los componentes pendientes. Fallos PDF
acumulados aparecen como contadores genéricos en cierre, no éxito/error viejo
de otra sesión. Logging PDF no se añade en Qt: permanece en el job antes de
collect; fallo de arranque sin hilo se retiene en memoria. El finally existente
usa ahora closed compuesto: conserva el bloqueo de instancia y event loop
anidado hasta terminar los tres componentes, incluso tras salida externa del
event loop principal. No timeout de I/O, abort ni garantía ante kill/apagado,
fsync/otros escritores/red/disco/DB/proceso.

## Evidencia local de la enmienda2026-10-19

Implementación30abda9 LOCAL;12 nuevas application_pdf y una active_retention.
291 finales por perfil Windows/Linux PASS sin skips (87.154s/97.707s), compilación
de seis Python y diff check PASS. Pruebas nuevas usan señal de medición/debounce/
Main/History/controller reales, ports sintéticos y temporales; no DB/hardware.
Cubren selector, READ fallida/en curso/coalescida, render, guardado admitido,
cancelaciones explícitas/relogin, año al click, liberación y siguiente export.
No garantía de RSS/latencia ni nuevo transporte. Evidencia pdf-live-export en
QA ignorado del workspace y detalles en CURRENT_STATE. Propia CI requiere push
nuevo por autorizar; CI39285507387 verde ambos pertenece al padre dc17b95.

## Evidencia local original del wiring

31 nuevas pruebas activas en tests/test_application_pdf.py, puertos sintéticos,
archivos temporales y Root/HistoryView reales. Cubren renderer real/subproceso
sin Core, datos frozen, rename no Qt, selector anidado/cancel/error/destrucción,
DEV/operator, READ/relogin, filtro/refresh/hide, fallo del proveedor, permiso
antes de syscall, resultado viejo, advertencia saved, fallo de arranque/rename/
cleanup/log, logging bloqueado, Home real retirado, progreso de los seis OFF
con PDF/avisos bloqueados, ambos órdenes de barrera y finally/instance lock.
Dos prueban fallo/destrucción durante modal y contador acotado sin excepción
escapando del slot.42 focales corregidas Windows PASS; la matriz anterior a
esta frontera de presentación NO sustituye la final corregida.
La cobertura existente de control/avisos y export standalone no se debilita.

Matriz final corregida25 módulos/391 pruebas por perfil, todas PASS sin skips
ni fallos: Windows Qt nativo205.146s, Linux vendor189.895s y venv125.559s.
11 fuentes/tests/workflow congelados con SHA256 idénticos antes/después y al
overlay Linux;10 Python compilados, pip check y diff check PASS. Matriz389
anterior a la guarda modal también PASS, retenida como histórica y NO evidencia
del código final. No comparar tiempos como benchmark/SLA de producto.
QA ignorado del workspace: .hydrobox-review-20261018/pdf-active/final/;
published-ci.json/log en el padre conservan CI de PREPARACIÓN, no la del wiring.
Nuevo módulo en triggers y comandos de AMBOS jobs Linux; guarda de packaging
conserva los anteriores. Propia CI del wiring publicada/verificada arriba.

No nueva suite Core/SQL porque no cambian persistencia/dominio; sin DB persistente,
hardware, servidor, cámara/relay, deployment ni cambios Web/Mobile. No benchmark
de producto ni cierre PERF-01: snapshot/JSON hijo/ReportLab/PDF completos aún
en memoria; paging SQL/volumen end-to-end requieren diseño y evidencia aparte.
Retención residual del snapshot/canvases auditada en el seguimiento test-only
DESKTOP_HISTORY_ACTIVE_RETENTION.md. DEC-085 volumen/paging retirada, no es trabajo
pendiente de implementación; no imponer límites,
truncar filas ni cerrar #27 por este slice. Fases32–34 siguen pendientes.
