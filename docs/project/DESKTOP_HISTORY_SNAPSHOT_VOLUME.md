# Desktop — PERF-01: copias de Historial y preparación JSON acotadas

2026-10-12. Seguimiento local de gráficas a demanda. No cambios SQL/schema,
periodos/zonas horarias, filtros, contenido del PDF, roles, WRITE ni contratos
compartidos. No se ha implementado paginación SQL o streaming end-to-end.

## Auditoría y diseño

El snapshot READ ya copiaba filas en el worker, pero las guardaba en una lista.
Exportar PDF recorría todo el periodo en Qt para copiarlo a tuples, además de
copiar agregados/labels. Preparar stdin del proceso aislado construía una
lista completa de filas normalizadas y un string JSON completo antes de
codificarlo a bytes. La consulta/repository también retiene todo el resultado.
Este slice solo elimina las copias redundantes señaladas, no limita filas.

El worker READ ahora devuelve contenedores tuple para filas/filas individuales,
agregados y labels. `all_data` diferido comparte ese contenedor con el snapshot;
la tabla sigue presentando 15 filas/página sin READ adicional. La captura tras
el chooser verifica los mismos ID/generación/filtro y toma referencias a esos
contenedores sin recorrer las filas en Qt. Los scalars DB admitidos por PDF
siguen validándose/normalizándose en su worker; no deep-copy de objetos
arbitrarios ni promesa de snapshot transaccional del servidor.

El tipo interno de `all_data` con `defer_load=True` pasa de list a tuple.
No se cambia la API pública de adapters/repos ni la compatibilidad explícita
`defer_load=False`, que conserva listas y writer síncrono. Se contrastaron
todos los consumidores internos: solo necesitan len, truthiness e index/slice;
no append/edit/delete de filas. Los contenedores de empty/loading/error
siguen siendo falsey; invalidar reemplaza referencias, nunca modifica un
snapshot que todavía utiliza el worker PDF anterior.

`serialize_history_pdf` normaliza/codifica bloques de hasta 512 filas y los
añade a BytesIO. Libera batch/encoded antes del siguiente bloque. Mantiene
un único objeto JSON UTF-8 completo para stdin, con todas las filas en el
mismo orden, metadata/float/Decimal/datetime/None/Unicode y allow_nan=False
anteriores. No JSON Lines ni modificación del receptor/plantilla ReportLab.
Comprueba Event antes de empezar, antes/después de cada bloque y al finalizar;
si canceló o falla cualquier celda, no inicia el child ni publica bytes
parciales. No se interrumpe SQL ni una transacción/WRITE.

Ownership del slot, privacidad/env allowlist, timeout/kill/drain del child,
guardas de sesión/delivery y staging/replace a destino siguen vigentes. La
normalización y JSON ocurren en background, no figuras Qt en el worker.

## Evidencia y límites

Muestra única Windows, 80 000 filas sintéticas, tracemalloc iniciado después
de preparar la fuente, child mockeado para aislar la preparación del padre:
peak 22.81 → 4.69 MiB. En ambos casos stdin tiene 4 080 104 bytes. No RSS,
memoria total del sistema/child ni datos/repository reales incluidos. La
copia previa de filas en Qt tomó 4.06 ms en esa muestra; ahora una regresión
prohíbe iterar filas durante la captura y comprueba referencia compartida.
Las mediciones temporales con tracing/carga concurrente no se interpretan
como aceleración global, SLA ni resultado en Jetson.

14 nuevas regresiones: freezing/mutación posterior de los lists del adapter,
empty y cinco filtros/argumentos, scalars originales, tamaños 0/1/511/512/
513/1200 y equivalencia de JSON, metadata anual/orden, slices/dumps acotados,
cancel durante normalización/después de codificar, celda inválida/no finita
después de frontera, proceso real de 513 filas/24 páginas completas,
captura sin scan Qt, snapshot de 20 000 filas compartido/paginación local y
sync compatibility. Tres aserciones READ existentes ahora esperan tuple
interno; conservan los mismos valores, orden y pruebas de entrega/sesión.

Focos finales Windows y Linux vendor/venv system-site-packages: 130/130 cada
perfil; compile/pip/diff PASS. 651/651 suite oficial fresh Core v7/MariaDB
temporal/cleanup PASS, antes de añadir solo la regresión extra del proceso
real multi-bloque (sin cambio productivo posterior). Esa regresión está en
los focos finales de 130; no repetir toda la suite por un test adicional.
No render/layout nuevo: el renderer aislado y
su plantilla permanecen intactos, JSON equivalente y proceso real comprobados;
regresiones visuales/Home ambos roles y perfiles previos se mantienen. No
nueva revisión humana o pruebas JetPack físicas. QA fuera Git en
`.hydrobox-review-20261012/perf01-volume/`: archive be71f56 + mounts explícitos,
Linux temporal sin red/.env, wheel pytz pinneado; no dependencias nuevas.

Push previo 54aaea8/be71f56 autorizado/cumplido: CI 38320960352 SUCCESS
amd64/ARM64 intento 1, SHA be71f56. 496/436 UI/API (1 skip OpenAPI cada uno),
15 gráficas a demanda y 16 PDF, ambos 27 media/controller, runtime/renders/
upgrade/remove/artifacts. Sin rerun ni SIGSEGV nuevo en ese corte. Esa CI
no prueba este sucesor local; módulo nuevo añadido a ambos jobs/triggers.

Seguimiento: 7aa6a55/a889c3f publicados con autorización; CI propia
38323036901 SUCCESS ambos jobs intento 1, SHA a889c3f: 510/450 UI/API
(1 skip cada uno), 14 copias y ambos 27 media/renders/runtime/artifacts.
Staging 6b16b41 publicado con 5031915/38325214996 SUCCESS, cobertura ARM
limitada por CI-03; DESKTOP_HISTORY_PDF_STAGING.md, payload IO fuera de Qt y
rename guardado aún Qt. Fix CI 1dc30d2 + compact READ 60f3086 publicados con
87d78f5: 38327422582 SUCCESS ambos jobs intento 1, cobertura ARM restaurada;
DESKTOP_HISTORY_COMPACT_READ.md. Consumo por bloques dc5c4a2/535464a publicado,
38330053483 SUCCESS ambos jobs intento 1: DESKTOP_HISTORY_STREAM_READ.md.
PDF page-volume0dc3b51/7407771 publicado, 38333106002 SUCCESS ambos intento1:
DESKTOP_HISTORY_PDF_PAGE_VOLUME.md. Framesdd605e3/gutter38cfeb8 publicados con
86100f5/38372793520 SUCCESS ambos intento1: DESKTOP_BACKGROUND_RETENTION.md y
DESKTOP_SIDEBAR_NATIVE_GUTTER.md. Sucesor local2e5aab1: DESKTOP_PROFILE_ERROR_BOUNDARY.md.
No rehacer copias ni atribuir CI anterior al sucesor.

Siguiente: publicar/verificar ese sucesor; después auditar retención/volumen
de READ y proceso child completo, SQL paging, draw visible, metadata disco y
escrituras restantes. Datos del periodo, JSON final y PDF final siguen
completos en memoria; tampoco hay cancel por timeout durante serialización,
solo Event por bloque, y una celda individual grande puede costar más que
el caso sintético. No rendimiento global resuelto ni límites artificiales
de filas. #27/PERF-01/CTRL-01/OPS-01 abiertos; Web/Mobile sin cambios, no DB
persistente, secretos, Jetson/servidor/hardware/deployment ni ACK fingido.
