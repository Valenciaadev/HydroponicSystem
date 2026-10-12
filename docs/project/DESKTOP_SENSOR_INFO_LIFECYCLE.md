# PERF-01 — Ownership de Características del sensor

2026-10-11. HD-022 / Desktop #27 abierto. 394f17b publicado, CI propia verde.

## Defecto y alcance

En a7537d3, metadata ya se leía con BackgroundCall, pero rechazar el diálogo
solo lo ocultaba: una consulta fake demorada terminó después y escribió
`pH antiguo` en el diálogo cerrado. No hubo DB persistente/hardware involucrado.

Se preservan cinco campos read-only, keys/unidades/descripción/estado lógico y
constructor/load_sensor_data sync de compatibilidad. La ruta deferred captura
query/key antes de iniciar; sesión Core se obtiene en Qt mediante un provider
explícito que SensorView suministra, separado del padre Qt. La sesión se usa
para ownership de presentación, no como autorización DB ni token API/cámara.
Ningún widget/provider UI se consulta en worker.

## Entrega y cierre

- Solo generación/key/sesión/permiso de entrega vigentes pueden presentar
  resultado. Metadata de otra key o formato inválido se trata como error fijo;
  ausencia normal sigue distinta del error y se limpian todos los campos.
- Reject/finished/hide/close invalidan y limpian antes de una respuesta tardía.
  No cancelan SQL ni liberan el slot antes de terminar. Reabrir mientras la
  consulta vieja sigue en vuelo coalesce una lectura nueva, sin aplicar la vieja.
- Actualizar muestra Cargando y permite retry explícito. Requests en vuelo se
  agrupan en una lectura de la última key. Compat sync descarta delivery viejo.
- SensorView conserva un solo diálogo activo, no lo reemplaza por reentrada;
  hide/cierre de página/Home desprenden metadata y rechazan el diálogo. Finally
  cancela delivery antes de deleteLater, incluso si exec falla. Fallback público
  y logs acotados anteriores se mantienen; cleanup de stop/reject es independiente.
- No hay mutación, selección de cultivo, modificación de permisos/SQL/contratos,
  datos persistentes, captura, transporte físico ni cambio Qt/framework.

## Pruebas y límite de temporización

12 nuevas regresiones: consulta off-thread/UI delivery, rechazo tardío éxito/
fallo, sesión distinta, reapertura en vuelo, última key coalesced, metadata de
otra key/malformada/error/ausencia/retry, campos parciales, compat sync, provider
fallido, integración de ambos roles/reentrada, hide y cleanup fallido.

Primera inyección reemplazaba el manejador Qt protegido y salía exit 1: se
corrigió el fixture para inyectar en stop real protegido y usar un double fuera
de Qt para fallo de boundary, sin omitir ese caso.

Primer ciclo completo: 462 tests, 2 fallos en requisitos de 3 ticks/80 ms
(Info e Inicio); focales Windows/Linux pasaron. El conteo no demuestra por sí
solo bloqueo; temporizadores pueden demorarse/agruparse, como documenta
[Qt QTimer](https://doc.qt.io/qt-6/qtimer.html#accuracy-and-timer-resolution).
No se migra a Qt6 por usar esa referencia. En ambos tests se exige ahora un
evento en el hilo UI mientras un Event confirma que la consulta aún no termina,
además de worker/UI distintos y resultados correctos. No se alarga el delay
para ocultar fallo ni se convierte en SLA real de rendimiento.

Repetición final **462/462 Python oficiales** con MariaDB temporal/fresh Core
v7/cleanup. **115/115 focales Windows y Linux** con producción final, y **25/25
Windows/Linux** de revalidación final de las dos aserciones de timing. Compile/
pip/diff PASS. Workflow agrega nuevo módulo a ambos jobs. Publicado con
dc15548: 38207086514 SUCCESS ambos jobs, primer intento; amd64 316 UI/API y
ARM64 256 (1 skip OpenAPI por runner), 12 Características incluidas, ambos 27
media/controller, runtime/artifacts y amd64 renders/upgrade/remove. Sin rerun
ni SIGSEGV nuevo; conservar límites/historia CI-02.

Renders responsive y revisión de páginas Linux ambos roles PASS; diálogo
Características admin inspeccionado. Qt Windows lectura/error inspeccionados
con botón Actualizar y cinco campos sin recortes. Evidencia fuera de Git
`.hydrobox-review-20261011/perf01-sensor-info/`. No nueva aceptación física ni
garantía de latencia real/JetPack; «Activo» es configuración, no health físico.

## Siguiente

Publicación/CI cumplidas. Lectores de Reglas be21198/b69ee14 publicados,
38211588255 SUCCESS ambos jobs; guardas modal/WRITE 912b7c0/262a3af publicadas,
38217592720 SUCCESS ambos jobs. Catálogos d686ebb/aab4834 publicados, 38222219355
SUCCESS ambos jobs; historial ejecuciones ce582e6 local, push/CI propios pendientes.
Ver DESKTOP_RULE_EXECUTION_HISTORY_RESPONSIVENESS.md. Seguir TZ-01,
después Historial/
figuras/PDF/escrituras. PERF-01 y #27 siguen
abiertos; no activar hardware, servidor, secretos, DB persistente ni deployment.
