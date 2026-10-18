# Historial — auditoría residual de rendimiento

Seguimiento2026-10-18: la tabla y sonda de abajo son históricas. Dibujo
cooperativo ya publicado; integración39cb56c publicada conda07c43 traslada también rename
activo a worker y extiende cierre PDF/control/avisos:
DESKTOP_HISTORY_PDF_RUNTIME.md. No presentar el rename Qt auditado como estado
de ese sucesor ni atribuirle estos tiempos. Retención activa auditada después
sin runtime nuevo: DESKTOP_HISTORY_ACTIVE_RETENTION.md; volumen/paging siguen abiertos.

2026-10-18. Desktop #27 / HD-022 / Fase31 / PERF-01 OPEN.
Fuente de producto `77e785b1650446740cf5eacb5598bd923669ee93`.
Auditoría publicada en7387481. Sucesor70ab7c3/2d8ce87 publicado implementa dibujo por pasos,
propia CI39147802369 SUCCESS ambos intento1:
DESKTOP_HISTORY_GRAPH_COOPERATIVE.md; las rutas/mediciones de abajo conservan
el corte auditado, no describirlas como estado del sucesor ni como su evidencia.
Este checkpoint caracteriza y prioriza; **no introduce una mejora de runtime**,
paginación SQL, nuevo renderer, política de cancelación ni SLA.

## Rutas activas, no compatibilidad standalone

Home usa `HistoryView(..., defer_load=True)` en ambos roles. `populate_table`
delega en READ worker; `generate_pdf` delega en `export_pdf_async`. Por tanto,
el writer de `history_view.py` y `commit_history_pdf` no son las rutas activas
de exportación desde Home. No volver a migrarlas como si aún bloquearan Home.

| Tramo activo | Dueño y estado comprobado | Residual |
|---|---|---|
| `stream_history_rows` → `_get_measurements` → `read_history_snapshot` | Conexión/cursor propios, `fetchmany(512)` y conversión/freezing en READ worker. Mismo SELECT/orden, sin `fetchall` intermedio. | La lista convertida y el tuple final siguen conteniendo todo el periodo; `Todo` no tiene límite. No es paginación SQL ni snapshot transaccional de registros/agregados. |
| `show_page` | Qt presenta un slice de hasta 15 filas; `all_data` comparte las filas del snapshot. | Cambiar de página no consulta SQL ni reduce la retención del periodo. |
| `update_graphs` → `draw_history_graphs` → tres `canvas.draw()` | Figuras/widgets/ejes Qt, creados a demanda. Agregados de seis sensores: un grupo en Todo, semanas en mes anterior, hasta 12 meses en año. Cache del mismo snapshot y gráficas cerradas ya optimizados. | Plantilla y tres dibujos consecutivos siguen síncronos en Qt al abrir/refrescar gráficas visibles. Su costo no escala directamente con cada fila del periodo. |
| `export_pdf_async` → `prepare_history_pdf` | Captura referencias sin recorrer filas en Qt. JSON por bloques en temporal worker; hijo Agg/ReportLab aislado, tablas de 23 filas/página, payload write/close/unlink fuera de Qt. PDF bytes liberados antes del handshake del temporal. | Snapshot completo, JSON decodificado del hijo, estructuras internas de ReportLab y PDF completo siguen en memoria durante render. No streaming end-to-end. |
| `_commit_pdf_stage` | Señal queued en Qt, verifica solicitud/actor/generación/filtro y hace claim del archivo cerrado, `os.replace`, log y acknowledge. Worker conserva ownership/cleanup hasta confirmación. | Rename/metadata/logging finales siguen Qt; un syscall lento puede bloquear. Mismo filesystem no significa latencia garantizada ni cancelación de syscall. |

Fuentes: `views/history_view.py`, `views/history_reads.py`,
`views/history_charts.py`, `views/history_pdf_export.py`,
`views/history_pdf_staging.py`, `views/history_pdf_renderer.py`,
`models/database.py`, `models/repositories/measurement_repository.py`.
Las guías compact/stream/snapshot/input-stream/page-volume/staging/retention
describen mejoras previas ya publicadas; esta auditoría no las reimplementa.

## Caracterización sintética reproducible

QA ignorado del workspace: `.hydrobox-review-20261018/history-residual/`.
`probe.py` y `probe.log`, Python3.10 del proyecto, Qt `windows`, backend Agg,
env-file inexistente explícito, ports mockeados: **ninguna DB ni hardware**.
La sonda usa `read_history_snapshot`, la vista diferida real y su export queued;
no mide solamente el writer standalone.

- Snapshot de 10 000 filas: bytes Python vivos **1 653 306**, peak **1 757 834**.
  80 000 filas: vivos **13 200 488**, peak **14 015 592**. Tracemalloc empieza
  antes de construir cada fuente sintética; tuples/cadenas de fecha únicos,
  números compartidos. No fechas/Decimal de un servidor real, RSS, driver,
  renderer hijo ni medición end-to-end. No se descarta ninguna fila.
- Con 80 000 filas admitidas, tabla **15**, snapshot **80 000** y referencia
  compartida `all_data is snapshot['rows']`. Las gráficas usan agregados de
  **1/4/12** grupos (Todo/mes/año), no 80 000 puntos.
- Apertura/dibujo directo en esa única pasada: **235/140/234 ms**, sin callbacks
  del timer Qt dentro de cada llamada. No benchmark estadístico, umbral de
  aceptación, SLA ni resultado Jetson; incluye creación inicial/cache/layout
  y depende del host. Un timer no avanza dentro de una llamada síncrona: no se
  interpreta como causa de fallos SQL ni prueba de UI bloqueada permanentemente.
- Después de hide se descartan las filas de la vista (**0**), pero los tres
  canvases aún conservan sus buffers RGBA: **328 008 bytes** en esta geometría.
  Eso es solo el tamaño de sus tres buffers, no RSS/peak/memoria total. La
  sonda retiene referencias explícitas a los canvases; no demuestra fuga ni
  crecimiento acumulativo y no justifica cambiar su cache por sí sola.
- Export activo con PDF sintético y retraso inyectado **200 ms** únicamente
  dentro de `os.replace`: se ejecuta en Qt y el timer tiene **0** callbacks
  durante el retraso. Destino final exacto y temporal limpiado. **No se midió
  una latencia real del disco/red/antivirus**, ni se atribuye una causa externa.

Las regresiones existentes de READ/demanda/freezing/stream/JSON/páginas/
staging/retención/PDF contrastan las guardas y ownership, sin nueva DB temporal
porque no hay cambio SQL, adapter, servicio ni runtime en este checkpoint.
Resultados y CI del SHA exacto se registran en CURRENT_STATE.

En este corte, **117/117 PASS en 43.581s** Windows Qt `windows`, sin skips:
`test_history_read_responsiveness`, `test_history_graph_demand`,
`test_history_snapshot_volume`, `test_history_stream_read`,
`test_history_pdf_input_stream`, `test_history_pdf_page_volume`,
`test_history_pdf_staging`, `test_history_pdf_stage_retention` y
`test_history_pdf_responsiveness`. No pruebas nuevas ni cambios de producto.
CI propia del SHA fuente **39144022656 SUCCESS** amd64/ARM64 intento1:
1161/1116 UI/API (1 skip OpenAPI por job), pipeline/artifacts conservados.
No se ejecutó una nueva caracterización Linux local ni se atribuye la sonda
Windows a ARM64/Jetson. El push de este checkpoint solo documental no activa
Linux package con sus filtros de paths actuales; no forzar un cambio de workflow
o prometer otra CI de producto por publicar documentación.

## Priorización y siguiente implementación

Primero, **dibujo visible cooperativo en Qt**, no Matplotlib Qt en worker:
separar los tres draws en turnos del event loop, con un único trabajo vigente,
guardas de snapshot/generación/actor/filtro/visibilidad y cancelación de entregas
viejas. Cache completada solo tras todos los draws; fallo de template/draw
invalida el snapshot como hoy, sin excepciones escapando de slots Qt.
Conservar gráficos a demanda y el PDF independiente de abrir gráficas.
Probar progreso entre pasos, refresh/hide/reopen/cambio de sesión/destrucción,
reentradas y errores antes de medir mejora. No prometer que un draw individual,
la plantilla o la creación de figuras dejen de ocupar Qt.

Después, diseñar el guardado final: trasladar `os.replace` requiere definir
cuándo se admite el commit y qué significa cambiar de sesión/cerrar después
de esa admisión. No convertir la guarda actual en autorización tardía ni
prometer rollback de un rename ya iniciado. Presentar HARD GATE I si hay que
cambiar la política funcional de cancelación/destino/sobrescritura.

La paginación SQL/memoria end-to-end requiere otro diseño: recorrido estable,
empates por batch ID, concurrencia de nuevas mediciones y export completo.
No introducir hard cap, muestreo, pérdida de filas o límites silenciosos para
obtener cifras pequeñas. Buffers de canvases ocultos quedan inventariados,
sin evidencia actual de fuga que justifique priorizarlos sobre draw visible.

No nueva issue/fase, cambios Web/Mobile, dependencias, DDL, DB persistente,
transporte, hardware, servidor/Jetson ni deployment. #27 sigue abierta.
