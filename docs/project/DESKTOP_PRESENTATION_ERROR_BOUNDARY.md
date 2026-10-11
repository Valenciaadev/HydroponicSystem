# ERR-02 — Slice de lecturas y diagnósticos seguros en presentación

2026-10-11. Implementado y verificado localmente; publicación/CI del módulo
pendientes. Forma parte de HD-022 / Desktop #27, que permanece abierto.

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

Quedan fuera de este slice los adapters de gráficos iniciales de Inicio,
mutaciones y otras lecturas de compatibilidad con prints crudos. ERR-02 no es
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
- CI Linux amd64/ARM64 incorpora el nuevo módulo de tests y su path de trigger.
  La ejecución remota queda pendiente de push autorizado; el resultado del
  spine publicado anterior no se atribuye a estos cambios nuevos.

Continuidad: completar el push/CI propio; seguir ERR-02 residual y PERF-01 por fronteras con
snapshots, ownership de figures/PDF, demoras inyectadas y entrega queued.
CTRL-01 exige diseño de transporte real; OPS-01 continúa bajo gates físicos.
