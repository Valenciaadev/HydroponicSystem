# Desktop — PERF-01: PDF con renderer aislado

2026-10-12. Home administrador/trabajador usan exportación diferida;
defer_load=False conserva writer síncrono de compatibilidad. No DB/SQL,
roles, contratos, dependencias/framework ni hardware nuevos.

## Frontera implementada

- Tras el selector nativo se captura Core ID, generación, filtro, filas,
  agregados, labels y año. Solo datos inmutables/plain: ningún QWidget,
  Figure/Canvas Qt, token, password, port de DB ni destino llega al renderer.
- BackgroundCall ejecuta con el intérprete de la aplicación un proceso
  `views.history_pdf_renderer`, cwd fijo de app, sin shell, con environment
  allowlist de runtime/font/temp y backend Agg. Windows usa CREATE_NO_WINDOW.
  Vendor instalado/venv actual conservados, no Python global. El módulo child
  no importa Qt, Core/services, logging de aplicación ni .env.
- Plantilla de ejes pura extraída del código anterior, compartida por UI y
  renderer. PDF crea sus propias Figures Agg; Qt sigue dibujando sus canvases
  en Qt. [Matplotlib 3.5.1](https://matplotlib.org/3.5.1/users/faq/howto_faq.html#work-with-threads)
  no garantiza thread-safety: no enviar figuras vivas ni compartir rcParams
  entre GUI y worker. Datos/títulos/colores/series anteriores preservados.
- JSON permite celdas explícitas, Decimal/texto/fecha, agregados numéricos y
  rechaza NaN/objetos arbitrarios. Renderer devuelve PDF completo por stdout;
  stderr se drena pero nunca se publica/loguea. Errores públicos fijos/typed.
- Cancelación Event durante refresh/hide/close invalida la entrega y termina
  solo el child creado para ese render, con drain/wait. Timeout 120 s,
  supervisión 100 ms y sin retry automático. Slot busy hasta que termina.
  No abortar SQL/WRITE ni fingir rollback; el child solo calcula bytes.
- Antes del commit se revalida petición exacta/ID/generación/filtro/vista.
  Cancelación/error/cambio no toca el destino. Staging en el mismo directorio,
  write completo y os.replace solo tras éxito; cleanup de stage fallido.
  Commit/fsync-durability universal no se afirma: escritura/replace siguen Qt
  y disco/volumen/memoria/JSON pueden tardar en reportes grandes.
- Reentrada bloqueada incluso dentro del selector nativo. Error tras cerrar
  no abre un diálogo obsoleto. Finished antiguo no borra un export nuevo que
  arrancó explícitamente durante un diálogo anidado.
- Texto Exportando visible, botón bloqueado y restaurado solo para snapshot
  actual; lectura nueva nunca habilita PDF mientras el renderer viejo vive.
  No PDF vacío/parcial, falso saved ni secretos/rutas en logs.

La habilidad PDF guio la QA visual: tamaños Agg ajustados a slots de landscape
letter y margen vertical para anotaciones (no cambia datos/rangos físicos ni
la GUI). Informe anual con doce labels: ticks rotados y captions de valores
espaciados, sin retirar series/muestras/filas. Se comprobaron contraste/leyendas;
pie pintado después de la tabla
para no quedar oculto, numeración añadida. Logo/formato/cabecera/columnas/
paginación anteriores conservados. No nueva captura/cámara/deployment.

## Evidencia

15 nuevas regresiones propias: worker/Qt vivo, snapshot plain/reentrada/busy,
old target intacto/error privado/replace cleanup; invalidación por filtro/
refresh/hide/close/sesión/provider y chooser; callbacks anidados; environment
sin secretos/shell, datos inválidos, cancellation/kill/drain/timeout y child
real con PDF válido. Tests anteriores de READ/errores/layout/export conservados.

Primer 643 oficial verde incluía 22 tests de fixture importados dos veces.
Se corrigió import por módulo, sin omitir casos ni relajar assertions. Guard
de chooser tras close añadió un caso propio. **622/622 oficiales** sobre
fresh Core v7/MariaDB temporal, cleanup PASS (sin duplicados). Último ajuste
aislado de pie/numeración se validó con **98/98 focales finales Windows**,
**98/98 Linux vendor** y otros **98/98 Linux venv system-site-packages**.
Compile/pip/diff PASS. Sin upgrades incidentales ni reruns de CI.

PDF sintético 52 filas/4 páginas: pypdf extrae contenido/pies y Poppler renderiza;
su runtime reporta fuentes Symbol/ArialUnicode no disponibles. Se contrastó
con PDFium y se inspeccionaron las cuatro páginas finales, títulos/valores,
tabla, pie/numeración/legibilidad. No defecto de la app atribuido al OS sin
evidencia ni instalación de fuentes globales. Informe anual adicional revisado
tras espaciar captions finales adyacentes; validación visual/PDF real focal
para ese ajuste aislado, no otra suite completa. Artefactos QA, no datos reales.
Review Linux ambos roles 1080-100 PASS, no aceptación física nueva. QA fuera
Git perf01-pdf/, fuentes 3eb2b02 + mounts explícitos/wheel, Linux sin red/.env.
La habilidad PDF no añade dependencias runtime: herramientas bundled solo QA.

Publicación previa autorizada 66bc6b0/3eb2b02 cumplida; CI 38297903083 SUCCESS
ambos jobs intento 1, SHA exacto 3eb2b02. 465/405 UI/API (1 skip OpenAPI cada
uno), 22 READ historial y ambos 27 media/controller, renders/runtime/upgrade/
remove/artifacts. Ese run NO cubre este PDF nuevo. CI añade el módulo ambos jobs.

Seguimiento: b692c06/761c33d publicados con autorización; CI propia
38303472107 SUCCESS ambos jobs intento 1, SHA 761c33d. 480/420 UI/API
(1 skip cada uno), 15 PDF y ambos 27 media/renders/runtime/upgrade/remove/
artifacts. Gráficas a demanda 54aaea8 y guarda de finished PDF frente
a promedios incompletos publicadas con be71f56: 38320960352 SUCCESS ambos
jobs intento 1; DESKTOP_HISTORY_GRAPH_DEMAND.md. Copias/JSON 7aa6a55
con referencias congeladas y bloques publicadas con a889c3f/38323036901
SUCCESS ambos jobs intento 1: DESKTOP_HISTORY_SNAPSHOT_VOLUME.md. Staging
6b16b41 mueve payload IO al worker y está publicado con 5031915/38325214996
SUCCESS, cobertura ARM limitada CI-03: DESKTOP_HISTORY_PDF_STAGING.md.
Fix CI 1dc30d2 y compact READ 60f3086 publicados con 87d78f5: 38327422582
SUCCESS ambos jobs intento 1, cobertura ARM restaurada; DESKTOP_HISTORY_COMPACT_READ.md.
Consumo por bloques dc5c4a2/535464a publicado, 38330053483 SUCCESS ambos jobs
intento 1: DESKTOP_HISTORY_STREAM_READ.md. PDF page-volume0dc3b51/7407771
publicado, 38333106002 SUCCESS ambos intento1: DESKTOP_HISTORY_PDF_PAGE_VOLUME.md.
Framesdd605e3/gutter38cfeb8 publicados con86100f5/38372793520 SUCCESS ambos
intento1: DESKTOP_BACKGROUND_RETENTION.md y DESKTOP_SIDEBAR_NATIVE_GUTTER.md.
Sucesor local2e5aab1: DESKTOP_PROFILE_ERROR_BOUNDARY.md.
No rehacer PDF ni atribuirle al bloque local la CI anterior.

Siguiente: publicar/verificar ese sucesor; después auditar volumen de
Historial y escrituras restantes. UI draw visible, rename y logging aún
síncronos; payload write/close/unlink ya worker-owned en el sucesor publicado.
No SLA global/Jetson/archivo en red
certificado. #27/PERF-01/CTRL-01/OPS-01 abiertos; Web/Mobile sin cambios. No
DB persistente, timestamps/calendarios, secretos, servidor/Jetson, GPIO ni ACK.
