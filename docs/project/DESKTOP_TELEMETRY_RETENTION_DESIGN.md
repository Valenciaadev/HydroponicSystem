# Retención Edge: inventario de confirmación de telemetría

Unidad #27, 2026-11-08. Política aceptada30d confirmados, nunca pendientes.
Auditoría/riesgos previos DESKTOP_RETENTION_AUDIT.md. SQLite15/Core12 intactos.

## Alcance actual

Inventario READ-ONLY por páginas; no GC, DELETE, nueva tarea, endpoint o ajuste
visible al usuario. audit_telemetry_retention recibe scope explícito, tiempo
aware del llamador y cursor (boot_id,batch_seq). No estima una hora fiable desde
antigüedad de cache/recibos. El llamador futuro debe validar fiabilidad UTC antes
de usarlo. Que un datetime tenga zona horaria no acredita reloj sincronizado.

El store recorre PK de telemetry_batches,32 por defecto, límite estricto1..100.
Incluye abiertos/no confirmados y avanza el cursor también sobre ellos, evitando
que un pendiente viejo o un marcador impida revisar lotes posteriores. Sin OFFSET,
escaneo JSON global ni metadatos de cursor persistidos. Devuelve next_after del
último leído; página vacía termina la pasada. Altas anteriores al cursor se verán
en otra pasada; el inventario no equivale a un snapshot global transaccional.

Cada lote usa lectura PK de hasta6 samples y búsquedas UK puntuales para resumen
y hasta6 envíos originales. No enlaza datos por búsqueda difusa del JSON. El scope
se verifica calculando el mismo UUID determinista de Sync1 con site/device/key.

## Criterios comprobados

- Abierto o sin payload: conservar, no fabricar muestras faltantes.
- first<=last<=closed válidos y closed anterior a now-30d. Frontera exacta conserva.
- Resumen original telemetry_batch y muestras telemetry con mismas identidades,
  índices y copias originales; lote complete tiene6, partial conserva solo recibidos.
- TODOS los envíos sent con recibo accepted/duplicate, shape cerrada, error null,
  UUID de lote original/scope, receipt_status y terminal_at coherentes.
- Mismo recibo para resumen y muestras, con fecha Core original >=closed y <cutoff.
  Respuesta duplicate antigua no renueva la retención por fecha local de llegada.
- Pendiente, rejected, sent legacy sin recibo, falta/discrepancia o fecha inválida/
  futura/reciente: no clasificar confirmado vencido. Fallos de SQLite/corrupción
  inesperada se propagan; no convertirlos en permiso de borrado.

El único resultado vencido es expired_confirmed_requires_pin_review. Es una
condición NECESARIA, no permiso de purga. No contiene método write ni booleano
'puede borrar': todavía falta revisar prueba activa y plan de conjuntos atómico.
El inventario no modifica filas, hashes, recibos, contadores ni cursores.

## Pruebas ejecutadas y pendientes

15 pruebas nuevas y31 focales PASS3.113s: recepción/Sync reales simulados,
complete/partial, frontera30d, duplicate original, recepción central con fallo del
commit local+reinicio, pendientes, legacy, rechazo, scope, copia discrepante,
fechas y cursor/límites. SQLite authorizer prohíbe INSERT/UPDATE/DELETE durante
inventario y dump completo antes/después idéntico. EXPLAIN de consulta real
keyset SEARCH por PK, sin sort temporal; las7 búsquedas de recibos usan UK.

Primer setup de fixture usó api en vez de central_api: corregido, con cleanup
registrado incluso ante error de setup. Authorizer de Python3.10 se restaura con
callback permisivo (None requiere3.11); protección read-only sin relajar.
Regresión completa906 enumeradas/plataforma: Windows850 PASS/56 skips122.732s,
Linux896 PASS/10 skips50.289s. Logs .artifacts/retention-inventory-*-final-20261108.log.
Sin cambio de fuente tras suites. CI propia pendiente de publicación.

## Trabajo que sigue ANTES de activar limpieza

1. Verificar hash/fechas individuales y pin de última lectura por sensor, estado
   de Smart Rules/intent y evidencia original de comandos/Sync/recuperación activa.
2. Mantener marcadores cerrados de batches para no reabrir/reinsertar duplicados.
   No borrar outbox aislada dejando recuperadores de journal huérfanos.
3. Definir conjunto exacto payload/journal/outbox que puede retirarse, revalidar
   dentro de transacción del owner y dejar rollback completo ante fallo/corte.
4. Componer lotes acotados en ciclo existente, con reloj fiable; medir duración y
   retraso serial real por separado. No otra DB/worker ni VACUUM en ciclo físico.
5. Probar reinicio/respuesta perdida, backlog viejo pendiente, pins, reloj incierto,
   dedupe, integridad, consultas sin reenvío y ausencia total de COMMAND por GC.

No afirmar que la retención30d está implementada por tener este inventario.
No prometer un tamaño fijo: prueba activa y marcadores pueden superar30d.

## Protección de evidencia preparada — 2026-11-08

SQLite16 añade SOLO índice parcial idx_command_rule_evidence sobre expresión
COALESCE del actor original registrado y fallback legacy actor, origin smart_rule.
No columnas nuevas ni modificación de JSON/hash. JSON1 ya se usa en recuperación
existente (json_type); no dependencia de otra DB/API/biblioteca. Si un JSON de regla
histórico está dañado, CREATE INDEX falla, revierte y no elude evidencia corrupta.
La construcción en una DB con volumen real todavía necesita medición/rollout;
lector15 rechaza16, no se promete downgrade transparente.

Fixture sintética100000 comandos/6 lecturas: SCAN460.895ms frente aSEARCH0.086ms,
mismos resultados/integridad. Solo medida local, no latencia Jetson. Artefactos
workspace retention-evidence-index-audit-20261108.py/json. Índice candidato en
fixture primero; migration16 y plan preparados después. Otra auditoría del índice
de pendientes (284.032ms/20 frente a0.641ms) NO se implementa en esta unidad;
no es requisito para proteger estas referencias ni motivo para otro servicio.

telemetry_evidence_pins consulta runtime/intent y referencias de comandos por
puntos indexados con LIMIT1; claves1..600, sin escaneo global de JSON. Conserva
las referencias de TODOS los comandos de regla que aún existen, también los
terminales: su eventual retención de metadata se resolverá separadamente antes
de liberar esa prueba. Mientras existan esas filas, puede retener telemetría>30d.

plan_telemetry_retention sigue READ-ONLY. Mantiene las seis últimas lecturas,
incluidas ausentes/fallidas/viejas (sin rejuvenecerlas), y pins. Hash semántico
original excluye edge_session exactamente como register_telemetry_sample;
observed_at individual debe estar entre first/last originales. Cambios de hash,
reloj/copia no se convierten en candidato. 'ready_for_transactional_review'
todavía exige recalcular dentro de la transacción que borre; no es token reusable.
No nuevos endpoints, comandos, workers, permisos ni runtime GC por este plan.

29 focales PASS1.892s: diez nuevas (6 fresh/upgrade15/rollback/JSON corrupto/índice/
lector viejo,4 plan/pins/hash/fecha). Dump de todas las tablas idéntico al upgrade,
restart sin pérdida. Plan dentro del authorizer read-only anterior. Regresión916
enumeradas/plataforma: Windows860 PASS/56 skips128.562s y Linux906 PASS/10 skips
52.028s. Logs retention-pins-*-final-20261108.log; sin tests en vuelo.

Siguiente unidad concreta: limpieza de volumen de telemetría cerrada/confirmada
vieja sin pins, en transacción del owner y con revalidación. Conservar marcador
de batch; eliminar conjuntamente payload/journal TELEMETRY/outbox original de
ese lote, sin tocar comandos/autoridad/calendarios/prueba activa. Probar rollback,
replay late tras restart y ausencia de COMMAND; no purgar automáticamente hasta
componer reloj confiable y ciclo existente acotado. No declarar toda la retención
Edge completa por retirar únicamente telemetría sin referencias.

## Limpieza de volumen preparada y verificada — 2026-11-08

retire_telemetry_retention_page recibe scope/UTC explícitos; no acepta un plan
viejo ni IDs externos como permiso. Recalcula recibos, copias, hashes, fechas y
pins dentro de BEGIN IMMEDIATE del store. Página1..16, todos los cambios y el
resultado de la página se confirman juntos. Todavía NO está enrutada al writer/
ciclo de runtime: esa composición y la fuente UTC fiable siguen pendientes.

Solo para lotes elegibles: elimina outbox ORIGINAL confirmada (resumen+muestras),
journal de ese agregado con whitelist telemetry.sample/batch_complete/batch_partial
y muestras, en la misma transacción. Conserva marcador de lote cerrado con todos
sus campos originales. No toca comandos, reglas, autoridad, calibración, cámara,
credenciales, cursor de calendario ni journal de otro tipo, incluso con igual
agregado. Referencia FK de autoridad a esos envíos conserva el grupo; ninguna
consulta de GC genera COMMAND ni ACK. Los IDs AUTOINCREMENT no se reutilizan.
Identidad boot canónica serial hex16 impide alias en agregados de journal.

La primitiva de almacenamiento exige transacción activa y mismo conjunto de IDs,
topics/confirmaciones; no sustituye la política temporal/pins del coordinador.
Fallo o BaseException/cancelación revierte TODA la página, incluidas otras filas
retiradas antes del fallo. Un plan externo nunca evita la revisión dentro del
escritor. Tras reinicio, replay de cualquier índice de un lote retirado sigue
late, sin nueva outbox ni rejuvenecer lectura; Sync solo selecciona pendientes
reales. Esto se verificó con TelemetryCoordinator y mapper existentes.

Para limpiar se recorren identidades vivas desde la PK de telemetry_samples,
GROUP BY boot/batch con LIMIT/keyset. No se vuelve a recorrer el historial de
marcadores sin payload: prueba con10000 marcadores y límite de5000 instrucciones
SQL comprobó página1 sin barrido global. Inventario completo sigue pudiendo
incluir marcadores; payload_only es opción interna, cerrada a booleano.

928 enumeradas/plataforma: Windows872 PASS/56 skips124.870s; Linux918 PASS/10 skips
54.139s.12 nuevas de retiro;41 focales PASS3.056s. Logs retention-gc-*-final-
20261108.log. Mixin de fixture compartida evita duplicar pruebas heredadas.

Benchmark exclusivamente sintético de240 lotes confirmados+10000 marcadores:
16 páginas,1434 muestras/1673 outbox/1673 journal retiradas,10240 marcadores
intactos, seis últimos valores idénticos, integridad OK y freelist0→600 páginas
reutilizables. Windows máximo41.013ms/media18.527ms; Linux22.319ms/17.024ms por
página de hasta16. setup no se incluye, sin hardware ni runtime compuesto. No
acredita latencia Jetson ni serial bajo carga; usar lote menor en composición y
medir allí antes de aceptación física. Artefactos retention-gc-benchmark-*
20261108.json y script homónimo en workspace .artifacts.

Borrar libera páginas para nuevas escrituras; NO garantiza que el archivo SQLite
reduzca inmediatamente su tamaño. No VACUUM bloqueante, otro servicio, DB ni
proceso de housekeeping. Marcadores y evidencia conservada pueden superar30d;
retención de metadata/comandos y aceptación offline global siguen pendientes.
No declarar toda #27/retención terminada por esta limpieza de telemetría.

Usuario recibió pregunta asíncrona read-only: timedatectl show -p NTPSynchronized
-p NTP -p TimeUSec en Jetson. Respuesta pendiente al escribir; no asumir reloj
fiable porque datetime sea aware, ni activar GC automático en hardware sin ese
contrato/composición/validación. Fuente de reloj/calidad todavía por concretar.
