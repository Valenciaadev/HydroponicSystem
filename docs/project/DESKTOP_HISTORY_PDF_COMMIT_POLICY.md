# PDF — política de admisión del guardado final fuera de Qt

2026-10-18. Desktop #27 / HD-022 / Fase31 / PERF-01 OPEN.
**DEC-084 ACCEPTED por el usuario el2026-10-18**, tras la propuesta0119da5:
«La autorizo, puedes continua». Gate funcional resuelto; no autoriza otro push.
Job inicial AISLADO publicadoaf9cb77/cac269b, propia CI39150496148 verde ambos:
DESKTOP_HISTORY_PDF_JOB.md. Actualización2026-10-19: coordinador y wiring activo
Main/Home ya publicados en39cb56c/da07c43; DESKTOP_HISTORY_PDF_RUNTIME.md describe
el presente. Las secciones de baseline inferiores son históricas, no pendientes
que deban reimplementarse. La excepción automática siguiente también fue
aceptada explícitamente el2026-10-19: «Lo acepto, puedes continuar».
Este documento conserva el diagnóstico del baseline y la política objetivo;
no confundir aceptación de producto con evidencia de wiring/CI.
Push70ab7c3/2d8ce87 cumplido; propia CI39147802369 SUCCESS amd64/ARM64 intento1,
SHA2d8ce87bea6a02ead8b8494a90085cb60c43fd0b,1179/1134 UI/API (1 skip por job).
18 pruebas nuevas de dibujo y cobertura previa/pipeline/artifacts confirmados
ambos. Esa CI prueba el dibujo publicado, no una implementación de esta propuesta.

## Enmienda aceptada: nuevas mediciones no cancelan un PDF

Auditoría2026-10-19 sobre dc17b95: señal edge_measurement_saved → debounce300ms →
populate_table(force=True) → load_history_async → _history_notice →
_clear_history_snapshot → _invalidate_pdf_export. Además, _process_pdf_current
exige identidad de snapshot/generación/READ listo. Una medición invalida el PDF
como si el usuario hubiera cambiado el periodo. No basta con quitar una llamada:
también fallaría la revalidación actual al terminar el selector o recibir ready.

Tres sondas con Main/History/coordinador reales y ports sintéticos confirman:
medición durante selector evita iniciar el job; durante render cancela; después
del permiso final conserva el único reemplazo admitido. En los tres casos la
lista muestra la medición nueva, sin cambio de filtro ni sesión.89 regresiones
existentes y3 sondas PASS por perfil Windows/Linux; detalle en CURRENT_STATE.

Política aceptada2026-10-19: el PDF usa el periodo y los datos
ya cargados al pulsar Exportar. Nuevas mediciones y sus refrescos automáticos,
incluidos fallos de esa nueva lectura, NO revocan la exportación capturada;
Historial sigue actualizándose. Cambiar periodo, Actualizar manualmente,
ocultar/destruir vista, logout o salir conservan cancelación pre-admisión.
Después de admisión se conserva el único intento de guardado ya acordado.

Implementación local: distinguir intención de exportar de versión
de datos mostrada; reutilizar las tuplas congeladas existentes, sin volver a
consultar DB ni copiar filas en Qt. Un informe conserva su referencia original
solo hasta finalizar/invalidarse y la libera; no otro cache/spool/BD, worker,
cola, API o formato. Mantener sesión emitida/página/filtro/lease como guardas,
ocupación única y cierre con join. Standalone/compatibilidad no se migra por
inercia. load_history_async(automatic=True) solo entra desde el debounce de
mediciones y su relectura coalescida; los accesos explícitos invalidan primero.
_process_pdf_current valida intención/sesión emitida/página/filtro, no la nueva
generación o disponibilidad de READ. Año capturado antes del selector. Se libera
la referencia al snapshot antiguo al invalidar o tras entrega/join real; la
reserva sigue ocupada mientras selector/worker necesitan su dueño. Sin cambiar
admisión, rename, cierre, formato ni tratamiento de fallos del job.

Doce nuevas pruebas activas y una de retención cubren selector/render/READ en
curso/error/coalescencia, acciones explícitas/relogin, guardado admitido único,
año capturado, cancelación de selector y reutilización/liberación del snapshot.
La prueba de retención verifica las celdas de periodos completos con GC cíclico
desactivado; no es una garantía global de RSS o recuperación ante kill.
Resultados finales y commits en CURRENT_STATE; propia CI requiere nuevo push.

## Baseline histórico y problema previo a integrar DEC-084

`HistoryView.generate_pdf` diferido llama `export_pdf_async`. READ, serialización,
render Agg/ReportLab aislado y escritura/cierre/cleanup del temporal ya están
fuera de Qt. No rehacer esas migraciones ni tocar el writer standalone.
`HistoryPDFLifecycle._commit_pdf_stage` recibe la señal en Qt, comprueba
receipt/request/actor/generación/filtro/snapshot y hace claim; **en esa misma
llamada** ejecuta `os.replace(stage, destination)`, log y acknowledge.

`PDFStageReceipt.wait_for_acknowledgement` ya impide retirar el temporal
después de claim, incluso con Event cancelado. Sus120s se aplican a ready sin
claim, no a un rename iniciado. Las pruebas existentes reproducen cancelación
antes de claim, protección tras claim, preservación del target anterior ante
fallo inyectado y limpieza de stages propios. No garantizan rollback universal.

Por tanto, hay un punto de no retorno incluso hoy; lo que cambia al mover el
rename es que Qt **sí podrá procesar** hide/logout/refresh/close entre su
autorización y la ejecución/retorno del syscall. No comprobar la sesión desde
un worker mediante QWidget ni mantener un mutex sobre I/O que vuelva a detener
Qt. Otra comprobación de Event inmediatamente antes del syscall tampoco hace
cancelable una operación que ya empezó ni elimina la carrera con el siguiente
evento de cancelación.

El cierre activo `ApplicationControlRuntime.closed` espera control/READ Y
avisos, no un owner PDF propio. HistoryView.stop_reads, invocado al retirar/cerrar
Home, invalida el PDF y su BackgroundCall es hijo de la vista. No atribuir a este
baseline una espera PDF explícita con
resultado de proceso, ni confundir callbacks desconectados con rollback.

Fuentes auditadas: `views/history_pdf_export.py`, `views/history_pdf_staging.py`,
`views/background.py`, `views/history_reads.py`, `views/home_view.py`,
`controllers/application_control.py`, `main.py`, `tests/test_history_pdf_staging.py`,
`tests/test_history_pdf_responsiveness.py`. Auditoría de latencia sintética:
DESKTOP_HISTORY_RESIDUAL_AUDIT.md. No nueva medición de disco real en este corte.

## Política aceptada

| Momento | Cambio de vista/filtro, Actualizar o logout | Salir de HydroBox |
|---|---|---|
| Antes de admitir guardado final | Cancelar preparación/entrega pendiente; no reemplazar destino. Esperar retorno real de trabajo/cleanup antes de liberar slot. | Cortar admisión, cancelar lo no admitido y esperar cleanup con Qt vivo. Un syscall ya en curso puede tardar en volver. |
| Qt acaba de validar contexto y admitir el reemplazo | Mantener la decisión: intentar UNA vez guardar en la ruta elegida, aunque la vista/sesión cambie antes de que el worker ejecute rename. No presentar resultado antiguo a otra sesión/vista. | Esperar guardado admitido, resultado y cleanup reales, además de las barreras existentes, antes de cerrar el proceso. |
| Operación termina | Resultado guardado solo si rename retorna con éxito; fallos/abortos sin confirmación no se reintentan solos. La presentación exige contexto original vigente. | Comunicar genéricamente resultados no confirmados/cleanup fallido y conservar espera de control/avisos. No mostrar ruta ni datos de otra sesión. |

El punto de admisión será una transición atómica, breve y en Qt, **después** de
revalidar el contexto y antes de devolver control al event loop. No ocurre al
pulsar Exportar, abrir el selector, empezar render ni recibir un temporal todavía
obsoleto. Cancelar antes de esa transición gana; después no revoca la decisión.
La aceptación no confirma que se haya guardado: eso requiere resultado worker.
Es una autorización **interna** del runtime tras validar la sesión, no un nuevo
botón/segundo diálogo de confirmación humano. La interacción sigue siendo
Exportar PDF → elegir destino → esperar el resultado.

Una exportación activa por **proceso**, incluyendo preparación/commit/cleanup;
no cola de reportes ni solapamiento después de destruir/recrear Home/cambiar de
usuario. Otro intento se rechaza como ocupado hasta terminar la operación real.
El estado ocupado no revela destino, identidad ni filas del reporte anterior.
Se conserva ruta elegida y confirmación de sobrescritura del selector actual:
no elegir otro nombre/directorio silenciosamente ni añadir guardados automáticos.
El diseño no añade aislamiento frente a escritores externos del mismo archivo.

El cierre normal puede demorar, **sin plazo máximo garantizado para filesystem**
ni botón que finja cancelar un rename/close/unlink iniciado. No cambiar ni
retrasar intencionadamente los seis OFF y el drenaje admitido de DEC-082/083:
PDF tiene trabajo propio, la barrera conjunta espera a todos con Qt vivo.
No garantizar recuperación si se mata el proceso, se apaga el equipo o falla
el disco/red. No retry, fsync, spool durable, rollback o replay nuevos.

Si rename retorna correctamente pero falla después la entrega/presentación,
no volver a ejecutar rename ni convertirlo en "archivo no guardado". Conservar
resultado del proceso hasta recogerlo realmente, separar guardado de cleanup y
no exponer mensajes privados. Cuando el resultado de la escritura no se conoce,
informar "no confirmado", sin asegurar que el archivo anterior sigue intacto.

## Diseño técnico y secuencia de integración

1. Preparar primero un job/receipt de datos puros, aislado de Views. Un dueño de
   proceso retiene trabajo, permiso exacto/ruta elegida y resultado hasta final
   real/join; sin callbacks QWidget, conexiones DB o figuras Qt en worker.
   Reserva de selector antes del diálogo anidado; cancelar el selector libera
   esa reserva sin iniciar worker ni admitir el guardado final.
2. Render/staging siguen produciendo un archivo cerrado exclusivo en el padre
   del destino. Qt admite/rechaza el ready una sola vez tras contexto vigente.
   El worker recibe permiso inmutable y ejecuta rename, logging de resultado y
   cleanup fuera de Qt. No metadata/exists/stat/unlink/replace en callback Qt;
   la autorización usa referencias/estado, no I/O de disco.
3. Estados conceptuales: preparing → ready → admitted → replacing → resultado/
   cleanup → collected. Cancelación pre-admisión va a cleanup/collected, nunca
   vuelve a ready. Locks solo protegen transiciones breves; no se sostienen
   durante I/O. No nuevo worker esperando otro job del mismo pool agotado.
4. Integrar luego en Main/Home y ampliar la barrera de salida existente con el
   PDF, también en finally/fallback. No eliminar/reiniciar owners de control/
   avisos ni usar su hilo afín para filesystem. No liberar lock de instancia
   antes de acabar jobs admitidos. La UI nunca bloquea con join/waitForDone.
   Marcar closing/cortar admisión antes de retirar vistas: ready tardío no puede
   admitir otro guardado durante el cierre.
5. Entrega Qt solo a solicitud/actor/sesión/generación/filtro/página originales.
   Conservar single-flight hasta terminación real y no liberar por hide/logout.
   Resultado/no confirmación de proceso permanece aunque desaparezca la vista.
   No restaurar automáticamente un reporte viejo en otra sesión.

Estos son criterios de integración, **no wiring activo**. El job publicado
implementa estados/I/O/resultado; coordinador posterior local prepara reserva/
contexto/admisión/entrega/cierre del componente, no una instancia activa en Main.
No cambiar lo físico, permisos, roles, SQL, formato/contenido PDF o API compartidas.

## Verificación del job y de la integración posterior

- Carreras cancel/admitir, permiso single-use, timeout ready sin permitir commit
  tardío, BaseException/fallo de arranque/worker y ausencia de payload privado.
- Bloquear artificialmente rename/close/unlink en worker: varios eventos Qt
  progresan mientras tanto; no declarar rendimiento real/SLA por esa fixture.
- Cambiar vista/filtro/refresh/logout antes y después de admisión, incluido el
  intervalo entre permiso y syscall; resultado antiguo nunca adoptado.
- Destruir Home durante preparación/commit y crear otra sesión: slot conservado,
  ningún segundo guardado/cola, todos los stages propios retirados al terminar.
- Cierre normal/fallback espera PDF Y control/avisos; PDF no bloquea el encolado/
  ejecución de OFF por compartir hilo, sin job abandonado ni lock de instancia
  liberado anticipadamente. No garantía de prioridad/latencia del scheduler OS.
- Fallo después de rename exitoso no repite ni lo declara cancelado; fallo real
  o resultado desconocido no asegura rollback, cleanup no borra destino final.
- PDF/bytes/páginas/filtros/temas/layout previos, standalone compatible y matriz
  Windows/Linux vendor/venv; nueva cobertura en ambos jobs de CI sin perder módulos.

## Gate y siguiente paso exactos

Aceptación funcional registrada arriba; no volver a solicitarla. Job puro ya
publicado y verificado por propia CI; coordinador posterior LOCAL después;
finalmente Main/Home/cierre conjunto control/avisos/PDF. No prometer cancelación
de syscalls. No volver a pedir push0119da5/af9cb77/cac269b: ya cumplido.
Solicitar NUEVO push del coordinador tras pruebas/revisión/commits, explicando
que después de su CI seguirá wiring Main/Home/HistoryView/selector/cierre conjunto.
#27/Fase31 OPEN; fases32–34/paging/memoria end-to-end/CI-01/CTRL-01/OPS-01 abiertos.
