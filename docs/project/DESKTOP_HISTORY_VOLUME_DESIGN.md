# Historial — volumen, paginación y consistencia

2026-10-19. Desktop #27 / Fase 31 / PERF-01 OPEN.
**PROPUESTA RETIRADA2026-10-19.** DEC-085 Superseded, nunca aceptada ni implementada.
El usuario pidió descartar dependencia de Actualizar y revisar el valor real
de las incorporaciones de #27. Se conserva este documento como historia, NO
como siguiente tarea ni especificación autorizada. No crear otro spool/cache/
paginador por sustitución automática. Ver DESKTOP_ISSUE27_FUNCTION_AUDIT.md.
Runtime auditado: 39cb56c, guardas de retención 130df9a; checkpoint e8e7a5a.
130df9a/e8e7a5a publicados por autorización; propia CI39224834906 SUCCESS ambos
intento1,1285/1240 UI/API (1 skip OpenAPI por job), ocho guardas en AMBOS.
No reutilizar esa CI como evidencia de la propuesta todavía sin implementación.
Este bloque no cambia Python, SQL, schema, contratos compartidos ni UI.

## Resultado de la auditoría

- `models/repositories/measurement_repository.py::stream_history_rows` usa un
  cursor no buffered, `fetchmany(512)` y orden descendente por
  `(captured_at, measurement_batch_id)`. La proyección de siete columnas NO
  devuelve el ID; no se puede reconstruir un cursor fiable desde la fecha local.
- `models/database.py::_get_measurements` materializa todo en una lista y
  `views/history_reads.py::read_history_snapshot` congela el contenedor. Tabla
  de 15 filas es un slice de ese periodo, no paginación SQL. `Todo` no tiene
  máximo de filas definido. No añadir uno silenciosamente.
- Cada `get_averages` abre otra conexión; semanas/meses ejecutan varias lecturas.
  Ni la tabla, ni los agregados, ni sus etiquetas comparten actualmente una
  transacción y un único instante de calendario. Un objeto Python congelado
  después de consultar NO demuestra una fotografía transaccional de Core.
- `measurement_snapshots` agrupa batches/values/sensors y une crops. Batch tiene
  ID único y `captured_at DATETIME(6)` UTC; cero y NULL se distinguen. La vista
  usa MAX por sensor y una fila por batch, incluidos batches sin lecturas.
- `save_snapshot` inserta batch/valores y hace commit conjunto. No se encontró
  una ruta de corrección/borrado de telemetría en el repository Desktop; el DDL
  NO impide UPDATE/DELETE por otros escritores ni el borrado en cascada de values.
  No elevar el patrón observado de inserción a contrato global append-only.
- Gráficas usan agregados, no todas las raw rows. Padre PDF serializa lotes de
  512, pero el hijo decodifica JSON entero; renderer/ReportLab/PDF bytes tampoco
  son streaming end-to-end. Paginar solo la tabla no resuelve esos costes.

Fuentes locales: los archivos anteriores, `models/telemetry_compatibility.py`,
`database/core/ddl/{tables/09_measurement_batches.sql,tables/10_measurement_values.sql,views/01_measurement_snapshots.sql}`,
`views/history_view.py::_history_read_ports/show_page`, `views/history_charts.py`,
`views/history_pdf_export.py` y `views/history_pdf_renderer.py`.

## Invariantes y alcance

Conservar todas las filas que pertenecen a la consulta de tabla, las siete
columnas visibles, valores/precisión/ausencias, orden, navegación anterior/
siguiente de 15 filas y reporte completo, nunca solo la página abierta.
No sampling, top-N, ventana oculta, truncación ni recálculo con datos nuevos al
exportar. No cambiar privilegios, API/MQTT/Edge, schema v7 ni writers de Core.

Un cambio de filtro, sesión (también relogin del mismo actor) o Actualizar crea
otra generación. Resultados viejos no se presentan en la nueva. DEC-084 conserva
reserva de proceso, admisión de guardado, un intento de replace y cierre/join.
Mantener el comportamiento standalone hasta migrarlo explícitamente con pruebas.

## Calendario: coherencia no significa cambiar ventanas en silencio

La semántica ACTUAL debe caracterizarse antes de migrar:

| Filtro | Filas de tabla actuales | Gráficas actuales |
|---|---|---|
| Todo | Sin límite temporal | AVG general de seis sensores |
| Mes anterior | Desde medianoche local de hace un mes, inclusiva | Cuatro intervalos móviles de siete días hasta ahora |
| Último trimestre/semestre/año | Desde medianoche local de hace 3/6/12 meses, inclusiva | 3/6/12 intervalos mensuales móviles hasta ahora |

Las filas NO tienen límite superior `captured_at` en esos getters. Sus ventanas
no son necesariamente iguales a la unión de buckets. No es el mes calendario
anterior, ni necesariamente un error nuevo de paginación. Excluir fechas futuras,
alinear ambos conjuntos o renombrar filtros sería otra decisión funcional.

Propuesta compatible: conservar esas selecciones; capturar UNA vez `now` aware,
zona local con reglas DST y límites/etiquetas, convirtiendo cada endpoint a UTC
como TZ-02. Mantener los límites inferiores inclusivos, superiores exclusivos
de cada bucket y el tratamiento actual de AVG/NULL/empty_value=0 de la capa de
compatibilidad; no convertir una lectura NULL en cero persistido. Tabla y PDF
comparten exactamente las mismas filas; gráficas y PDF comparten exactamente
los mismos agregados/etiquetas. Todas las consultas observan la misma versión
de Core aunque sus ventanas sean deliberadamente distintas. El corte de
visibilidad DB no es un filtro por hora de captura.

## Alternativas contrastadas

| Alternativa | Consecuencia |
|---|---|
| LIMIT/OFFSET con consultas nuevas al navegar | Inserciones/borrados desplazan páginas; no congela valores ni agregados |
| Keyset + máximo ID/fecha, conexiones independientes | Orden estable no equivale a membresía/valores estables |
| Transacción abierta mientras el usuario navega/exporta | Puede dar una misma versión, pero retiene conexión/read view durante tiempo humano indeterminado |
| Copia completa en RAM | Presente actual: coste de filas O(N) en Desktop, además del render |
| **Copia temporal privada y completa, preparada en worker** | Recomendación: RAM de filas acotada y conexión liberada antes de navegar, a costa de disco O(N), tiempo de preparación y nueva política de retención |

Contraejemplo al máximo ID: A reserva ID 10 sin commit; B confirma ID 11.
El primer lector ve 11 y fija `max_id=11`. A confirma después con captura antigua.
Una segunda consulta con `id<=11` puede incluir 10 aunque no pertenecía al corte.
Además UPDATE/DELETE bajo el mismo ID cambian valores/membresía. `captured_at`
e `ingested_at` no son secuencias de commit. Un cutoff solo no da snapshot.

## Propuesta por aceptar: preparación y copia inmutable

1. Reservar un trabajo de preparación de proceso, sin cola ilimitada. Qt entrega
   solo token emitido de sesión, generación/filtro y especificación de calendario.
   Nunca widgets, conexiones ni objetos Matplotlib al worker.
2. Worker abre UNA conexión dedicada, UTC y transacción read-only con aislamiento
   REPEATABLE READ y consistent snapshot explícitos. Verificar en MariaDB 10.6 y
   Connector/Python del proyecto; no depender del default del servidor ni modificar
   settings globales. Lecturas no locking; no `FOR UPDATE` ni DDL.
3. Consultar los agregados y recorrer las filas bajo ESA transacción. Si se usa
   cursor no buffered, agotarlo/cerrarlo antes de otra sentencia. No llamar los
   getters actuales que abren conexiones independientes para construir este corte.
4. Recorrer lotes en orden UTC+ID e incorporar la identidad a un DTO interno
   aditivo. Para keyset descendente, el próximo lote usa la comparación estricta
   lexicográfica `(captured_at, id) < último_par`, nunca <= ni fecha local naive.
   Empates de microsegundo no pierden filas. Todas las páginas de construcción
   usan la misma conexión/transacción; el keyset es progreso, NO el snapshot.
5. Escribir siete celdas con representación reversible y clave interna en una
   copia local temporal privada e índice paginado EN DISCO. No pickle, float
   para DECIMAL, índice Python O(N), credenciales ni paths en mensajes/logs.
   Formato privado versionado, no nuevo contrato entre repositorios. Evaluar
   archivo de registros/índice o SQLite temporal aislado antes de escoger backend.
6. Solo tras EOF, conteo real, integridad/cierre de escritura y metadata de
   agregados/calendario coherente, terminar la transacción y publicar el handle
   inmutable. En error/cancelación: cerrar/rollback y limpiar parcial; nunca
   presentar un periodo parcial como terminado ni hacer fallback ilimitado a RAM.
   El snapshot se fija al iniciar la transacción, no al terminar la preparación.
7. Qt recibe metadata acotada y primera página de 15 filas, no el periodo entero.
   Siguientes/anteriores se leen de la misma copia en worker; lecturas single-flight
   y resultado validado por handle/sesión/generación/página. Inhabilitar navegación
   repetida mientras carga o coalescer solo solicitudes READ, nunca filas.
8. Actualizar rehace un corte completo, sin mezclar artefactos. Inserciones,
   capturas atrasadas y correcciones/borrados confirmados después del snapshot
   aparecen solo al actualizar. No conexión DB durante tiempo humano de navegación.

Consistent snapshot en REPEATABLE READ conserva un read view para las consultas
de una transacción InnoDB; READ COMMITTED no basta entre sentencias. Esto es la
base documental de la PROPUESTA, no evidencia de su wiring o coste en HydroBox.
[MariaDB: consistent snapshot](https://mariadb.com/docs/server/ha-and-performance/standard-replication/enhancements-for-start-transaction-with-consistent-snapshot),
[MariaDB: SET TRANSACTION](https://mariadb.com/docs/server/reference/sql-statements/administrative-sql-statements/set-commands/set-transaction).
La preparación todavía retiene versiones/conexión mientras dura O(N); no prometer
que es corta, libre de bloqueos de metadata/DDL ni SLA. Medir con EXPLAIN/fixtures
antes de proponer índices. La vista agregada puede materializar/ordenar en servidor;
LIMIT/keyset no prueban uso de índice ni recursos DB acotados.

## Retención, privacidad y errores: política pendiente de aceptación

- Copia es caché efímera del proceso, NO respaldo, outbox, nueva fuente de verdad
  ni recuperación durable. Puede contener toda la telemetría del periodo.
- Ubicación local privada por usuario con permisos verificables tanto Windows
  como Linux; no carpeta compartida/red, nombre derivado de email ni secretos.
  No cifrado prometido: permisos no protegen frente al mismo usuario/admin.
- El proceso permite como máximo un constructor activo; un handle visible por
  página propietaria y como máximo otro corte antiguo retenido por el único PDF.
  Si otra página/lector/cleanup retiene un corte, no admitir nuevos cortes sin
  liberar la reserva: ningún ciclo de refresh puede acumular artefactos sin límite.
  Un handle no se presta a otra sesión; los jobs ya iniciados tienen lease propio.
- Hide/logout/refresco retiran el handle de UI; el archivo se elimina al acabar
  TODOS los lectores/PDF que ya lo necesiten, no mientras un worker lo usa. Si
  la preparación queda obsoleta, detener entre lotes; un syscall iniciado puede
  tardar. No resultado/archivo viejo expuesto en nueva sesión.
- No borrar archivos desconocidos ni hacer barrido recursivo de TEMP. Creación
  exclusiva y cleanup solo sobre recursos exactos creados por este owner.
  Fallo de permisos/espacio/integridad informa error fijo y limpia lo posible,
  sin publicación parcial, retry automático, pérdida de Core ni recorte de filas.
- Fallo de cleanup queda diagnosticado en forma acotada, sin ruta/datos; impide
  admitir más cortes que acumulen residuos en esa ejecución. Cierre normal
  espera jobs/cleanup/join con Qt vivo. No garantía de borrado seguro, fsync,
  plazo de cierre ni recuperación tras kill/apagado. Puede quedar residuo privado
  tras un fallo; su saneamiento posterior necesita diseño explícito, no escaneo
  destructivo improvisado ni reapertura automática como snapshot válido.

Estas consecuencias deben explicarse al usuario antes de implementar: uso de
disco temporal, vista congelada hasta Actualizar, preparación completa antes de
presentar, posible demora y residuos ante fallo. No inferir aceptación de DEC-084
ni de la autorización para publicar las guardas de retención.

## PDF y volumen end-to-end: migración separada

Primera preparación aislada puede usar iteradores falsos y copia paginada sin
SQL/UI. No cambiar `PDFExportRequest` existente por un handle disfrazado de tuple.
Después se necesita una variante interna explícita que conserve lease del corte:
selector/reserva antes de trabajar, child sin DB/Qt/credenciales y mismo orden,
valores/tablas/gráficas completas. Un PDF aceptado nunca relee Core.

El renderer deberá consumir filas por lotes desde la copia, no `json.load` de
todo el periodo. Eliminar la tupla padre no elimina por sí solo las estructuras
ReportLab ni bytes finales completos. Estudiar salida a stage de worker y el
protocolo interno hijo/parent; no reemplazar silenciosamente el job ya probado.
Medir y probar por separado. No prometer memoria total O(1) de ReportLab, PDF o
servidor; sí exigir que la nueva capa de filas no materialice N ni omita filas.
DEC-084, layout, paginación PDF, textos, guardas de resultado obsoleto y un solo
replace se conservan. No cambiar timeout de renderer o política de cierre por
inferencia. Fallback legacy no debe ocultar fallos de la nueva ruta activa.

## Plan de evidencia ANTES de activar SQL/UI

1. Contramodelo puro de orden/paginación y límites de fences (QA de este bloque).
   No prueba de aislamiento DB ni benchmark. Casos de empates, capturas tardías,
   ID reservado antes y confirmado después, DELETE/UPDATE y todas las páginas.
   Ejecutado con Python3.10 del proyecto: 13 comprobaciones PASS, tamaños de
   página 1/15/23/512. QA fuera del repo en workspace:
   `.hydrobox-review-20261019/history-volume/reference_model.py` y
   `reference-model.json`; no nueva suite oficial ni prueba SQL por simulación.
2. Si se acepta DEC-085: constructor/pager/leases aislados con datos sintéticos,
   Decimal/NULL/0/DST, memoria de filas e índice, navegación arbitraria, corrupción,
   I/O/cleanup fallidos, cancelación/reentrada, límite de handles y cierre/join.
   Sin SQL/UI ni nueva fuente de verdad; pruebas Windows/Linux.
3. Repository de snapshot dedicado aditivo: MariaDB 10.6 TEMPORAL, dos conexiones
   y barreras de concurrencia reales para commit fuera de orden, backfill,
   UPDATE/DELETE/catalog join y todos los buckets en la misma versión. Comparar
   exactamente orden/conteos/Decimal/NULL frente a consulta completa baseline.
   EXPLAIN y volumen sintético con diferentes distribuciones; fresh/upgrade si
   cualquier SQL nuevo lo requiere; no DB persistente ni índices sin evidencia.
4. Wiring activo tabla/gráficas con tokens exactos/DEV y una preparación; cerrar,
   ocultar, cambiar filtros rápidamente, relogin y refresh no mezclan periodos.
   Port standalone preservado; no consulta ni filesystem/cleanup Qt.
5. PDF streaming/lease del mismo corte: todos los registros y páginas, captions,
   cabeceras/orden/ausencia, cancelación antes/después de permiso, errores y cierre
   compuesto. Native Windows y Linux vendor/venv; CI amd64/ARM64 propia de cada
   slice, sin sustituir evidencia de server/Jetson real.
6. Medir RAM/tiempo/disco por etapa (DB, padre, child, stage), pendientes de
   ReportLab/native draw, y actualizar inventario. No cerrar PERF-01/#27 por
   acabar el pager; fases 32–34, CI-01 y aceptación real siguen pendientes.

## Estado de este corte

Solo auditoría/diseño. No se implementó copia/lease/cursor, ni se modificó SQL,
layout, filtros, dependencias, permisos del sistema o renderer. DEC-085 quedó
retirada/Superseded2026-10-19. No implementar la política anterior. No inicio de
nueva issue/fase ni acción en Jetson requerida. Publicar la auditoría/retirada
conserva HARD GATE A; no reescribir ni borrar commits para ocultar la propuesta.
