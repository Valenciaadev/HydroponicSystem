# PDF — job aislado con admisión final

2026-10-18. Desktop #27 / Fase31 / PERF-01 OPEN. DEC-084 Accepted por el usuario.
Implementación af9cb77 PUBLICADA con0119da5/cac269b por autorización posterior.
Propia CI39150496148 SUCCESS amd64/ARM64 intento1:1208/1163 UI/API,29 nuevas
confirmadas ambas, cobertura previa/runtime/media/renders/artifacts conservados.
Sin rerun. Todavía no conectada al flujo activo de Main/HistoryView. Coordinador
posterior LOCAL/AISLADO: DESKTOP_HISTORY_PDF_CONTROLLER.md.

## Alcance exacto

`views/history_pdf_job.py` acompaña los puertos PDF puros existentes. Importarlo
no carga Qt, models ni DB. Recibe `PDFExportRequest` frozen con referencias a
tuplas existentes; valida solo estructura externa/filtro/año/ruta absoluta
lexicalmente, sin recorrer filas, resolve/stat/exists en el llamador. No certifica
inmutabilidad profunda de cada celda: serialización/validación profunda sigue
en el renderer trabajador existente. Destino no se envía al subprocess renderer.

Un hilo propio no daemon prepara/renderiza/escribe/cierra el stage exclusivo
en el directorio elegido. Solo tras archivo cerrado libera request/rows y bytes
renderizados antes de esperar permiso. Reutiliza `_write_pdf_stage`, cuyo único
cambio compatible es un callback opcional de cleanup; el caller anterior conserva
su comportamiento. El nuevo job registra aparte fallos al retirar su propio
stage, sin borrar destino, barrer directorios ni repetir unlink/replace.

Estados: new → preparing → ready → admitted → replacing → finished. Cancelación
gana solo antes de admisión. `admit()` es transición breve atómica, una sola vez;
no realiza filesystem ni verifica QWidget. El FUTURO coordinador Qt debe validar
sesión/contexto original antes de llamarla, no el worker. El timeout de120s es
solo para ready no admitido y rechaza permiso tardío. No limita render/writes/
close/unlink/rename iniciados ni cambia el timeout propio del renderer actual.

Tras permiso, un único `os.replace(stage, destino)` fuera de locks y de Qt. Cambios
de contexto/cancelación ya no revocan el permiso; resultado no confirmado nunca
garantiza que destino anterior siga intacto. Éxito se confirma al retornar rename,
sin fsync/spool/rollback/retry/recovery durable. No aislamiento de otros escritores.

Resultado frozen contiene solo flags/códigos/tipos saneados ≤64 caracteres, sin
ruta, filas, traceback ni excepción cruda. `collect()` no libera trabajo por
cancelar ni por marcar finished: espera que el hilo realmente termine y hace
join no bloqueante. Luego devuelve el mismo resultado retenido. Fallo de arranque
sin hilo no intenta join; error posterior a nacimiento conserva worker real.
No callbacks a objetos Qt ni conexiones DB en worker.

Extensión LOCAL posterior junto al coordinador: el diagnóstico de resultado
también se escribe en el worker, fuera del lock y antes de collect. Un handler
bloqueado mantiene busy sin detener Qt; fallo/aborto añade diagnostic_failed sin
negar saved conocido. Fallo de arranque sin hilo queda en memoria, sin fallback
filesystem en Qt. Dos regresiones adicionales elevan el módulo a31; esas dos
NO están cubiertas por la CI publicada39150496148 (que contiene las29 anteriores).
Evidencia final de esta extensión: DESKTOP_HISTORY_PDF_CONTROLLER.md.

## Verificación local

`tests/test_history_pdf_job.py`:29 pruebas sin DB, incluidas16 carreras concurrentes
cancel/admit, excepción/aborto/arranque temprano y tardío, short write/close,
archivo incompleto, fallo parcial y cleanup separado, ruta exacta, conservación
del target previo antes de admitir, resultado ambiguo después de rename real,
ausencia de retry/rollback, recolección tras salida REAL del hilo y liberación
de request/bytes antes de ready sin gc.collect. Render real por el subprocess
anterior produce/guarda PDF válido. Bloqueos sintéticos de replace/close/unlink
dejan ≥3 eventos Qt avanzar mientras collect continúa ocupado. Eso no mide
latencia de disco real ni establece SLA.

Prueba inicial adicional detectó código vacío ante BaseException tras admisión;
corregido con resultado explícito PDF_ABORTED, no confirmado. No se omitió el
caso ni se sustituyó por retry. Matriz final de23 módulos,322 pruebas por perfil:
Windows Qt nativo172.667s, Linux vendor157.034s y Linux venv106.324s, todas PASS
sin skips/fallos. No son mediciones comparables de rendimiento del producto.
Fuente/tests/workflow (5 archivos) congelados e idénticos al overlay del contenedor;
SHA256 antes/después, logs y módulos en QA ignorado pdf-job. Linux temporal sin
red; solo archivos temporales/mocks, no DB/hardware. Compilación de los4 Python,
pip check y diff check PASS. No repetir Core/SQL porque no cambian dominio ni
persistencia. Módulo nuevo añadido a triggers push/PR y a ambos comandos CI, con
guardas de cobertura previas. Propia CI del job39150496148 PASS arriba;
la verde39147802369 pertenece al dibujo anterior, no a este código.

## Pendiente: no atribuirlo a este corte

El flujo activo `HistoryPDFLifecycle` NO usa todavía este job: su rename sigue
en Qt. Este job no instala single-flight por PROCESO, reserva de selector,
admisión contextual, entrega antiobsoleta ni barrera PDF en Main/Home. Coordinador
posterior local prepara esas guardas, todavía sin wiring activo.
El job maneja una solicitud; no es un singleton global ni una cola. No compartir
su hilo con control/avisos ni modificar seis OFF/drenaje DEC-082/083.

Coordinador de proceso/reserva/admisión preparado después, todavía local:
DESKTOP_HISTORY_PDF_CONTROLLER.md. Tras su publicación autorizada/propia CI,
integrar Main/Home/HistoryView/selector/cierre normal y
fallback con espera conjunta PDF Y control/READ Y avisos. No liberar lock de
instancia antes del join ni crear UI worker. PERF-01/paging/memoria/fases32–34,
CI-01/CTRL-01/OPS-01 siguen abiertos. Sin SQL/hardware/Jetson/deploy/Web/Mobile.
