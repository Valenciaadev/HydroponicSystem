# Desktop — PERF-01: preparación de tablas PDF por página

2026-10-12. Seguimiento del consumo por bloques READ. Solo cambia la copia
intermedia de referencias en el renderer PDF aislado usado por Home, ambos
roles. No nuevo SQL, política de filtros, formato JSON, layout, límite de filas
ni cambio de WRITE/commit final. El writer síncrono de compatibilidad no cambia.

## Implementación

El renderer hacía data = [headers] + rows para todo el periodo y después
tomaba slices de esa segunda lista. Ahora calcula len(rows) y toma únicamente
rows[current_row:current_row + max_rows_per_page], añadiendo el header a esa
página. El índice empieza en cero y las condiciones de fin usan <, manteniendo
las mismas 23 filas por página y una página inicial de gráficas. No salta,
duplica, reordena ni modifica filas; el último bloque puede estar incompleto.
No agrega páginas en blanco en los límites 23/46. Sin filas, conserva la página
de gráficas existente. Cada Table de ReportLab recibe solo una página.

## Verificación

Cinco pruebas propias: límites 0/1/22/23/24/46/47/513, orden/headers/pies/
paginación; mismas referencias sin mutación; fuente virtual de 80 000 filas
solo permite slices de 23 y rechaza full-copy/iteración; fallo de Table no
guarda un PDF completo; renderer real 0/23/24/46/47 mantiene 1/2/3/3/4 páginas.
256/256 focales Windows nativo, Linux vendor y venv system-site-packages cada
uno, incluyendo READ/PDF/staging/contextos/cancel/errores y módulos restaurados.
703/703 oficiales fresh Core v7/MariaDB temporal y cleanup PASS; sin SQL nuevo,
no repetir upgrades ya verificados por el predecesor. Compile/pip/diff PASS.

QA fuera de Git: perf01-page-volume, baseline publicado 535464a contra código
actual. ReportLab invariant=1 únicamente en la sonda permite comprobar identidad
byte a byte del PDF de 24 filas / tres páginas. Poppler renderizó y se inspeccionó
cada PNG; pypdf comprobó 24 timestamps únicos/en orden, headers repetidos y
pies/números en las tres páginas. La prueba full-copy falla en el algoritmo
publicado y pasa en el nuevo. Primer probe falló al decodificar git show con
cp1252; sonda fijada a UTF-8, no cambio de producción ni prueba omitida.
Habilidad PDF aplicada a esta revisión visual, sin rediseñar la plantilla.
Fuente535464a + mounts explícitos, Linux temporal sin red/.env y wheel común.

CI añade el módulo a triggers y ambos comandos de runtime. Guarda packaging
ampliada a compact/stream/page-volume: falló por la omisión ARM inicial y pasó
al incluir el módulo en el comando real, sin eliminar cobertura anterior.

## Publicación y límites

dc5c4a2/535464a publicados con autorización; propia CI 38330053483 SUCCESS
ambos jobs intento 1, SHA535464a: 559/499 UI/API (un skip OpenAPI cada uno),
15 scripts/entorno y ambos 27 media/controller; renders/runtime/upgrade/remove/
artifacts verdes. Logs confirman las diez pruebas stream en ambas arquitecturas.
Esa evidencia no prueba este ajuste local de tablas, cuyo push/CI están pendientes.
Seguimiento: 0dc3b51/7407771 publicados, 38333106002 SUCCESS ambos intento 1,
SHA7407771: 564/504 UI/API (1 skip cada uno), cinco page-volume confirmadas
ambos, 15 scripts y ambos 27 media/renders/runtime/artifacts. No cubre frames
dd605e3/gutter38cfeb8 en aquel corte: DESKTOP_BACKGROUND_RETENTION.md y
DESKTOP_SIDEBAR_NATIVE_GUTTER.md. Ya publicados con86100f5/38372793520 SUCCESS
ambos intento1; nuevo local2e5aab1: DESKTOP_PROFILE_ERROR_BOUNDARY.md.

Solo se elimina la segunda lista de referencias a filas en el child. No RSS,
latencia/SLA ni ahorro global medidos. El periodo convertido, snapshot, JSON,
payload decodificado, contenido interno de ReportLab y PDF final todavía están
completos en memoria; no bounded-memory end-to-end, streaming de stdin/stdout,
paginación SQL ni snapshot DB atómico. Cancel/timeout/proceso/commit conservan
su lifecycle; rename/guardas/logging aún Qt, sin cancel de syscalls universal.
Siguiente: publicar/verificar ERR-04 perfil y continuar auditoría de retención/
volumen total, draw visible, metadata disco y escrituras. #27/PERF-01/CTRL-01/
OPS-01 abiertos; no DB persistente, secretos, hardware/Jetson/servidor,
deployment, fechas persistidas o ACK fingido. Web/Mobile sin cambios.
