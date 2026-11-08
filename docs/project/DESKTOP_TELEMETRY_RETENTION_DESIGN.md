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
