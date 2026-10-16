# Historial — liberar el PDF después de cerrar su temporal

2026-10-15. PERF-01 / HD-022 / Desktop #27, Fase 31. Código `15fd367`
publicado con `51f118f`; propia CI `38699565376` SUCCESS ambos jobs intento1,
591/546 UI/API, seis regresiones confirmadas en ambos, 15 scripts y ambos27
media/renders/runtime/upgrade/remove/artifacts. No cambio de renderer, SQL
o formato del reporte.

## Hallazgo reproducido

`prepare_history_pdf` conservaba su variable `document` durante toda la llamada
a `stage_history_pdf`. Esta última conservaba documento, memoryview y último
chunk incluso después del cierre del temporal, mientras esperaba confirmación
de Qt. Una UI ocupada podía prolongar esa retención durante el handshake.
La liberación anterior de BackgroundCall ocurre al terminar el trabajo: no
resuelve un trabajo que todavía espera la confirmación del archivo.

Tres pruebas nuevas fallaron antes del cambio (cinco casos/subcasos): payload
vivo al ofrecer el archivo, durante espera sin confirmación/cancelación y en
tracebacks de errores posteriores a la escritura. No se fuerza `gc.collect`:
GC deshabilitado y restaurado, bytes sintéticos con observación de destrucción.

## Implementación y garantías conservadas

La escritura/validación/cierre reside en un helper que devuelve solamente la
ruta del archivo cerrado. Después se publica y espera mediante el receipt
existente. El resultado del renderer se pasa directamente a la fase de
escritura, sin una variable de documento en el frame que espera a Qt; sus
memoryviews también dejan de existir antes de ofrecer la ruta.

Se mantiene un único dueño del temporal: la escritura limpia si falla o se
cancela; tras devolver el archivo cerrado, la entrega lo conserva hasta
confirmación/cancelación/timeout y limpia en finally. Comparten el mismo
cleanup tipado, sin log de ruta o excepción privada. `stage_history_pdf`
conserva su firma para callers que ya poseen bytes; no puede ni pretende
liberar una referencia externa que el caller retenga deliberadamente.

Sin cambiar `PDFStageReceipt`, lease, claim, guardas de sesión/filtro/generación,
single-flight, señales queued ni cancelación. `os.replace` y confirmación del
guardado siguen en Qt; la escritura/close/unlink permanecen worker-owned.
Las operaciones de dominio o físicas no se mueven a background y no se añade
retry, fsync, timeout universal o ACK físico.

## Evidencia y alcance de la medición

Una muestra sintética de 8 MiB con `tracemalloc` midió bytes Python vivos al
ofrecer el temporal: **8 400 486 → 10 297**. Es un punto de retención, no peak,
RSS, memoria del renderer hijo, benchmark de cada clic ni rendimiento Jetson.
Este slice no resolvía la memoria de periodo/snapshot/JSON/PDF durante render;
tampoco elimina una referencia que conserve un renderer o caller externo.
Sucesor: DESKTOP_HISTORY_PDF_INPUT_STREAM.md mueve el JSON del padre a
un temporal worker, no el snapshot/JSON del hijo/PDF final. Publicado con
a9186cc/propia CI38825858316 SUCCESS ambos intento1; no acreditado por el
run anterior de retención poswrite.

Seis métodos nuevos en `test_history_pdf_stage_retention`: liberación previa a
entrega/espera, worker todavía activo hasta confirmar/cancelar, errores tardíos
sin payload en traceback, cancelación durante close, fallo de close con cleanup
y compatibilidad de bytes exactos/referencia del caller. Se añaden a ambos
jobs CI, triggers y guarda del comando ejecutado. Las suites existentes
verifican short writes, archivos anteriores intactos, rename Qt, cambios de
sesión/filtro/cierre/destrucción, timeout, slots y PDF real.

La primera comprobación de rename en ejecución restringida obtuvo
PermissionError/WinError 5, también al ejecutar el baseline publicado.
Con permiso de acceso a los temporales pasaron los mismos casos; no se cambió
el test ni se atribuyó el fallo a este refactor, Qt o antivirus.

**730/730** pruebas oficiales fresh Core v7/MariaDB temporal, con cleanup
confirmado; **128/128** focales Windows nativo, **128/128** Linux vendor y
**128/128** venv system-site-packages. Compilación, pip check, diff/staging
check PASS. Se mantiene la evidencia anterior de renderer/bytes/páginas:
no se cambió ese módulo ni la composición visual del PDF.

QA externa al repo: `.hydrobox-review-20261015/pdf-stage-retention`, fuente
`4bb4512` y copias explícitas, Docker local sin red/.env, pytz común pinneado.
No DB persistente modificada, secretos, dependencias nuevas o upgrade SQL.

## Continuidad

Publicación autorizada de `2e5aab1`, `549caa6`, `c51fc54`, `01b9d5b` y
`4bb4512` completada. CI **38697424027 SUCCESS**, SHA exacto
`4bb451254071d62da314dc0dc06fe6083825446a`, ambos jobs en intento 1:
585/540 UI/API (1 skip cada uno), 15 scripts y ambos 27 media/controller,
runtime/renders/upgrade/remove/artifacts. Logs confirman Mi cuenta, temas y
clics de editores en ambas arquitecturas. No rerun ni SIGSEGV nuevo.
Esa CI no cubre este sucesor local. #27/PERF-01 siguen abiertos: volumen total,
SQL paging, draw visible, metadata/rename disco, escrituras y fases 32–34;
CTRL-01/OPS-01 conservan sus gates. Web/Mobile sin cambios.
