# Historial activo — auditoría de retención

2026-10-18. Desktop #27 / Fase31 / PERF-01 OPEN.
Fuente de runtime39cb56c, publicada conda07c43cb8b6534147c4a0d3e1631e779ec48755.
Propia CI39176573535 SUCCESS amd64/ARM64 intento1,1277/1232 UI/API (1 skip
OpenAPI por job). Logs confirman31 application_pdf/36 pdf_controller/31 pdf_job
en AMBOS, cobertura anterior/scripts/runtime/renders/lifecycle/media/artifacts
conservados. Sin rerun. CI-01 Node20 permanece separado. No repetir ese push.

Este corte añade SOLO auditoría, ocho pruebas y su inclusión/guarda en ambos
jobs CI. No cambia Main/Views/worker/SQL/renderer ni fuerza gc.collect en producto.
Actualización2026-10-19:130df9a/e8e7a5a publicados por autorización; propia
CI39224834906, conclusión/logs en CURRENT_STATE. No reutilizar la CI del wiring
como evidencia de estas guardas. Diseño siguiente DESKTOP_HISTORY_VOLUME_DESIGN.md
RETIRADO2026-10-19, DEC-085 Superseded, nunca implementado. No nueva copia/pager.

## Ownership contrastado con código y sonda activa

Main real, HistoryView diferida real y puertos sintéticos; no usar el writer
standalone para inferir comportamiento activo. Snapshot congelado comparte
rows con all_data. Tabla presenta como máximo15 filas; paginar tabla no pagina
SQL ni reduce el periodo completo. GraphRequest/drawn cache pueden compartir
el mismo snapshot, no duplican sus tuples por ese alias.

Hide/refresh/stop limpian all_data, snapshot, drawn cache, GraphRequest y
referencia PDF de la página. READ que ya corre conserva su resultado hasta
terminar/entregar o descartar; BackgroundCall suelta callable/callback/frames.
PDF que aún prepara necesita las filas originales: no liberarlas a costa de
abandonar trabajo. Tras preparar, PDFExportJob suelta request/filas/documento
antes de ready/admisión. Un rename admitido puede seguir ocupado tras hide,
pero ya no necesita raw rows. Join/diagnóstico y exclusión del proceso se mantienen.

La vista cachea tres canvases con cuatro ejes (2/1/1); se reutilizan al reabrir,
no se destruyen al ocultar por política existente. Sus buffers RGBA conservan
la geometría dibujada. Esto es retención deliberada, no prueba de fuga. Al
destruir la vista y soltar wrappers propios de la sonda, las referencias débiles
de vista/figuras se liberan después de recoger ciclos. Las señales del controller
de proceso no mantienen viva esa vista en los escenarios probados.

## Caracterización reproducible y límites

QA ignorado .hydrobox-review-20261018/history-retention/:
probe.py/probe-final.log, Qt Windows nativo/Agg, env-file inexistente explícito.
Seis ciclos de mostrar/dibujar/exportar/ocultar con25 000 filas sintéticas
por periodo, más un rename admitido retenido por Event. Misma fuente de runtime
publicada arriba. No memoria de servidor real, RSS, peak global ni benchmark.

- Cada ciclo visible conserva25 000 filas, tabla15 y rows compartidas.
  Solo un marcador débil de periodo vivo a la vez en esa secuencia.
- Se conservan las MISMAS tres identidades de canvas y ejes2/1/1. Buffers
  RGBA:938 176 bytes en esta geometría de prueba (tres buffers856px de ancho,
  alturas91/92/91). Mismo total tras hide en los seis ciclos. No tamaño universal,
  RSS ni límite para otra resolución/DPI/redimensionado.
- Al ocultar, atributos de datos de la vista quedan vacíos. Con GC cíclico
  desactivado solo para la sonda, el primer ciclo conserva temporalmente su
  marcador; referrers incluyen GraphRequest y frames de _step_history_graphs.
  Una recogida de ciclos lo libera. Los siguientes cinco se liberan sin ella
  en esta ejecución. No mecanismo interno/nativo exacto demostrado ni plazo
  garantizado de recogida. No se presenta el fallo exploratorio sin GC como fuga
  persistente ni se añade GC forzado al runtime para hacer pasar la prueba.
- Durante rename admitido bloqueado, hide deja cero raw rows vivas, mientras
  busy sigue true hasta final real. Tras destruir y soltar wrappers de la sonda:
  cero vistas/figuras/marcadores vivos después de GC de prueba.

Se preservan probe.log/probe-owners.log/probe-functions.log/probe-gc.log y
probe-release.log exploratorios. La primera sonda conservaba también un QFrame
local. La ejecución final suelta ese wrapper y recoge ciclos/eventos antes de
observar la liberación de figuras; no se aísla una causa nativa exclusiva.
No atribuir retención creada por instrumentación a una fuga del producto.
Igualmente Mock(renderer) guardaría snapshots en call_args_list: esta sonda y
las guardas usan renderer puro sin historial de llamadas. No garantía universal
de ausencia de fugas; observaciones acotadas a estos caminos y geometría.

## Guardas y verificación proporcional

tests/test_history_active_retention.py añade ocho pruebas sin DB: filas y tabla,
PDF terminado, preparación aún viva, rename admitido sin filas, refresh con
periodo nuevo mientras el viejo worker termina, cache de tres canvases en cuatro
ciclos, destrucción sin retención por señales y fallo READ sin frames de filas.
Referencias débiles a una celda compartida por todas las filas detectan incluso
una sola raw row retenida. Sin gráficos se prueba también con GC desactivado;
con Matplotlib se permite recoger sus ciclos en el TEST, nunca en producto.

Matriz final11 módulos/226 pruebas por perfil PASS sin skips/fallos: Windows
Qt nativo67.833s, Linux vendor53.239s y venv50.301s. Tres archivos tests/workflow
congelados con SHA256 idénticos antes/después/al overlay Linux; dos Python
compilados/pip check/diff PASS. Ningún cambio de runtime. No repetir suite SQL
ni benchmark completo del PDF por cambios exclusivamente test/workflow/docs.
QA final en history-retention/final; las guardas ya publicadas tienen su propia
CI39224834906 (CURRENT_STATE), no reutilizar la CI del wiring publicado.

## Qué sigue abierto en PERF-01

El periodo completo sigue en RAM; Todo no tiene límite de volumen definido.
JSON decodificado en el hijo, estructuras ReportLab y PDF final completos siguen
en memoria durante render. El batching de lectura/JSON y las páginas PDF no son
streaming end-to-end. Un draw individual sigue Qt aunque el pipeline ceda entre
pasos. Esperas de disco/DB/cierre no tienen SLA por las políticas aceptadas.

No hay evidencia en esta sonda que justifique cambiar la cache ni introducir
un límite silencioso. Diseño de volumen/paginación preparado2026-10-19 en
DESKTOP_HISTORY_VOLUME_DESIGN.md: orden UTC+ID, consistencia, ventanas actuales y
PDF completo; máximo ID/fecha no basta para congelar membresía/valores.
DEC-085 RETIRADA/Superseded2026-10-19 por utilidad no demostrada y dependencia
manual rechazada. Auditoría de funciones en DESKTOP_ISSUE27_FUNCTION_AUDIT.md;
refresco automático de mediciones conservado, sin código de la propuesta que
revertir. No añadir spool/cache/pager por iniciativa automática.
No truncar, muestrear, perder filas ni prometer snapshot transaccional inexistente.
CI-01, manuales/fases32–34 y aceptación física siguen pendientes.
#27 no se cierra; sin DB persistente, hardware, servidor ni cambios Web/Mobile.
