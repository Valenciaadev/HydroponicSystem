# Desktop — PERF-01: gráficas de Historial a demanda

2026-10-12. Solo Home administrador/trabajador (`defer_load=True`); no cambio
de layout, series, agregados, filtros, READ/WRITE, schema ni contratos.

## Cambio acotado

Antes, construir Historial creaba tres FigureCanvas Qt y cuatro ejes, aunque
el desplegable estuviera cerrado. Cada entrega READ dibujaba las tres figuras.
Ahora el constructor y los snapshots entregados con gráficas cerradas no
crean/dibujan esas figuras. La tabla y el PDF aislado usan datos puros actuales,
no dependen de abrir las gráficas. El snapshot sigue completo, no paginado SQL.

La primera apertura con datos suficientes crea tres canvases/ejes en Qt y
usa la plantilla compartida. Abrir sin datos, cargando, tras fallo o con
promedios incompletos no construye plots. Si se abrió durante READ, la entrega
actual los presenta sin una segunda consulta. Reabrir el mismo snapshot
reutiliza los plots; un nuevo snapshot invalida la marca y dibuja únicamente
si el desplegable está abierto. Qt puede repintar sus widgets por resize/
exposición; la optimización no promete suprimir cada repintado nativo.

Antes de reutilizar plots al abrir se verifica aceptación, Core ID, generación
y filtro. Hide/close/refresh limpian datos/ejes/marca de render/PDF; reabrir
consulta de nuevo. Fallo parcial de fábrica retira del layout y programa
deleteLater de los canvases ya devueltos, parentados al contenedor. Fallo de
template/draw invalida el snapshot completo y habilita Actualizar explícito.
No log de texto privado ni retry automático. No ownership global de pyplot.

El estilo Matplotlib queda en rc_context durante creación/dibujo: no deja
rcParams alterados para otras vistas. Qt y sus figuras no pasan a workers;
el renderer PDF sigue aislado en su proceso. La compatibilidad síncrona
`defer_load=False`, incluidos los redraws del empty state, se conserva.

La revisión encontró además que finished de un PDF cancelado podía habilitar
Exportar después de cargar filas nuevas con promedios incompletos. La guarda
común de exportación ahora exige graph_ready además de contexto actual; una
regresión usa READ/entrega PDF reales queued y comprueba que no se escribe
ni se habilita el botón. No cambia la política de series incompletas existente.

## Evidencia y límites

Muestra única controlada Windows/offscreen, misma fixture sin DB real:
constructor 191.2 → 45.9 ms; carga con desplegable cerrado 534.4 → 15.6 ms;
canvases/draws en esa carga 3/3 → 0/0. Primera apertura nueva 281.0 ms, 3/3.
No estadística, SLA, Jetson o prueba de rendimiento con volumen real; caches,
planificación y carga del host influyen. El trabajo de dibujo visible sigue
síncrono Qt. No declarar resuelto todo PERF-01 por esa muestra.

15 regresiones nuevas a demanda, más una PDF: constructor/tabla/refresh,
primera apertura/reuso, refresh cerrado/visible, empty/incompleto/fallo,
apertura durante READ, sesión/provider y caché vieja, factory parcial,
template/draw fallidos/retry, close/reopen, rcParams y Home ambos roles.
Las pruebas previas de READ ahora abren gráficas antes de verificar limpieza
de ejes; no se elimina la comprobación de privacidad/render.

Suite oficial 637/637, fresh Core v7/MariaDB temporal/cleanup, antes de la
última guarda aislada de exportación y su regresión adicional. Primer ciclo
detectó incompatibilidades de Mock/defer y redraw síncrono empty; corregidas,
sin omitir pruebas. Después de la guarda final: 116/116 focales Windows,
53/53 Historial/PDF/READ Linux vendor y otros 53/53 venv system-site-packages.
Antes de esa guarda, ambos perfiles Linux pasaron 115/115 incluyendo visual/
presentación/compatibilidad/cierre; no otra suite oficial por una condición
aislada cubierta por esos focos. Compile/pip/diff PASS.
Capturas Qt Windows nativo/Linux offscreen 1080-100, tabla/gráficas/error en
ambos roles, inspeccionadas; no nueva aceptación física humana. QA externa
`.hydrobox-review-20261012/perf01-draw/`, source 761c33d + mounts explícitos,
Linux temporal sin red/.env y wheel pytz pinneado. Primera captura usó
la fixture empty de build_home; se corrigió el harness para dar ports
sintéticos y aplicar el tema, sin cambiar producción por ese fallo de QA.

Push previo b692c06/761c33d autorizado y cumplido. CI 38303472107 SUCCESS ambos
jobs intento 1, SHA 761c33d: 480/420 UI/API (1 skip OpenAPI cada uno), las 15
PDF anteriores y ambos 27 media/controller, runtime/renders/upgrade/remove/
artifacts. Esa evidencia no cubre este slice nuevo, cuya propia CI requiere
push autorizado. Módulo nuevo añadido a triggers y ambos jobs Linux.

Seguimiento: 54aaea8/be71f56 publicados con autorización; CI propia
38320960352 SUCCESS ambos jobs intento 1, SHA be71f56. 496/436 UI/API
(1 skip cada uno), 15 demand/16 PDF y ambos 27 media/renders/runtime/artifacts.
Copias/JSON 7aa6a55 publicadas con a889c3f/38323036901 SUCCESS ambos jobs
intento 1: DESKTOP_HISTORY_SNAPSHOT_VOLUME.md. Staging 6b16b41 publicado con
5031915/38325214996 SUCCESS pero coverage ARM limitada por CI-03:
DESKTOP_HISTORY_PDF_STAGING.md. Fix CI 1dc30d2 y compact READ 60f3086 publicados
con 87d78f5: 38327422582 SUCCESS ambos jobs intento 1, cobertura ARM restaurada;
DESKTOP_HISTORY_COMPACT_READ.md. Consumo por bloques dc5c4a2/535464a publicado,
38330053483 SUCCESS ambos jobs intento 1: DESKTOP_HISTORY_STREAM_READ.md.
PDF page-volume0dc3b51/7407771 publicado, 38333106002 SUCCESS ambos intento1:
DESKTOP_HISTORY_PDF_PAGE_VOLUME.md. Framesdd605e3/gutter38cfeb8 publicados con
86100f5/38372793520 SUCCESS ambos intento1: DESKTOP_BACKGROUND_RETENTION.md y
DESKTOP_SIDEBAR_NATIVE_GUTTER.md. Sucesor local2e5aab1: DESKTOP_PROFILE_ERROR_BOUNDARY.md.
Payload IO worker y rename Qt guardado. No rehacer
las gráficas a demanda; el nuevo bloque tiene su propio gate/evidencia.

Siguiente: publicar/verificar ese sucesor; después auditar volumen total/
SQL paging/commit a disco y escrituras restantes. No SQL paging, renderer
visible async, snapshots DB atómicos o SLA global implementados por este
slice. #27/PERF-01/CTRL-01/OPS-01 abiertos; no DB persistente, hardware,
secretos, Jetson/servidor, deployment ni cambios Web/Mobile.
