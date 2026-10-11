# ERR-02 — Cierre de sesión y exportación PDF

2026-10-11. HD-022 / Desktop #27 abierto. Módulo publicado con CI propia verde.

## Causas corregidas

1. El receptor se detenía antes de invalidar la sesión API de cámara. Una
   excepción de stop podía conservar principal/credenciales. Ahora la sesión
   se invalida primero, se desprende el receptor, se limpia frame/preview y se
   solicita cleanup remoto aunque stop falle. Log solo tipo, no diagnóstico.
   No se afirma que un receptor fallido haya terminado ni revocación remota.
2. Home detenía la misma cámara antes de delegar logout al controller. Se
   elimina ese doble stop en el flujo válido. Identidad Core inválida antes de
   cleanup/I/O; selector visible antes de cerrar el último Home. Fallo de un
   Home no impide cerrar el otro; timers detenidos. Navegación fallida no salta
   cleanup/solicitud safe-off ni muestra una pila autenticada como fallback.
3. Exportar escribía directamente sobre el destino y limpiaba imágenes solo
   al tener éxito. Ahora escribe en un archivo provisional en el mismo
   directorio; imágenes en TemporaryDirectory; reemplazo atómico solo después
   de terminar PDF y cleanup de imágenes. Fallos conservan el destino anterior
   en los escenarios probados y liberan el botón/guard de reentrada. Cleanup
   de provisional también protegido con log acotado, sin borrar el destino.
4. La exportación real fallaba porque ReportLab Table recibía `col_widths`,
   parámetro inexistente. Corregido a `colWidths`, mismas anchuras/layout.
   Una regresión usa el writer real, no solamente mocks de exportación.

## Contratos e invariantes

OFF conserva seis keys/intentos y restore_desired_state_on_failure=False.
No hay retry de mutación ni confirmación física ficticia. El resultado es
aceptación del gateway, no ACK/estado observado. Logs de logout/shutdown,
safe-off, receptor y PDF ya no muestran str(error)/traceback/PII/rutas de salida.
No se cambia SQL, transporte productivo, API, permisos/roles o calibración.
Solo gateways/API simulados en tests, no hardware ni datos persistentes.

PDF toma snapshot de filas/filtro/figuras después del diálogo de archivo;
figuras se usan únicamente en el hilo UI. Botón Exportando y guard de reentrada,
sin promesa de paint previo ni event loop fluido: render/escritura sigue
síncrona (PERF-01). Layout, columnas, periodos y valores zero/missing intactos.
No garantía fsync/durabilidad ante apagón, formatos arbitrarios, retención
segura de temporales que el OS impida limpiar ni exportación async.

El cierre normal oculta ventanas y detiene timers; no certifica eliminación de
todos los widgets/callbacks de procesos externos ni de lectores ya en vuelo.
Eso se mantiene en auditoría de ownership/concurrencia de PERF-01. No es un
saneamiento universal del bootstrap/main ni validación física de apagado.

## Evidencia

`tests/test_exit_export_error_boundary.py`: 16 regresiones. Incluye seis OFF
sin retry, limpieza independiente de Homes, identidad antes de I/O/navegación,
fallback sin mostrar sesión previa, shutdown acotado, fallo real de receptor
con session fixture sintético y cleanup API, PDF cancel/guard/staging/render/
replace/cleanup, conservación de bytes anteriores y generación ReportLab real.

**66/66 focales Windows** (módulo + cámara/controller, integración Edge simulada
y presentación), compilación/pip/diff check PASS. **379/379 Python oficiales**
con MariaDB temporal/fresh Core v7 y cleanup confirmado. **101/101 Linux**
sin red/.env, source tar + cinco mounts read-only, más render responsive PASS.
No SQL modificado ni DB persistente tocada. Publicado `aa0c326`/`835d59a`,
CI `38176226791` SUCCESS ambos jobs, primer intento: 227 UI/API amd64 y 167
ARM64 (1 skip OpenAPI por runner), incluidos 16 tests del módulo y writer
ReportLab real. Ambos pasan 27 media/controller/runtime/artifacts; renders/
lifecycle amd64 y paquete nativo ARM64 verdes. No reaparición CI-02 ni prueba
de causa/fix del incidente. No acredita el slice posterior local de Usuarios.

Con guía PDF: writer real generó `history-qa.pdf` sintético de 50 filas con
zero y missing. Poppler renderizó cuatro páginas; inspeccionadas las cuatro
sin recortes/solapamientos/glifos ilegibles. pypdf confirma 4 páginas, 50 filas,
3 cabeceras repetidas y 4 pies. Warning Poppler de fuentes Symbol/ArialUnicode
no afecta los glifos usados/resultado observado, no se cambian fuentes del OS.
QA es fixture, no reporte operativo ni aceptación visual física del usuario.
Archivos fuera de Git `.hydrobox-review-20261011/err02-exit-export/`.
