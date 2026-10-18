# Historial — dibujo cooperativo de las gráficas visibles

2026-10-18. Desktop #27 / HD-022 / Fase31 / PERF-01 OPEN. Sucesor de
DESKTOP_HISTORY_RESIDUAL_AUDIT.md. Código70ab7c3 publicado con2d8ce87; propia
CI39147802369 SUCCESS ambos intento1. El checkpoint7387481 ya fue publicado con
autorización; solo documental, no activa Linux package por sus paths actuales.
La CI39144022656 verde prueba el baseline77e785b; la CI propia del dibujo se
registra abajo, sin acreditar el diseño PDF posterior como runtime implementado.

## Implementación publicada

Home administrador/trabajador (`defer_load=True`) usa HistoryGraphLifecycle.
Un QTimer single-shot parentado a la vista agenda cuatro pasos: crear/preparar
figuras/ejes con la plantilla existente; dibujar canvas1; canvas2; canvas3.
Cada paso vuelve al event loop antes de agendar el siguiente (intervalo1ms,
no plazo garantizado). Matplotlib Qt/widgets/ejes siguen exclusivamente Qt.
La rama standalone `defer_load=False` sigue síncrona y no pasa por esta cola.

Solo existe una solicitud pendiente, con referencia al snapshot READ,
actor Core y generación. Abrir/delivery repetida no duplica/reinicia la misma
solicitud; `_graph_in_step` impide timeout anidado o ejecutar otra preparación
durante un draw que procesó eventos reentrantes. Un reemplazo espera al retorno
de ese paso, sin abortarlo. Se revalidan identidad/generación/snapshot/filtro y
desplegable antes/después de cada paso y de la presentación final. No READ/WRITE
SQL, conexiones, workers, dominio, actor/token de control ni transporte nuevos.

Mientras se prepara, el contenido usa el EmptyStateCard existente y oculta los
canvases parciales. La cache se confirma solamente después de los tres dibujos
y de mostrar correctamente el contenedor vigente. Colapsar/cambiar a tabla
cancela pasos pendientes, no READ/PDF; reabrir trabajo incompleto lo prepara de
nuevo. Una cache completa del mismo snapshot se reutiliza. Refresh/filtro/hide/
close invalidan el trabajo mediante el lifecycle READ existente. Destrucción
elimina el timer hijo; las guardas también contienen destrucción dentro de draw.

Error de fábrica/plantilla/draw/presentación invalida el snapshot y exige
Actualizar explícito. Se revocan datos/cache/export antes de un cleanup que
también podría fallar. El boundary de timeout contiene fallos de presentación,
con diagnóstico tipado sin texto privado. Un error de un paso ya reemplazado
no invalida el nuevo READ ni adopta su generación. No retry automático.

PDF mantiene su snapshot puro independiente de abrir o terminar las gráficas
vivas. Tabla15 filas, consulta/freezing/JSON/staging/hijo PDF y rename final no
cambian. Un fallo gráfico sigue invalidando el snapshot/export como antes;
no se relaja su guarda para presentar éxito parcial.

## Regresiones y fallos preservados

18 métodos nuevos sin DB: retorno antes de crear canvases, cuatro pasos/cache
solo al final, eventos Qt entre draws propios, duplicados, colapso/reapertura,
tabla sin consulta nueva, cambio de actor/provider, filtro, refresh durante draw
con éxito/fallo tardío, timeout reentrante, hide/reopen anidado, fábrica/plantilla/
cada canvas fallidos/retry, cleanup fallido, destrucción antes/durante entrega,
PDF mientras el dibujo sigue pendiente, error de presentación final y refresh
desde esa presentación. CI incluye módulo nuevo en ambos comandos/triggers;
la guarda packaging conserva módulos previos y comprueba esa inclusión real.

El test de apertura contra el baseline7387481 archivado falla: tres llamadas
a FigureCanvas antes de devolver control. No es fallo de Qt/SQL; es el trabajo
síncrono que se intenta retirar de esa llamada. Log negative-baseline.

Primer foco37 falla5/errors6 porque las pruebas previas inspeccionaban figuras
inmediatamente después de abrir. Ahora esperan terminación explícita del job,
conservando sus aserciones de demanda/cache/errores/cleanup/roles. Primer módulo
nuevo16 falla1 porque el mock contaba también repintados nativos tras show:
ahora distingue pasos propios mediante `_graph_in_step`, sin prohibir resize/
exposición legítimos. Foco64 falla1 en aserción de parent después de que Qt ya
procesó deleteLater de una fábrica parcial; el test captura parent/ocultación
al retirar el canvas y conserva comprobación de layout vacío/retry.

Dos negativos adicionales fallan en el primer diseño local: cache marcada
antes de presentación exitosa; refresh desde hide del placeholder seguido por
show incondicional de canvas viejo. Fix conserva solicitud hasta final y
revalida antes/después de la presentación. Foco66 corregido PASS39.012s.
No declarar esos cortes anteriores verdes ni atribuirles evidencia final.

QA ignorado `.hydrobox-review-20261018/history-cooperative/`, archive7387481
y overlay explícito de ocho archivos producto/tests/workflow. Hashes congelados
y comparados con overlay antes de las matrices finales. Resultados finales y
mediciones se registran en CURRENT_STATE; no se repite DB Core por este cambio
solo de presentación: no cambian models/repositories/services/SQL/PDF renderer.

Matriz final de22 módulos, **293/293 PASS por perfil**, sin skips: Windows Qt
`windows`180.707s; Linux offline vendor172.402s y venv system-site-packages
139.847s. Incluye Historial/PDF real/READ/demanda/volumen/staging/retención,
presentación/temas/Home/cierre y control/avisos activos. Los ocho hashes de
fuente/tests/workflow coinciden con el overlay y permanecen iguales al terminar.
Compilación, pip check y revisión diff/staging PASS. Sin otra suite Core temporal,
SQL/upgrade ni nueva aceptación humana/HIL. Push70ab7c3/2d8ce87 autorizado y
cumplido: propia CI39147802369 SUCCESS ambos intento1 sobre
2d8ce87bea6a02ead8b8494a90085cb60c43fd0b.1179/1134 UI/API (1 skip por job),
18 nuevas/15 demanda/22 READ/16 PDF/27 alert_review/20 application_alerts/
27 application_control y cobertura previa ambas;15 scripts/ambos27 media/
runtime/renders/lifecycle/tres artifacts PASS. Sin rerun; CI-01 sigue separado.

## Caracterización, no SLA

Una pasada Windows sintética, mismos fixtures sin DB y filtros Todo/mes/año,
desplegable cerrado antes de cambiar cada filtro: retorno de apertura baseline
**264.746/162.851/301.693ms**, nuevo **1.629/1.016/1.513ms**. El pipeline real
registra cuatro pasos y eventos Qt entre cada par. Finalización observada nueva
**332.179/205.036/271.024ms**: no mejora uniforme de tiempo total. Los pasos
individuales siguen ocupando Qt (preparación inicial159.181ms en esa muestra).
No estadística/umbral/RSS ni garantía de latencia; concurría la matriz Linux,
caches/layout/planificación del host influyen. No medir Jetson ni servidor real.

Primera sonda usó monotonic/GetTickCount64, resolución15.625ms, y obtuvo0ms para
el retorno nuevo; no se interpreta como costo cero. Se conservan esos logs y
se corrige el harness a perf_counter/QueryPerformanceCounter (resolución local
1e-7s), drenando callbacks anteriores y cerrando el desplegable antes de cada
READ para no medir preparación automática ya iniciada por el filtro. No se
cambió producción/pruebas por la sonda. measure.py, baseline-measure.log y
current-measure.log conservan observaciones completas.

## Límites y siguiente unidad

El callback de abrir retorna antes del trabajo explícito y Qt puede atender
eventos entre pasos. **No** significa que un draw individual/plantilla/fábrica
sea asíncrono, interrumpible o de tiempo acotado. Qt/Matplotlib pueden añadir
draws nativos por resize/exposición fuera de este pipeline. No contar únicamente
estos cuatro pasos como si fueran todo el costo de render del sistema ni
prometer una reducción del tiempo total de finalización/RSS/SLA.

PERF-01 conserva volumen completo/paging SQL, memoria del renderer PDF y
metadata/rename final Qt. DEC-084 Accepted2026-10-18 tras propuesta0119da5;
DESKTOP_HISTORY_PDF_COMMIT_POLICY.md. Job puro posterioraf9cb77 PUBLICADO con
cac269b/CI39150496148 SUCCESS ambos intento1: DESKTOP_HISTORY_PDF_JOB.md.
Coordinador posterior LOCAL/AISLADO prepara reserva/admisión contextual/cierre
del componente; DESKTOP_HISTORY_PDF_CONTROLLER.md. Aún sin instancia activa/
selector/wiring Main/HistoryView/cierre conjunto. No atribuirlo al dibujo o job.
Aceptación de política no autoriza nuevos pushes, cancelar syscall ni prometer
rollback. No rehacer pasos ya publicados.

No nueva issue/fase, dependencia, DB persistente, hardware/Jetson/servidor,
contrato, calibración, transporte, deployment ni cambios Web/Mobile.
