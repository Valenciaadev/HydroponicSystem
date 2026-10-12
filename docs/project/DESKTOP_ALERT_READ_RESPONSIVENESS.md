# PERF-01 — Lecturas de Avisos y revisión humana

2026-10-11. HD-022 / Desktop #27 abierto. e49a67c publicado con cd13bbc;
CI 38200350594 SUCCESS amd64/ARM64, primer intento.

## Defecto reproducido y alcance

En la fuente publicada 14b8dbb, una lectura async antigua devolvía `open`
después del refresh síncrono de una revisión confirmada `acknowledged` y
sobrescribía esa presentación. Reproducido con FakeRepository/FakeService,
Event y copia de la fila; no fue una modificación ni rollback de Core real.
El constructor de AlertView también consultaba schema/listado aunque Home
todavía no hubiera abierto el panel.

Home de ambos roles ahora opta por defer_load=True: no consulta Avisos al
construir Home. Show del panel inicia una lectura schema/listado en worker;
se capturan métodos del repository y la identidad en UI. Worker no accede a
widgets. Resultado queued se presenta solo para generación/identidad/vista
vigentes. Default constructor y refresh síncronos conservan compatibilidad.

Una lectura en vuelo; refresh descarta entrega y acumula una sola relectura.
Hide/cierre limpian tarjetas/datos, invalidan generación y desprenden resultado,
sin cancelar SQL ni liberar slot temprano. Cada reapertura consulta de nuevo
una vez, sin duplicar refresh de Home y showEvent. Home también invalida el
reader al cerrar. Finally desprende delivery si exec del modal falla; ese
error de exec conserva su propagación, no es saneamiento de todos los modales.
Los eventos de cleanup tienen guardas/logs acotados y no bloquean cleanup cámara.

## Estados y revisión

- Cargando/error/idle no muestran cero incidentes ni éxito vacío. Solo un
  listado vacío exitoso muestra 0. Error permite Actualizar explícito.
- Filtros se aplican al snapshot recibido usando la selección UI actual.
  Error/partial render eliminan filas/acciones antiguas; logs solo operación,
  tipo y outcome, sin mensaje de excepción, SQL ni payloads.
- La revisión humana sigue siendo una escritura síncrona de AlertService con
  UUID de idempotencia nuevo por acción, sin retry automático ni cambio SQL.
  Guardar bloquea reentrada hasta la relectura; no escribe con la identidad
  de una tarjeta anterior. Solo el estado durable leído se presenta revisado.
- Escritura confirmada + refresh fallido indica que se guardó pero el panel
  no se actualizó. Fallo ambiguo pide comprobar estado; nunca declara rollback.
  Resultado de revisión no se presenta a otra sesión. ACK humano no resuelve
  alerta ni confirma hardware; acknowledged conserva el problema activo.
- Una lectura normal reconstruye tarjetas una sola vez. finished libera
  controles; tras review libera botones existentes sin reconstruir las hasta
  200 tarjetas otra vez. No se añadió paging ni se movió el pintado al worker.

## Evidencia

16 regresiones nuevas: carga lazy/demora/timer y threads, coalescing/filtro,
identidad éxito/fallo, cierre/reapertura, schema/error/vacío/retry, partial
render, compat sync con SQL antiguo y postwrite, revisión confirmada/ambigua/
refresh fallido, identidad de acción/resultado, ambos roles, cleanup fallido,
exec fallido y ausencia de doble reconstrucción de tarjetas.

94/94 focales Windows y 94/94 Linux aislado sin red/.env. 434/434 Python
oficiales con MariaDB temporal, fresh Core v7 y cleanup confirmado. Compilación,
pip check y diff check PASS. CI incluye módulo nuevo y tests legacy Avisos en
amd64/ARM64; aún requiere publicación autorizada.

Renders responsive/revisión de páginas Linux ambos roles PASS. Panel admin
con aviso y worker vacío inspeccionados; Qt Windows con servicio fake generó
estados error/abierto/revisado, error y revisado inspeccionados con texto.
Conteo desconocido ante error y 1 problema activo/0 pendientes tras revisión
visibles. Evidencia fuera de Git `.hydrobox-review-20261011/perf01-alerts/`.
No aceptación nueva de monitores, DB/red/hardware reales ni garantía de todos
los clicks <1 s. Escritura/pintado/otros catálogos/Historial/PDF siguen pendientes.

## Siguiente

Push autorizado e49a67c/cd13bbc cumplido: 38200350594 SUCCESS ambos jobs,
284/224 UI/API (1 skip por runner), 16 Avisos + 2 legacy; ambos 27 media/
controller, runtime/artifacts; amd64 también renders/upgrade/remove. Sin rerun.
Sensores tiene nuevo slice local separado. Continuar readers/ownership, Regla,
Características de sensor, Historial/figuras/
PDF y escrituras en PERF-01. No cerrar #27, cambiar contratos/framework/OS,
DB persistente, secretos, servidor, Jetson ni hardware por estas pruebas.
