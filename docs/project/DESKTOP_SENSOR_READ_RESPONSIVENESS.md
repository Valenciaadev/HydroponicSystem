# PERF-01 — Catálogo y telemetría de Sensores

2026-10-11. HD-022 / Desktop #27 abierto. bb67569 publicado con a7537d3;
CI 38202311514 SUCCESS amd64/ARM64, primer intento.

## Auditoría y alcance

En cd13bbc, SensorView consultaba catálogo y última telemetría al construir
Home, incluso sin entrar a Sensores. El timer seguía activo después de hide.
Repro con FakeMeasurements y reloj fijo: `_readings_unavailable` cambiaba el
banner, pero la tarjeta retenía `0 pH` y `Lectura: Actualizada` tras el fallo.
No fue evidencia de hardware ni lectura/escritura de una DB persistente.

Home de ambos roles opta por defer_load=True. No lee catálogo/telemetría ni
arranca sondeo en el constructor. Show consulta catálogo y últimas lecturas
con un job; worker captura funciones del adapter/repository. Generación e
identidad se obtienen en Qt para validar la entrega. Solo delivery queued
presenta widgets.
Actualizar recarga catálogo/mediciones; catálogo vacío exitoso no consulta
telemetría ni se confunde con fallo de catálogo.

## Ownership y sondeo

- Un solo worker async por vista para catálogo y telemetría. Refresh explícito
  descarta delivery viejo y acumula una relectura; recarga catálogo tiene
  precedencia. Ticks de 5 s mientras hay job en vuelo no lo descartan ni crean
  una cola de queries. No cancela SQL ni libera slot antes de terminar.
- Hide/cierre y cierre de Home invalidan generación, limpian mapas/tarjetas y
  detienen el timer. Show consulta catálogo vigente; otra identidad descarta
  éxito/fallo y deja datos pendientes, no de la sesión anterior.
- Catálogo fallido/vacío no mantiene sondeo. Catálogo disponible con fallo de
  telemetría conserva las tarjetas y el sondeo de lecturas; la recuperación
  sigue siendo read-only y no reintenta ninguna mutación.
- Cleanup de eventos Qt tiene guardas/logs acotados; un fallo no salta cleanup
  independiente de cámara. Se conserva la compatibilidad síncrona de
  populate_sensors/refresh_freshness y constructor default. Esas rutas pueden
  bloquear UI y cancelan delivery viejo, no el SQL que ya se está ejecutando.

## Presentación

Durante actualización/fallo, valor y freshness anteriores dejan de presentarse
como actuales. No se fabrica cero, timestamp, estado offline ni ACK físico.
Un cero real vuelve a mostrarse tras lectura válida. Claves/unidades y política
UTC/freshness siguen en los adapters y OperationalStatusService existentes.
Fallo de lecturas/presentación parcial limpia valores, pero no elimina el
catálogo válido. Fallo de catálogo/presentación parcial elimina mapas y tarjetas.
Logs solo operación/tipo/outcome; botón permite retry y muestra Cargando.

No cambian SQL, servicios, transacciones, permisos, protocol/keys ni la UI de
control. No se introducen sensores fake en producción ni transporte físico.
Características tiene nuevo slice local separado, documentado en
DESKTOP_SENSOR_INFO_LIFECYCLE.md; este slice no lo certifica con su CI anterior.

## Evidencia

16 regresiones nuevas: lazy/catalog/readings demorados con event loop activo,
worker/UI threads, ticks sin backlog, refresh coalesced, identidad éxito/fallo,
hide/show, catálogo fallo/vacío/retry, valores antiguos eliminados ante fallo
sync/async, fallo de lecturas con catálogo conservado, presentación parcial,
compat sync invalidando delivery y Home/cierre fallido para ambos roles.

450/450 Python oficiales con MariaDB temporal, fresh Core v7 y cleanup.
123/123 focales Windows y 123/123 Linux sin red/.env. Compilación/pip/diff PASS.
CI incluye módulo nuevo y regressions de OperationalStatusView en ambos jobs;
publicación autorizada y CI propia confirmadas en el bloque final de esta guía.

Render responsive y páginas reales Linux de ambos roles PASS; Sensores worker
inspeccionado con seis tarjetas. Qt Windows: cero/fallo con fixtures
inspeccionados, sin cero ni Actualizada tras fallo. Primera captura de cero
tomada antes del layout final no se aceptó; QA esperó eventos layout/paint y la
repitió. No se añade esa espera a producción ni se promete SLA de paint/clicks.
Fixture de geometría espera el reader Sensores solo en QA. Evidencia fuera de
Git `.hydrobox-review-20261011/perf01-sensors/`; manifiestos registran DPR real,
no aceptación física adicional en Jetson/monitores.

## Siguiente

Push autorizado bb67569/a7537d3 cumplido: 38202311514 SUCCESS ambos jobs,
304/244 UI/API (1 skip por runner), 16 Sensores/4 OperationalStatusView, ambos
27 media/controller, runtime/artifacts y amd64 renders/upgrade/remove. Sin rerun.
Características 394f17b/dc15548 publicado con autorización; 38207086514 SUCCESS
ambos jobs, 12 regresiones incluidas. Lectores Reglas be21198/b69ee14 publicados,
38211588255 SUCCESS ambos jobs; guardas modal/WRITE 912b7c0/262a3af publicadas,
38217592720 SUCCESS ambos jobs. Catálogos d686ebb/aab4834 publicados, 38222219355
SUCCESS ambos jobs; historial ejecuciones ce582e6 local, push/CI propios pendientes.
Seguir TZ-01 y
después fronteras PERF-01 (Historial/figuras/PDF/escrituras).
No cerrar #27 ni modificar OS/framework, DB persistente, secretos, servidor,
Jetson, wiring o hardware por estas pruebas.
