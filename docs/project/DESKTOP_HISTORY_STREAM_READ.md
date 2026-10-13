# Desktop — PERF-01: consumo de filas crudas por bloques

2026-10-12. Seguimiento de compact READ. No nuevo SELECT/DDL/migrations,
política de filtros/zonas horarias, paginación SQL, muestreo o límite de filas.
No cambios de Views, renderer, contratos compartidos, roles o WRITE de dominio.

## Implementación y ownership

Antes el adapter materializaba todos los tuples crudos y después otra lista
con las fechas convertidas. Ahora consume stream_history_rows dentro de un
context manager: una conexión propia y un cursor dictionary=False,
buffered=False, el mismo SELECT de siete columnas/bounds/order. El iterator
fetchmany(512) entrega sucesivamente todo el resultado; no fetchall ni segunda
consulta de páginas. None/batch malformado o >512 es un error, no EOF exitoso.
Se mantiene el orden, valores, precision y conversión utc_naive_to_local.

get_history_rows permanece compatible: devuelve la lista cruda completa,
materializada explícitamente dentro del contexto. get_snapshots completo/
metadata permanece intacto. Los adapters públicos siguen devolviendo listas
de siete tuples; su consumer y congelación posterior en worker permanecen
sin cambio funcional. Mocks existentes ahora inyectan en el port de stream
real, usando contextos, no errores accidentales de un Mock sin configurar.

El contexto cierra el iterator y la conexión en EOF, excepción o salida
temprana. Con resultado pendiente se descarta directamente esta conexión
dedicada, sin cursor.close que Pure Connector/Python rechaza ni drain de todo
el resultado para poder reutilizarla. El factory Core actual crea conexiones
nuevas; no se añade ni certifica pooling para este API. No GC finalizers de
cursores ni un generator con recursos que sobreviva fuera del contexto.
Al salir el iterator queda cerrado; un error tardío/fetch/transform/cleanup
no devuelve el prefijo parcial. strict genera el mismo error público seguro,
default mantiene [] y logs solo tipo/operación/outcome. No retry automático,
abort de transacción WRITE ni query-kill.

Consulta documental e inspección del driver local confirmaron los contratos:
[cursor buffering](https://dev.mysql.com/doc/connector-python/en/connector-python-api-mysqlconnection-cursor.html)
y [fetchmany](https://dev.mysql.com/doc/connector-python/en/connector-python-api-mysqlcursor-fetchmany.html).
No versiones/dependencias cambiadas por esa consulta; no garantía de memoria
interna de cada driver/servidor a partir de un argumento Python.

## Evidencia y límites

10 unit nuevas: batches/demanda/order/chunk<=512/un único SELECT/no fetchall,
salida temprana/unread/conexión descartada/iterator cerrado, fallo tardío y
privacidad, invalid batch, mapper error sin prefijo, compat raw list,
cleanup fallido/default/empty/cinco adapters. Dos DB integration nuevas,
solo verificador oficial aislado: 515 batches reales sin mediciones y salida
tras primera fila con unread_result True, conexión desconectada/iterator
cerrado y nueva lectura completa; mapper falla tras primera fila con
resultados pendientes, sin mensaje privado ni conexión reutilizable.

698/698 oficiales fresh Core v7/MariaDB temporal/cleanup PASS; 251/251
focales Windows nativo, Linux vendor y venv system-site-packages cada uno.
Incluyen los cuatro módulos ARM restaurados, packaging guard, Historial/
PDF real/copies/staging/periodos/errores/visual/Home ambos roles. Compile/
pip/diff PASS. No DDL/migrations/views o texto SQL nuevos: no otra suite
de upgrades por cambiar el método de consumo; compact READ predecesor ya
verificó fresh/upgrade v6→v7. DB persistente/hardware/secretos sin tocar.

Muestra única 80 000 filas, cursor fake que produce filas durante tracing,
peak Python raw-list materializada→consumo directo 19.07→11.11 MiB. Todas
las filas se entregan; fuente/celdas compartidas y misma conversión. No RSS,
servidor/red real, tiempos/SLA/Jetson medidos. QA externa perf01-stream:
fuente87d78f5 + mounts explícitos, Linux temporal sin red/.env/wheel pinneado.
CI añade unit a ambos jobs/triggers, integration solo suite Core temporal.

Publicación anterior autorizada 1dc30d2/60f3086/87d78f5 cumplida; propia
CI 38327422582 SUCCESS ambos jobs intento 1, SHA 87d78f5: 549/489 UI/API
(1 skip OpenAPI cada uno), 15 scripts/entorno, ambos 27 media/controller,
runtime/renders/upgrade/remove/artifacts. Logs confirman ejecución de los
cuatro módulos/34 tests ARM restaurados y guard CI. CI-03 corregida/publicada
con evidencia; se conserva el historial de la CI verde incompleta anterior.
Sin rerun ni SIGSEGV nuevo en este corte. No prueba este sucesor local.
Seguimiento: dc5c4a2/535464a publicados, 38330053483 SUCCESS ambos jobs intento 1,
SHA535464a: 559/499 UI/API (1 skip cada uno), diez stream en ambas arquitecturas,
15 scripts y ambos 27 media/renders/runtime/artifacts. No rehacer stream ni
usar esa CI para el sucesor PDF page-volume: DESKTOP_HISTORY_PDF_PAGE_VOLUME.md.
0dc3b51/7407771 ya publicado, 38333106002 SUCCESS ambos intento1; nuevos locales
framesdd605e3/gutter38cfeb8 entonces: DESKTOP_BACKGROUND_RETENTION.md y
DESKTOP_SIDEBAR_NATIVE_GUTTER.md. Ya publicados con86100f5/38372793520 SUCCESS
ambos intento1; nuevo local2e5aab1: DESKTOP_PROFILE_ERROR_BOUNDARY.md.

Se acota solo el almacenamiento crudo intermedio: la lista final convertida,
snapshot congelado, JSON y PDF siguen completos en memoria. UI hide/refresh
descartan delivery pero no abortan esta lectura SQL; el slot se retiene.
No snapshot DB atómico entre registros/agregados/labels ni bounded-memory
end-to-end, SQL paging/index nuevo, cancel de syscall, SLA global o aceptación
JetPack física. Siguiente: publicar/verificar ERR-04 perfil y después auditar
volumen total/SQL paging/draw visible/metadata disco/escrituras restantes.
#27/PERF-01/CTRL-01/OPS-01 abiertos, Web/Mobile sin cambios; no deployment,
Jetson/servidor/hardware, fechas persistidas o ACK fingido.
