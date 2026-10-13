# Desktop — PERF-01: lecturas de Historial sin bloquear Qt

2026-10-12. Home administrador/trabajador diferidos; compatibilidad explícita
de HistoryView(defer_load=False) y populate_table/update_graphs síncronos
conservada. No SQL/contratos/roles/WRITE/zonas horarias nuevos.

## Implementado

- Home construye Historial sin consultar DB; show consulta el periodo actual.
  Port de registros, agregados, labels y filtro se capturan en Qt. Worker recibe
  funciones adaptadoras/datos puros, nunca QWidget/figuras. READ strict mantiene
  las cinco opciones, tuples de siete/seis campos y orden de los adapters.
- Registros, promedios y labels se devuelven en un resultado validado. No es
  una transacción DB ni una lectura atómica: los ports conservan conexiones/
  relojes independientes. No se promete snapshot del servidor en un instante.
- Un trabajo por página, generación/Core ID/filtro y aceptación de vista;
  cambios rápidos se coalescen al último pedido. Cancelar entrega no interrumpe
  SQL ni libera prematuramente el slot. No polling oculto/retry automático.
- Progreso indeterminado, texto Cargando y Actualizar visible. Inicio de READ
  invalida tabla/cache/plots y PDF; paginación local no vuelve a consultar SQL.
  Empty legítimo vs None/malformado/fallo/render parcial diferenciados.
  Mensajes/logs acotados, nunca str(error), filas privadas ni diagnóstico SQL.
- Qt presenta tabla y dibuja figuras con los agregados entregados: no consulta
  SQL dentro del renderer async. Si faltan valores para graficar, la tabla
  puede estar disponible pero las gráficas/PDF no se presentan como completas.
  Fallo de render borra entrega parcial, con limpieza que no llama de nuevo
  al renderer fallido. Retry READ explícito incluso en el mismo periodo.
- Timer debounce propio de la página, 300 ms; hide/close/Home cancelan timer,
  invalidan generación/delivery/cache y descartan la respuesta tardía. Reabrir
  espera el trabajo previo si sigue vivo, luego consulta datos actuales.
- PDF verifica snapshot/sesión/filtro antes y después del diálogo nativo;
  no exporta una vista antigua. Mantiene staging/replace/finally anteriores.
  Render de figuras y escritura PDF siguen síncronos/Qt-owned, no se pasan
  figuras vivas a workers ni se promete SLA total de clicks/Jetson.

La revisión con datos ficticios encontró además la restricción heredada
`record_layout.addWidget(table, alignment=AlignCenter)`: limitaba el ancho de
la tabla a su sizeHint. Se retiró solo esa alineación; tabla Expanding ocupa
la tarjeta y el título sigue centrado. Sin rediseño de vistas/permisos.

## Evidencia

22 nuevas regresiones: lazy/no consulta oculta, Qt vivo durante READ bloqueada,
worker de registros/agregados/labels y render en Qt, filtros/coalescing,
refresh/caches/PDF, failure/private/retry/None/malformado/empty, agregados
fallidos, sesión/provider/success/error tardíos, hide/reopen/slot, close/timer,
render parcial y renderer roto, export tras diálogo anidado, compat sync,
labels inválidos, paginación/debounce, Home ambos roles y ancho de tabla.

**606/606 suite oficial**, fresh Core v7/MariaDB temporal/cleanup PASS, con
21 nuevas pruebas antes del último ajuste de ancho. Ese ajuste de una línea
y su regresión adicional se verificaron proporcionalmente en **131/131
focales finales Windows**, **131/131 Linux vendor** y **131/131 Linux venv
system-site-packages**. Compile/pip/diff PASS. No se repitió toda la suite
por una alineación aislada. CI añade el módulo a ambos paquetes.

Renders review Linux admin/worker 1080-100 y estados loading/table/graphs/
error/empty Linux + Qt Windows nativo PASS. Tabla final Windows llena tarjeta
y error/labels/progreso inspeccionados; no revisión humana/JetPack física nueva.
QA espera el reader solo al comprobar/capturar, nunca en navegación productiva.
Fuera de Git `.hydrobox-review-20261012/perf01-history/`; fuente 3cfc6a6,
mounts explícitos/wheel, Linux sin red/.env. Primer QA reveló ancho heredado;
se corrigió en producción/regresión y solo foco/capturas pertinentes repetidos.

Recuperación tras interrupción: Git limpio, HEAD 3cfc6a6, dos commits locales
completos/validados, sin procesos/contenedores temporales pendientes. Clasificación
A: no se reimplementó ni repitió TZ-02. Push autorizado 1e526d8/3cfc6a6 cumplido;
CI 38292151664 SUCCESS ambos jobs, intento 1, SHA exacto 3cfc6a6. 443/383 UI/API
(1 skip OpenAPI por runner), 27 periodos y ambos 27 media/controller,
runtime/renders/upgrade/remove/artifacts. Ese run no cubre este Historial nuevo.

Seguimiento: 66bc6b0/3eb2b02 publicados con autorización, 38297903083 SUCCESS
ambos jobs intento 1: 465/405 UI/API (1 skip por runner), 22 READ Historial,
ambos 27 media/controller/renders/runtime/upgrade/remove/artifacts. Slice
posterior b692c06 implementa PDF aislado: DESKTOP_HISTORY_PDF_RESPONSIVENESS.md.
Los límites de writer/figuras sync anteriores describen este corte READ;
no volver a implementar la exportación diferida ya aplicada en el sucesor.

Seguimiento: PDF b692c06/761c33d publicado y 38303472107 SUCCESS ambos jobs
intento 1. Gráficas a demanda 54aaea8, no trabajo GUI cerrado; nueva
guarda de exportación incompleta y evidencia en DESKTOP_HISTORY_GRAPH_DEMAND.md;
publicadas con be71f56/38320960352 SUCCESS ambos jobs intento 1. Copias/JSON
7aa6a55 congelan containers en worker y PDF captura referencias; publicados
con a889c3f/38323036901 SUCCESS ambos jobs intento 1.
DESKTOP_HISTORY_SNAPSHOT_VOLUME.md documenta cambio interno list→tuple diferido,
compat sync conservada y volumen total todavía pendiente.
Staging 6b16b41 publicado con 5031915/38325214996 SUCCESS, cobertura ARM
limitada CI-03: DESKTOP_HISTORY_PDF_STAGING.md, payload IO worker y rename Qt.
Fix CI 1dc30d2 y compact READ 60f3086 publicados con 87d78f5: 38327422582
SUCCESS ambos jobs intento 1, cobertura ARM restaurada; DESKTOP_HISTORY_COMPACT_READ.md.
Consumo por bloques dc5c4a2/535464a publicado, 38330053483 SUCCESS ambos jobs
intento 1: DESKTOP_HISTORY_STREAM_READ.md. PDF page-volume0dc3b51/7407771
publicado, 38333106002 SUCCESS ambos intento1: DESKTOP_HISTORY_PDF_PAGE_VOLUME.md.
Framesdd605e3/gutter38cfeb8 publicados con86100f5/38372793520 SUCCESS ambos
intento1: DESKTOP_BACKGROUND_RETENTION.md y DESKTOP_SIDEBAR_NATIVE_GUTTER.md.
Sucesor local2e5aab1: DESKTOP_PROFILE_ERROR_BOUNDARY.md.
No rehacer los lectores ni PDF; publicar/verificar CI propia del sucesor.
Después volumen/escrituras: READ completa aún carga todas las filas del filtro;
volumen/memoria, draw visible y SQL paging siguen por auditar, no se declara
rendimiento global resuelto. TZ-01/TZ-02 no reescriben timestamps/calendarios
existentes; alineación OS/sitio y revisión previa al uso físico siguen gated.
#27/PERF-01/CTRL-01/OPS-01 abiertos; Web/Mobile sin cambios. No DB persistente,
hardware, secretos, servidor/Jetson, framework, deployment ni ACK fingido.
