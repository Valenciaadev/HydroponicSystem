# PERF-01 — Rangos del cultivo en Inicio

2026-10-11. HD-022 / Desktop #27 abierto. 5d4319b publicado con 14b8dbb;
CI 38195887145 SUCCESS amd64/ARM64, primer intento.

## Alcance

Home de administrador y trabajador opta por SummaryView(defer_load=True).
Consulta catálogo/cultivo seleccionado y rangos mediante BackgroundCall;
solo la entrega queued modifica tooltips, límites y estado de tarjetas Qt.
Worker captura funciones de lectura/ID solicitado; identidad se obtiene en
UI antes de iniciar. No se mueve Matplotlib, widgets, scheduler ni cámara.
Gráficas iniciales siguen síncronas: no se promete eliminar toda latencia.

Actualizar rangos permite retry explícito y muestra Cargando mientras consulta.
Antes de leer se invalidan límites anteriores; tarjetas quedan sin evaluación
de rango, no con cero ficticio ni límites de otro cultivo. Catálogo sin cultivo
actual/solicitado no consulta rangos ni fabrica selección. Logs de errores solo
contienen operación/tipo/outcome. La ruta síncrona de compatibilidad conserva
sus contratos y descarta delivery async antiguo si se usa explícitamente.

## Ownership y cierre

Generación de petición + identidad + permiso de entrega impiden aplicar datos
de una sesión/cultivo anterior. Una lectura en vuelo, refresh/cambio de cultivo
coalescen en una relectura de la última petición. No se cancela el SQL ni se
libera el slot antes de terminar. Hide invalida y limpia; un cambio de cultivo
mientras Inicio está oculto no inicia trabajo extra. Show consulta la selección
actual otra vez. Cierre de Home también invalida Summary aunque ya esté oculto.

La prueba de fallo inyectado durante el cierre inicialmente produjo exit 1:
la excepción escapaba desde el evento Qt hide al detener lecturas. Home y
eventos Summary ahora protegen esa limpieza con logs acotados y mantienen
independiente la liberación de cámara. No se finge cancelación/rollback de SQL.

La señal crop_changed sigue viniendo solo de la escritura confirmada de
Hortalizas. Este slice hace async su consumidor, no la escritura ni su dominio,
permisos, SQL, transacción o contrato bool. Operador no obtiene mutaciones.

## QA y evidencia

13 regresiones: consultas demoradas de catálogo/rangos con event loop activo,
worker distinto/UI delivery, constructor <500 ms con gráficas sustituidas por
labels en fixture (no benchmark real de Home), invalidación inmediata,
coalescing/último cultivo, identidad éxito/fallo, hide/show/cierre, error/retry,
ausencia, presentación parcial, compat sync y cierre fallido independiente.

Captura QA de Hortalizas reproducía seis tarjetas sin detalle abierto: intentaba
expandir antes de recibir la recarga al volver a la página. El helper espera
delivery solo en QA y el renderer exige current_expanded == 1. No se introduce
espera bloqueante en producción. Workflow incluye nuevo módulo en ambos jobs
y trigger del script de revisión visual.

103/103 focales Windows y 103/103 Linux sin red/configuración real. Render
responsive y revisión de páginas Linux completos PASS; Inicio y Hortalizas con
detalle inspeccionados. Windows offscreen no dibujó textos y no se aceptó como
QA. Se repitió e inspeccionó Inicio del trabajador con Qt Windows: 1536×864
lógico, DPR 1.25, texto y control de rangos visibles. Linux offscreen tiene su
DPR registrado, no se presenta como escala física 125 %. Evidencia fuera de Git en
`.hydrobox-review-20261011/perf01-summary/`; manifest registra tamaño/DPR real,
no equivale a aceptación física de monitor/JetPack. **418/418 Python oficiales**
contra MariaDB temporal, fresh Core v7 y cleanup confirmado; repetición final
tras corregir el fallo de cierre inyectado. Compilación/pip/diff PASS.

## Pendiente

Push autorizado 5d4319b/14b8dbb cumplido: 38195887145 SUCCESS ambos jobs,
266/206 UI/API (1 skip por runner), 13 Inicio; ambos 27 media/controller,
runtime/artifacts, amd64 renders/upgrade/remove. No rerun ni nuevo SIGSEGV.
PERF-01 permanece abierto: Avisos tiene nuevo slice local separado, otras
lecturas iniciales/readers (Sensores/Reglas), gráficas, Historial/PDF y
escrituras/ownership aún pendientes. No Qt/OS/dependencias/contratos nuevos,
DB persistente, hardware, Jetson, secretos ni deployment; #27 no se cierra.
