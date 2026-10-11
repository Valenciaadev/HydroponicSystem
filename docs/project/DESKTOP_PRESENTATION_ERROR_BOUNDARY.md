# ERR-02 — Slice de lecturas y diagnósticos seguros en presentación

2026-10-11. Primer slice `6def269`/`626cdbb` publicado con el checkpoint
`8640143`; seguimiento de gráficas `e56dae9` publicado con `88874c7`, CI
`38119646178` SUCCESS amd64/ARM64. Catálogos y cambio de cultivo verificados
localmente, pendientes de publicación/CI propia. Forma parte de HD-022 / Desktop #27,
que permanece abierto.

## Alcance y comportamiento

Hortalizas y las vistas compartidas de Inicio/Historial ya no imprimen las
excepciones de carga de cultivo/rangos, datos y
gráficas. Usan eventos estructurados con componente, operación, tipo de excepción
y outcome. No pasan str(error), SQL, parámetros, nombres/correos, credenciales,
traceback, payloads ni rutas del archivo PDF al logger/UI.

- Hortalizas: fallo de lectura de rangos muestra un texto fijo recuperable;
  no presenta límites cero como sustituto ni dispara un modal al construir.
  Inicio/Hortalizas se reutilizan al navegar: el aviso indica reabrir la
  aplicación, no promete una nueva lectura por cambiar de vista. Retry sin
  reinicio y lectura asíncrona se tratarán con PERF-01.
- Inicio: fallo de cultivo/nombre/rangos o ausencia de selección invalida
  rangos y tooltips anteriores. Recalcula presentación sin alterar mediciones,
  freshness, gauges ni estado físico. El nivel de agua mantiene su tooltip
  independiente, pues no usa esa evaluación de rangos de cultivo.
- Historial: fallo de lectura limpia datos/paginación, distingue fallo de un
  periodo vacío y deshabilita PDF. El filtro fallido no queda cacheado como
  éxito; una nueva lectura del mismo periodo puede recuperarse.
- Fallo al graficar: oculta/limpia los ejes parciales, incluido el eje ORP,
  deja datos de tabla disponibles y deshabilita exportación parcial. La
  invocación directa de generate_pdf también respeta ese bloqueo. No registra
  exportación como terminada si se ha rechazado antes de abrir el diálogo.
- Mensajes de éxito de rangos/PDF usan eventos fijos sin nombres/IDs/rutas.
  Otros logs/prints y fallos de escritura PDF no se declaran saneados por esto.

La revisión de la frontera real detectó que los adapters de compatibilidad
absorbían errores como listas vacías antes de llegar a las vistas. El seguimiento
añade `strict=True` keyword-only a lecturas de cultivos/rangos, promedios e
historial. Estas vistas optan por DesktopReadError con texto fijo y contexto
suprimido; el default mantiene sus retornos legacy y successful datasets.
Los adapters afectados y connect_v2_db tampoco registran str(error); configuración,
conexión y UTC conservan cleanup/None pero solo registran tipo y operación.
No se cambia la conexión, SQL, transacción, periodos/UTC, orden ni zero/missing.

El seguimiento de Inicio protege los adapters de gráficos iniciales; el último
slice trata catálogos/info sensores y lectura/cambio de cultivo, descritos abajo.
Actuadores/info/dosing (tracking_error) publicados `f261f39`/`769080b`, con
22 pruebas y CI `38172760558` intento 2 SUCCESS; CI-02 conserva primer renderer
exit 139 sin causa demostrada. Ver DESKTOP_CONTROL_ERROR_BOUNDARY.md.
Automation/Smart Rules publicados `fd2bc51`/`a8b24cb`, con 13 pruebas y CI
`38174275713` SUCCESS; ver DESKTOP_RULE_ERROR_BOUNDARY.md. Cierre/cámara/PDF
se tratan localmente `aa0c326`, con 16 pruebas y writer/PDF real revisado,
CI propia pendiente; ver DESKTOP_EXIT_EXPORT_ERROR_BOUNDARY.md. No saneamiento
universal de bootstrap/adapters inactivos; ownership/performance siguen aparte.
Login/recuperación/registro se inventarían aparte como ERR-03: los mensajes de
Gestión de usuarios no cubren toda identidad. `411918b` publicado con `12c45ea`,
CI `38170104376` SUCCESS ambos jobs con 16 regresiones. Ver
DESKTOP_IDENTITY_ERROR_BOUNDARY.md; no certifica recuperación/entrypoint. ERR-02 no es
redacción universal ni está cerrado globalmente; inventariar/tratar esas rutas
residuales antes del cierre #27. No se amplían permisos del Trabajador.

No cambio de SQL/schema, auth/permisos, contratos, scheduler, hardware ni
transportes. No se mueve SQL/exportación a otro hilo: PERF-01 sigue pendiente.
El UI de éxito y la distribución visual aceptada no se rediseñan.

## Evidencia

- Catorce regresiones nuevas con diagnóstico adversarial sintético, ausencia de
  SQL/PII/secreto en logs/UI/stdout, invalidación, error frente a vacío, retry y
  bloqueo PDF. Incluye recuperación de Historial usando widgets Qt reales.
- Primer corte: 44/44 focales Windows y Linux. Seguimiento real de adapters:
  41/41 focales Windows/offscreen y 54/54 Linux/offscreen en contenedor sin red,
  incluidos regressions visuales/operacionales de ambos roles. No aceptación
  física nueva ni prueba JetPack/monitor/compositor.
- Suite oficial final: 291/291 Python contra MariaDB temporal, fresh Core v7 y cleanup
  confirmado. No DB persistente ni .env del usuario usados como base de pruebas.
- Compilación, pip check y diff check PASS; 8/8 tests de empaquetado.
- CI Linux amd64/ARM64 incorpora el módulo de tests y su path de trigger.
  La publicación autorizada del primer slice ejecuta `38118120722` sobre
  `8640143`; su resultado se registra en CURRENT_STATE. El spine anterior
  `38116391101` precede estos cambios y no los acredita.

## Seguimiento: gráficas iniciales de Inicio

Los dos adapters conservan su contrato QWidget. La frontera compartida captura
fallos de lectura, conversión, construcción y primer draw del canvas. Solo
registra operación/tipo/outcome; devuelve un QLabel con propiedad de fallo y
texto fijo. Inicio interpreta esa propiedad para mostrar un aviso de error,
no el mensaje normal que promete una gráfica al recibir mediciones. El aviso
indica reabrir la aplicación: no se promete retry automático en una vista cacheada.

Una consulta vacía sigue siendo ausencia de mediciones, no error. Valores válidos,
ceros, missing, orden cronológico, conversión UTC/local, límite de diez snapshots,
estilos y distribución aprobada permanecen iguales. Figures creadas directamente
no se registran en el manager global de pyplot; un canvas cuyo draw falla recibe
deleteLater y no se expone como gráfica parcial. No implica captura ni datos reales.

Ocho regresiones nuevas (22 en el módulo), con repositorios y Qt reales frente a
fixtures sintéticos: lectura, número/fecha inválidos, construcción parcial, draw,
normal empty, éxito y propagación hasta las tarjetas de Inicio. Comprueban ausencia
de SQL/PII/secreto en UI/log/stdout y que no se añaden figures globales. **49/49
focales Windows/offscreen; 62/62 Linux/offscreen** en contenedor efímero sin red.
Suite oficial **299/299 Python** sobre MariaDB temporal, fresh Core v7 y cleanup
confirmado; compilación, pip check y diff check PASS. No aceptación física nueva.
CI `38119646178` sobre `88874c7` ya confirma
114 UI/API amd64 y 64 ARM64 (1 skip OpenAPI por runner), 27 media/controller
por arquitectura y runtime/artifacts. CI Linux ejecuta este mismo módulo en ambos jobs;
no requiere ampliar ni omitir checks del workflow.

La lectura y el primer draw siguen síncronos; este corte no declara resuelto
PERF-01 ni protege futuros redraws nativos ajenos a la construcción inicial.
El slice siguiente trata get_sensors_catalog/get_sensor_info y lectura/cambio
de cultivo. Persisten prints de logout/Home y escritura/cleanup PDF.
save_measurements_every_6h conserva deuda en el adapter del hardware_thread
inactivo: no se ejecuta desde el Desktop activo ni se reactiva en este corte.

## Seguimiento: catálogos, características y selección de cultivo

get_sensors_catalog/get_sensor_info añaden strict keyword-only opt-in. Sus
retornos legacy [], None y los datasets válidos no cambian por defecto; con
strict propagan un error público fijo, con logs solo de operación/tipo/outcome.
SensorView y SensorInfoDialog lo usan, incluyendo la lectura existente en
BackgroundCall. Fallo de catálogo distingue unavailable de empty y elimina
tarjetas/mapas anteriores; recargar no duplica tarjetas. Características limpia
todos los campos al fallar o faltar el sensor, también tras una presentación
parcial inválida. Apertura de diálogo no muestra str(error) ni imprime la key.

Hortalizas y selector usan lecturas strict y mensajes inline distintos de
catálogo vacío. Al recargar se limpian referencias, tarjetas y detalles previos;
el selector elimina también spacers, sin acumularlos al reabrir. El texto del
botón se deriva del snapshot cargado, sin otra consulta SQL para dibujar el label.
Reabrir selector reintenta una lectura, nunca una mutación automáticamente.

La selección no cambia badges optimistamente. Muestra Guardando… y bloquea
envíos repetidos pendientes. Tras la escritura se relee Core; solo bool True
del adapter de escritura permite emitir crop_changed. Bool False conserva el contrato pero
usa log seguro y mensaje de **no confirmación**, no promete rollback ni ausencia
de escritura ante un fallo ambiguo. Éxito de escritura y fallo posterior de
lectura se presentan por separado. Finalmente se libera el botón/slot. No SQL,
transacción, validación de dominio, permisos o ruta de Trabajador modificados:
Gestión de Hortalizas sigue administrativa; Sensores/Características compartidos.

Trece regresiones nuevas (35 en el módulo), con repositorios/Qt y fixtures
sintéticos: strict/default, error frente a empty/ausencia, invalidación/retry,
callbacks queued reales, no éxito/doble envío/retry de mutación, éxito con fallo
posterior de refresh y ausencia de SQL/PII/secreto. **62/62 focales Windows,
75/75 Linux sin red y 312/312 Python** oficiales con MariaDB temporal, fresh
Core v7 y cleanup; compilación, pip check y diff check PASS. No DB persistente,
secretos/hardware ni aceptación física nueva. Publicado `614b6a6`/`88a2533`:
CI `38121107833` SUCCESS amd64/ARM64, incluidos 35 tests del módulo, 127/77
UI/API (1 skip OpenAPI en cada runner por Web ausente), 27 media/controller
por arquitectura y runtime/artifacts. No JetPack/HIL ni cobertura de ERR-03 local.

Carga/escritura de cultivo y catálogo inicial aún síncronos. QTimer difiere
la mutación pero no la mueve de hilo; no se afirma spinner pintado antes de SQL
ni latencia real de DB/Jetson. La lectura deferred de Características ya existente
permanece queued. PERF-01, PDF y logout no se declaran resueltos por este corte.

Continuidad: publicar/verificar cierre/PDF local; conservar diagnóstico CI-02
y PERF-01 por fronteras con
snapshots, ownership de figures/PDF, demoras inyectadas y entrega queued.
CTRL-01 exige diseño de transporte real; OPS-01 continúa bajo gates físicos.
