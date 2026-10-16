# Historial — entrada JSON del renderer mediante temporal del worker

2026-10-15. PERF-01 / HD-022 / Desktop #27, Fase 31. Código `f2f44b3`
publicado con `a9186cc`. Propia CI `38825858316` SUCCESS ambos jobs intento1,
602/557 UI/API, 11 regresiones confirmadas en ambos, 15 scripts y ambos27
media/renders/runtime/upgrade/remove/artifacts. Sin rerun/SIGSEGV nuevo en
ese pipeline. No cambia el renderer, SQL ni el diseño del PDF.

## Auditoría y diseño

Aunque la normalización ya usaba lotes de 512 filas, `serialize_history_pdf`
acumulaba el JSON completo en BytesIO. `compute_history_pdf` conservaba esos
bytes y los entregaba a `communicate(input=...)` mientras se ejecutaba el hijo.
La liberación poswrite de `15fd367` no resuelve esta frontera anterior.

La exportación real ahora usa un TemporaryFile binario del worker. El mismo
writer JSON sirve tanto para ese archivo como para el helper de compatibilidad
que devuelve bytes completos. Se escribe por lotes de 512 filas, se comprueba
cada escritura, se hace flush/seek y solo entonces se arranca el hijo pasando
el archivo abierto como stdin. No se reabre por nombre ni se envía una ruta al
renderer. `communicate(timeout=.1)` recoge stdout/stderr sin recibir el JSON.

El contrato sigue siendo **un objeto JSON**, no JSON Lines: mismas claves,
Unicode, orden de filas, Decimal/datetime como texto, ceros y nulls. Se conserva
la allowlist de entorno y la exclusión de credenciales Core/API, shell y ruta
de destino. El módulo hijo, los gráficos, las tablas y las páginas no cambian.

El archivo permanece abierto hasta terminar/kill/drain del hijo y se cierra
mediante su contexto también ante errores. Open/write/short-write/flush/seek
o datos inválidos impiden arrancarlo. La cancelación se observa antes de abrir,
entre lotes y antes de spawn; durante el hijo conserva kill/drain y 120 s.
No retry automático ni nuevo timeout universal de disco. Las guardas queued,
sesión/filtro/generación, receipt y rename final de staging permanecen intactos.

La API oficial de [subprocess de Python 3.10](https://docs.python.org/3.10/library/subprocess.html#popen-constructor)
admite un archivo abierto como stdin. [TemporaryFile](https://docs.python.org/3.10/library/tempfile.html#tempfile.TemporaryFile)
gestiona creación/cierre/eliminación, con diferencias de nombre entre sistemas.
No se presupone un archivo sin nombre en Windows; los tests ejecutan el hijo
real en Windows y Linux, usando su handle y comprobando limpieza al cerrar.

## Evidencia

Antes del refactor, la nueva suite de nueve métodos iniciales quedó RED:
detectó el uso del serializer completo y la ausencia de ownership del archivo.
La suite final añade dos métodos de metadatos y resultado fallido/incompleto:
11 métodos sin duplicar clases de fixtures.

Se prueban 0/1/511/512/513/1200 filas con igualdad exacta de JSON contra el
helper compatible, 12 periodos/labels, escrituras acotadas en una muestra de
20 000 filas, disco/short-write/flush/seek, dato inválido en un segundo lote,
cancelación tras el último write, fallo de spawn, cancel/timeout con input vivo
hasta drain, error del hijo y limpieza de archivo con renderer real (24 filas,
tres páginas). Las suites previas cubren más límites de páginas, 513 filas,
contexto Qt obsoleto, buffer poswrite y preservación del archivo anterior.
Ambos jobs Linux incluyen el nuevo módulo, triggers y guarda de comando real.

**741/741** oficiales con fresh Core v7/MariaDB temporal; cleanup confirmado
por el verificador y ausencia del contenedor exacto. **139/139** focales
Windows nativo, **139/139** Linux vendor, **139/139** Linux venv
system-site-packages. Compileall, pip check y diff/staging check PASS.
Sin SQL nuevo ni cambios de dependencias, renderer o plantilla del reporte.
El run publicado `38699565376` verifica `51f118f` (retención poswrite), no este
nuevo input: ambos jobs SUCCESS intento1, 591/546 UI/API y ambos27 media/
runtime/renders/upgrade/remove/artifacts. No rerun/SIGSEGV nuevo.

Medición sintética externa al repo, tres muestras de 100 000 filas ya creadas
antes de iniciar tracemalloc, comparando `51f118f` con el nuevo código:

| Punto medido en el padre | Baseline | Entrada por archivo |
|---|---:|---:|
| Bytes Python vivos al arrancar el hijo simulado | 6 309 840–6 320 372 | 20 893–39 031 |
| Peak trazado de la preparación | 6 759 441–6 765 581 | 455 754–474 196 |
| Tiempo de preparación, sin renderer | 0.760–0.811 s | 0.748–0.782 s |

No se deduce una mejora de latencia de esas muestras. Excluyen snapshot,
renderer real, RSS, caché del SO y comportamiento de discos lentos/Jetson.
QA reproducible en `.hydrobox-review-20261015/pdf-input-stream/`: archive del
baseline, patch explícito, `measure.py` y `verify-linux.sh`, sin .env/datos reales.

## Coste y límites pendientes

Se intercambia una copia completa en heap del padre por I/O y espacio temporal
proporcional al JSON completo. Los lotes acotan filas, no bytes de una celda
arbitrariamente grande. Un disco lleno o no escribible produce error visible
sin sustituir el PDF anterior. El temporal contiene datos del reporte, no
credenciales; no se loguean su ruta ni mensajes privados de excepciones.

El snapshot completo sigue en el padre; el hijo todavía lee/parsea todo stdin,
conserva sus filas y genera el PDF completo. stdout/final PDF también siguen
completos. El helper compatible devuelve bytes por definición. No es streaming
end-to-end ni paginación SQL. Cierre/eliminación normales no garantizan cleanup
tras kill del padre/corte eléctrico ni borrado seguro del almacenamiento.
Event no interrumpe syscalls de disco; rename/guardas/logging finales siguen
en Qt. Volumen total/SQL paging/draw visible/escrituras, manuales y aceptación
integral siguen pendientes. #27/PERF-01/CTRL-01/OPS-01 abiertos, sin cambios en
Web/Mobile, infraestructura, hardware, contratos compartidos o DB persistente.
