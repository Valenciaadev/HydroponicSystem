# ERR-02 — Diagnósticos seguros en presentación

2026-10-11. Implementado y verificado localmente; publicación/CI del módulo
pendientes. Forma parte de HD-022 / Desktop #27, que permanece abierto.

## Alcance y comportamiento

Las vistas compartidas por Administrador/Trabajador de Hortalizas, Inicio e
Historial ya no imprimen las excepciones de carga de cultivo/rangos, datos y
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

No cambio de SQL/schema, auth/permisos, contratos, scheduler, hardware ni
transportes. No se mueve SQL/exportación a otro hilo: PERF-01 sigue pendiente.
El UI de éxito y la distribución visual aceptada no se rediseñan.

## Evidencia

- Diez regresiones nuevas con diagnóstico adversarial sintético, ausencia de
  SQL/PII/secreto en logs/UI/stdout, invalidación, error frente a vacío, retry y
  bloqueo PDF. Incluye recuperación de Historial usando widgets Qt reales.
- 44/44 focales Windows/offscreen y 44/44 Linux/offscreen en contenedor sin red,
  incluidos regressions visuales/operacionales de ambos roles. No aceptación
  física nueva ni prueba JetPack/monitor/compositor.
- Suite oficial: 287/287 Python contra MariaDB temporal, fresh Core v7 y cleanup
  confirmado. No DB persistente ni .env del usuario usados como base de pruebas.
- Compilación, pip check y diff check PASS; 8/8 tests de empaquetado.
- CI Linux amd64/ARM64 incorpora el nuevo módulo de tests y su path de trigger.
  La ejecución remota queda pendiente de push autorizado; el resultado del
  spine publicado anterior no se atribuye a estos cambios nuevos.

Continuidad: completar el push/CI propio; después PERF-01 por fronteras con
snapshots, ownership de figures/PDF, demoras inyectadas y entrega queued.
CTRL-01 exige diseño de transporte real; OPS-01 continúa bajo gates físicos.
