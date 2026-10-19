# #27 — inventario de cambios y utilidad real

2026-10-19. Revisión solicitada por el usuario, no nueva fase ni autorización
para implementar optimizaciones. #27 OPEN. DEC-085 retirada, nunca implementada.

## Alcance verificable

Comparación Desktop `0dc2fd13460c63db8f56d8600e9d58af6259c95c` (checkpoint de
correcciones #26, antes del primer fix de #27) →
`2df470212b082396c7306a1e5a36ed88b4589409`: 161 commits /245 archivos modificados.
No atribuir a #27 funcionalidades que ya existían en el baseline.

- 65 archivos Python de runtime: +10 085/-1293 líneas, crecimiento neto8792.
- 84 archivos de pruebas: +23 673/-99;85 de docs: +11 444/-46;
  11 de herramientas/build/CI: +466/-14. No son nuevas funciones de cliente.
- Inventario AST de TODOS los65 archivos:612 símbolos añadidos o movidos y176
  modificados (incluye métodos/helpers/nested functions, no612 funciones nuevas
  de usuario). Parseo completo y clasificación de archivos, revisión focal de
  refresh/errores/escrituras/ownership. No auditoría semántica exhaustiva de
  cada línea, prueba universal de ausencia de fallos ni benchmark del cliente.
- Evidencia/índice literal por archivo/símbolo fuera de los repositorios:
  workspace `.hydrobox-review-20261019/issue27-scope-audit/inventory.json`;
  script `inventory.py` lee solamente Git/AST, no secretos/DB/hardware.
- Revisión complementaria de historial Web `be7e19b..04ea933` (57 archivos) y
  Mobile `698dda9..468dd11` (10). Son hardening de cámara/build coordinados, no
  nuevas pantallas Desktop ni transporte productivo. No cambios en esos repos.

Importancia: **Necesaria** corrige integridad/seguridad/fallo observado;
**Útil** mejora interacción con evidencia acotada; **Condicional** aporta solo
con una capacidad/volumen disponible; **Técnica** no es función nueva de usuario;
**Retirada** no debe implementarse. Más capas o líneas no demuestran beneficio.

## Lista funcional completa, agrupando helpers que sirven al mismo propósito

| # | Incorporación/cambio en esta issue | Código principal / commits de referencia | ¿Hace diferencia? / disposición |
|---|---|---|---|
| 1 | Mensajes públicos seguros para usuarios, login, clave, recuperación, registro y cuenta propia | `views/identity_errors.py`, `user_management_view.py`, `registration_view.py`, `admin_login_view.py`, `worker_login_view.py`, `settings_dialog.py`, `models/db_connection.py`;a01b578/411918b/2e5aab1 | **Necesaria**: evita mostrar SQL/datos privados/excepciones crudas. Conservar; no inventa autenticación nueva. |
| 2 | Distinguir fallo de consulta de lista vacía/sin mediciones | `models/database.py`, `views/control_errors.py`, `rule_errors.py`, `rule_history.py`;6def269/626cdbb/e56dae9/614b6a6/f261f39/fd2bc51 | **Necesaria**: un fallo no debe parecer cero/sin datos ni éxito. Conservar. |
| 3 | Sesión/página propietaria y guardas de modales, resultados obsoletos y doble clic | `views/user_interactions.py`, `rule_reads.py`, `actuator_management_dialog.py`, `actuator_view.py`, `crop_management_view.py`;912b7c0/4cee604/1546073/c6b24cb/d242de9 | **Necesaria**: no ejecutar/presentar una operación de otra sesión ni repetir dosis. Conservar; no equivale a exigir Actualizar tras cada acción. |
| 4 | Carga de Usuarios en segundo plano, filtros actuales y relectura tras cambios | `views/user_management_view.py`;087d16d | **Útil**: Qt atiende eventos durante DB; al entrar carga y tras escritura relee sin botón. Conservar. No sincronización remota continua. |
| 5 | Alta, edición/hash y desactivación de usuarios fuera de Qt | `views/user_writes.py`, `registration_view.py`, `user_management_view.py`;16c9fae/1bf954d/99d2baf | **Útil**: guardar/hash no congela UI y no duplica escrituras. CRUD ya existía; cambió ejecución, no añadió negocio. |
| 6 | Carga de cultivos/rangos y elección confirmada en worker | `views/crop_management_view.py`, `crop_writes.py`;a2dd80c/d1a661c | **Útil**: carga automática al entrar y relectura automática antes de confirmar selección; no éxito ficticio. Conservar. |
| 7 | Rangos de Inicio diferidos y actualización al cambiar cultivo | `views/summary_view.py`;5d4319b | **Útil**: evita DB en construcción/show y conserva señal de cambio de cultivo. El botón añadido es consulta/reintento, no requisito de cada lectura. |
| 8 | Catálogo de Sensores y estado/freshness con polling visible de5s | `views/sensor_view.py`;bb67569 | **Útil**: carga al entrar, refresco normal automático, pausa trabajo oculto y no solapa DB. Conservar; error de catálogo requiere reintento/reentrada, ver límites. |
| 9 | Características de sensor asíncronas y diálogo con dueño | `views/sensor_info_dialog.py`;394f17b | **Útil**: abrir/cerrar no bloquea ni deja datos ajenos/obsoletos. Conservar. |
| 10 | Listado de Avisos diferido y relectura tras revisión | `views/alert_view.py`;e49a67c | **Útil**: abre sin DB síncrona y confirma estado durable. No añade autoactualización remota del panel mientras queda abierto. |
| 11 | Listas de automatizaciones/reglas con carga diferida y relectura tras mutación | `views/rule_reads.py`, `automation_view.py`, `smart_rule_view.py`;be21198 | **Útil**: no bloquea ni publica listas anteriores a guardar. Conservar; no feed continuo de cambios externos. |
| 12 | Catálogos de editores e historial de ejecuciones en worker | `views/rule_catalogs.py`, `rule_history.py`, `rule_reads.py`;d686ebb/ce582e6 | **Útil**: editores/historial abren con progreso, sin congelar por consultas. No editor ni historial de negocio nuevos. |
| 13 | Crear/duplicar/editar/activar/pausar/eliminar reglas fuera de Qt | `views/rule_writes.py`, `automation_view.py`, `smart_rule_view.py`;e68b8ce/181655f/5d486d2/1970225/b97bb4f/24e2501/17a1578 | **Útil**: operaciones existentes no bloquean; versión/contexto y relectura preservados. Conservar; sin reintento automático de WRITE. |
| 14 | Ejecutor único de control con afinidad y recursos Core frescos | `services/control_executor.py`, `control_ports_factory.py`, `control_catalog.py`, `control_validation.py`, `actuator_command_service.py`, `dosing_service.py`;6b397f6/c18e01e | **Necesaria para el cambio asíncrono**: ordena control/recovery/ticks/OFF sin compartir gateway entre hilos. Aporta consistencia, NO transporte real. |
| 15 | Puente Qt y coordinación global de sesión/rol/ocupado/reconciliación | `views/control_bridge.py`, `control_status.py`, `controllers/control_controller.py`, `services/control_reads.py`;94e299e/63188e8 | **Necesaria para control asíncrono**: bloquea doble intención y relee automáticamente tras resultado. Un fallo de reconciliación permite repetir READ, nunca replay automático de dosis/orden. |
| 16 | Recepción de telemetría con inbox acotado y entrega Qt | `services/control_telemetry.py`, `views/control_bridge.py`;c61c982/fbbacce | **Necesaria si se mantiene owner afín**: presión explícita, conservación de admitidos y prioridad OFF aceptadas en DEC-083. No recuperación durable ni mejora medida de throughput. |
| 17 | Integración del owner en Main y cierre coordinado con espera visible | `controllers/application_control.py`, `main.py`, `views/home_view.py`, `actuator_view.py`;4ed09a8 | **Necesaria**: no abandonar trabajos iniciados ni cerrar antes del owner/OFF/join. Puede demorar por I/O; no garantía de apagado físico. |
| 18 | Tick periódico de alertas y ACK humano retenidos fuera de Qt | `controllers/alert_tick_controller.py`, `services/alert_tick.py`, `alert_review.py`, `views/alert_view.py`;e9f344a/f8aa729/9a23814/e22e0f9 | **Útil**: evaluación/guardado no congelan UI y una revisión no se duplica al cerrar. Misma lógica durable existente, no sistema nuevo de avisos. |
| 19 | Historial asíncrono con snapshot compartido y aviso automático de medición | `views/history_reads.py`, `history_view.py`;66bc6b0/7aa6a55 | **Útil**: DB fuera de Qt, datos coherentes dentro de la lectura entregada y sin copiar todo al pulsar PDF. Refresco por `edge_measurement_saved` conservado, NO congelación manual. No snapshot transaccional Core garantizado. |
| 20 | Gráficas a demanda, cache de tres canvases y dibujo en turnos Qt | `views/history_graphs.py`, `history_charts.py`, `history_view.py`;54aaea8/70ab7c3 | **Útil**: no dibujar lo oculto y ceder entre draws. Template extraído, no gráficos nuevos. Un draw sigue síncrono; mejora global de latencia no cuantificada. |
| 21 | Lectura compacta de siete columnas y fetchmany512 | `models/repositories/measurement_repository.py`, `models/database.py`, `telemetry_compatibility.py`;60f3086/dc5c4a2 | **Útil técnica**: evita dicts/columnas superfluas y lectura buffered completa en driver. NO paging SQL ni eliminación del periodo entero de RAM. Conservar sin expandir. |
| 22 | PDF en proceso aislado Agg/ReportLab | `views/history_pdf_export.py`, `history_pdf_renderer.py`, `history_charts.py`;b692c06 | **Útil**: render no ocupa Qt ni recibe credenciales DB/objetos UI. Introduce subprocess y serialización reales; no se justifica seguir reescribiéndolo sin problema medido. |
| 23 | JSON por lotes y entrada temporal de worker, tablas PDF por página | `views/history_pdf_export.py`, `history_pdf_renderer.py`;7aa6a55/f2f44b3/0dc3b51 | **Técnica útil**: reduce copias completas en padre/preparación de tablas. No cache de historial congelada; temporal se usa solo durante exportación. Hijo JSON/PDF siguen completos; no beneficio end-to-end cuantificado. |
| 24 | Stage/replace PDF, reserva de proceso y permiso final antes de guardar | `views/history_pdf_staging.py`, `history_pdf_job.py`, `history_pdf_runtime.py`, `controllers/history_pdf_controller.py`;aa0c326/6b16b41/af9cb77/92a0fb0/39cb56c | **Necesaria para exportación segura asíncrona**: evita destino parcial/doble export y espera fin real. DEC-084 aceptada. Coste: capas/leases; refresco antes del permiso cancela exportación, ver límites. |
| 25 | Soltar closures, tracebacks, filas y buffers al terminar | `views/background.py`, `history_pdf_staging.py`, `history_pdf_job.py`;dd605e3/15fd367/130df9a | **Técnica útil**: no retener datos por callbacks/resultados. Las ocho guardas finales son tests, no optimización nueva. No fuga persistente demostrada ni ahorro RSS universal. |
| 26 | Datos horarios compartidos y límites civiles DST/mes | `models/telemetry_compatibility.py`, `requirements/base.txt`, `jetson.txt`;8a6e596/1e526d8 | **Necesaria para corrección**: periodos/horas no se desplazan por offset actual o febrero. No cambiar calendarios persistidos ni zonas del sitio en silencio. |
| 27 | Sesión humana API separada para cámara, tokens solo en memoria | `config/camera_api.py`, `services/camera_api.py`, `camera_session.py`;f80b1ee | **Condicional/seguridad necesaria para cámara**: autentica sin inventar equivalencia Core/API. Aprobada DEC-080; no reemplaza login local. |
| 28 | Receptor WHEP opcional, preview/fullscreen y renovación/cierre de sesión | `services/camera_media.py`, `views/camera_controller.py`, `summary_view.py`, `home_view.py`, `requirements/camera-receiver.txt`;2fc94b8 | **Condicional**: capacidad real de software, sin cámara/relay físicos comprobados. No aporta vídeo al cliente hasta infraestructura; no instalar extra silenciosamente. |
| 29 | Correcciones visuales/clics y acceso DEV | `views/theme.py`, `ui_components.py`, `user_selection_view.py`, `actuator_info_dialog.py`, modales/vistas ya citados;38cfeb8/c51fc54/01b9d5b/3652ffe/ca8a0e8 | **Útil y solicitado**: arregla cierres por clicked(bool), paletas, cursores bloqueados, Agregar usuario DEV, logout y proporciones. Preferencias/layout general ya existían antes de esta issue. |
| 30 | Limpieza del renderer visual antes de destruir QApplication | `scripts/render-desktop-ux.py`, `render-visual-review.py`, `tests/test_renderer_lifecycle.py`;219a8a9 | **Necesaria para herramientas/CI**: defecto reproducido de previews vivos al salir. No nueva función del producto. |
| 31 | Cobertura CI restaurada/guardada, fixtures y pruebas negativas | `.github/workflows/linux-package.yml`, `ecosystem-integration.yml`, `tests/`, scripts/packaging;1dc30d2/039d07d/b8f78b7/2474542/e088c52/20dd1b3 | **Técnica necesaria en parte**: detecta regresiones y conserva ARM64; no mejora visible por sumar pruebas. No repetir/añadir suites sin motivo ni usar conteos como avance funcional. |
| 32 | Hardening Web/Mobile de WHEP y dependencias Web | Web4f24b43/20f6f97/c5c7b8d, Mobile7edf927 | **Útil para seguridad/cámara**, aceptado y probado en sus repos. URLs/Location/cleanup/CSP y cadena vulnerable de build, no features Desktop nuevas. Migración Web fue excepción de seguridad aprobada, no patrón a extender. |
| 33 | Rutas síncronas/standalone de compatibilidad y wrappers anteriores | `main.py`, `views/history_view.py`, `history_pdf_export.py`, formularios/vistas citadas | **Valor directo limitado en Main**: la ruta activa usa los nuevos owners; compat conserva llamadas/tests anteriores. `_recover_automation_executions` quedó no-op y sin caller encontrado. Candidatos de simplificación, no nuevas funciones útiles por sí mismas; no borrado amplio sin verificar consumidores. |
| 34 | Documentos de continuidad/diseño y scripts de evidencia | `docs/project/`, `scripts/render-camera-review.py` | **Soporte, no función de usuario**: deben permitir operar/cerrar la issue.85 docs cambiados y CURRENT_STATE largo/pendientes obsoletos son sobrecarga de mantenimiento, no progreso de producto. Consolidar, no seguir creciendo por costumbre. |
| 35 | Spool/copia completa privada, pager nuevo y vista fija hasta Actualizar | Solo `DESKTOP_HISTORY_VOLUME_DESIGN.md` /DEC-085 /2df4702 | **RETIRADA**: ninguna implementación runtime ni SQL que revertir. No necesidad medida suficiente, contradice automatización esperada y añade retención/cleanup. No publicar/implementar esa propuesta como aceptada. |

## Auditoría específica de dependencia de botones

| Área | Comportamiento observado | Juicio |
|---|---|---|
| Historial | Al mostrar carga; `edge_measurement_saved` dispara timer300ms y nueva lectura; filtro también carga. | No existe la congelación propuesta. Conservar. Cambios Core de otros escritores que no emitan señal no tienen descubrimiento automático global garantizado. |
| Sensores/Actuadores | Estado visible con timer5s; al volver a vista carga; control reconcilia tras resultado. | Normal automático. Fallo de catálogo de Sensores detiene polling hasta reintentar/reentrar; es un límite real, no decir que toda recuperación sea automática. |
| Rangos Inicio | Carga inicial/al mostrar y señal de cambio de cultivo; botón de reintento adicional. | Normal automático. Fallo READ queda pendiente de reintento/reentrada/cambio de cultivo. |
| Usuarios/Cultivos/Reglas | Carga al entrar y relectura automática tras mutación propia; no feed continuo de escritores externos. | No se añadió un clic obligatorio después de guardar. Actualizar sirve también para cambios externos mientras la vista permanece abierta. No equivale a sincronización continua. |
| Avisos | Carga al abrir y tras «Ya la revisé»; tick evalúa periódicamente, no conecta automáticamente cada resultado al panel abierto. | Límite de UX útil de considerar: panel abierto puede quedar viejo hasta Actualizar/reabrir. Evaluación y refresco de panel son tareas distintas; baseline ya era manual en este aspecto. |
| Errores/sesión caducada | Mensajes de reintento/Actualizar y guardas contra datos de otra sesión. | No son funciones nuevas de negocio. No quitar guardas de sesión; mejorar recuperación READ solo donde se demuestre fricción. Nunca retry automático de una dosis/escritura ambigua. |
| PDF frente a refresco | `_history_notice` invalida contexto; un refresco antes de admisión final cancela el job; después de admisión intenta una vez. Test activo lo caracteriza. | Puede obligar a repetir Exportar, sobre todo con mediciones frecuentes. Limitación REAL que revisar con DEC-084, no declarar que PDF y live refresh ya son independientes. No cambiar esa política silenciosamente en esta auditoría. |

## Qué se cambia y qué no

Retirada explícita de DEC-085 y de la orden de implementar spool/pager en la
continuidad. Se conserva historia Git; no reset/revert masivo ni borrado de las
optimizaciones de exportación existentes por confundir sus temporales con la
copia de Historial propuesta. NINGÚN cambio runtime/SQL/dependencias/UI en este
corte: no había código del comportamiento manual propuesto que eliminar.

No se afirma que todos los65 archivos sean mínimos o que todas las capas hayan
demostrado ganancia de recursos. Hay crecimiento real de código. Se conserva
lo que protege integridad/seguridad o mantiene Qt receptivo; scaffolding de
compatibilidad, polling y documentación solo valen por lo que sostienen, no
como funcionalidades nuevas. No desmontar guards/thread ownership por conteo.

Prioridades recomendadas: cerrar lista de aceptación existente; documentar
límites anteriores y verificar flujos del cliente; corregir fallos concretos;
consolidar manuales/evidencia. CTRL-01 de transporte real sigue pendiente y
productivo Disabled, no se resolvió con workers. CI-01 es P3. No añadir nueva
arquitectura de Historial, framework o retención por iniciativa automática.
No ejecutar deployment, hardware ni nuevas mutaciones Web/Mobile.

## Evidencia de esta revisión

112 regresiones existentes PASS/29.331s, Windows Qt nativo/Python3.10, siete
módulos: history_read, sensor_read, summary_read, crop_read, user_read,
rule_read y alert_read_responsiveness. Sin DB/hardware. Son revisión focal,
no nueva ejecución integral de seguridad/Core/media ni prueba Linux nueva.
Una regresión activa adicional de PDF PASS/0.709s confirma que refresh ANTES
de permiso final cancela el job, como se describe en los límites; no se cambió
DEC-084. Total113 pruebas existentes en este corte, sin tests nuevos de producto.

Sonda adicional sin añadir tests al producto: vista History diferida real con
ports sintéticos; nueva medición refresca sin botón,10 señales coalescen en una
lectura y vista oculta no consulta hasta reabrir:3 comprobaciones PASS.
QA `automatic_history_probe.py` /`automatic-history-probe.log`. Fallo inicial
de importación por ubicar sonda fuera del repo conservado en
`automatic-history-probe-import-failure.log`; corregido con PYTHONPATH del
proyecto, sin cambiar producto. No vídeo ni DB/Jetson reales.

Última CI de runtime publicada39224834906 SUCCESS ambos intento1 sobree8e7a5a,
1285/1240 UI/API,1 skip OpenAPI por arquitectura; no atribuirle esta auditoría
documental. Fuentes runtime sin modificar. Git diff/check y revisión de staging
requeridos antes del commit local; push conserva autorización separada.
