# Historial y PDF en el flujo B

Estado2026-10-23: puerto opcional implementado para la vista existente; Main
todavía no lo inyecta. No es la activación de B ni el cierre de #27.

## Origen y presentación

- `APIMonitoringSource.history` usa la misma APIHumanSession, sitio y scope
  `telemetry:read`. Solo GET de telemetría existentes; ningún login, endpoint,
  schema, caché, ejecutor ni escritura nueva. No consulta Core como fallback.
- Recorre cursores de 100 eventos hasta fin explícito. Rechaza ciclos,
  duplicados, orden regresivo incorrecto y filas fuera del periodo. Un fallo
  intermedio invalida la observación completa, no entrega un informe parcial.
- Conserva los filtros y límites civiles locales existentes, incluidos DST y
  meses de longitud variable. «Mes anterior» conserva su semántica legacy de
  mes móvil, no se renombra silenciosamente como mes calendario. Cuatro
  intervalos semanales para ese filtro; 3/6/12 intervalos mensuales para otros.
  Cada lectura captura una sola hora local; API recibe límites UTC `[desde,hasta)`.
- Los promedios usan las mismas filas observadas, por sensor y muestras
  presentes; faltantes/intervalos vacíos son None. Tabla API muestra raya y
  gráficas/PDF muestran huecos, nunca ceros ficticios. Una lectura real de cero
  sigue siendo cero. Web de771ea LOCAL corrige el feed a objeto `{}` y comparte
  SnapshotReadings con summary; ingestión mantiene Readings(minProperties=1).
  Mobile196229b LOCAL acepta ese objeto sin perder cursor/caché y rechaza valores
  malformados. Desktop conserva compatibilidad con `{}` y solo `[]` vacío de
  servidores anteriores, nunca arrays con valores. No nuevos endpoints/DB ni
  relajación de ingestión; coordinar publicación de los tres repos antes de
  aceptación conjunta.415 Laravel Windows/Linux,85 Mobile+lint/build y61
  consumidores Desktop Windows/Linux PASS; todavía no inyectado en Main.

## Vida útil y exportación

Se reutilizan BackgroundCall y el renderizado cooperativo de Historial; HTTP y
proyección van al worker, no a Qt. Un solo READ; cambiar filtro/ocultar cancela
la entrega y las siguientes páginas, no aborta el HTTP iniciado. La vista API
exige el HistoryPDFController del proceso; no crea otro exportador independiente.
La raíz futura aún debe retener y esperar los workers al cerrar.

Actualización automática visible 60s después de finalizar, sin solapamientos,
también tras fallos: Actualizar es opcional. No hay consultas estando oculta.
Un refresco automático conserva tabla/página durante la consulta y el PDF del
clic; cambiar filtro, sesión o cerrar invalida el permiso aún no admitido.
Contexto API (generación/UUID/cliente/configuración) y token opaco del proceso
se comprueban antes de seleccionar/admitir/presentar. El coordinador conserva
su política previa: tras admisión de guardado no promete deshacer `os.replace`.
No hay replay, destino ni credenciales en el worker de renderizado.

## Límites conocidos

El coste es O(N) en tiempo y memoria del periodo completo, como el informe
existente, no solo 100 filas. La API actual no ofrece agregados por intervalo
ni revisión transaccional de toda la paginación. El límite temporal excluye
capturas futuras/nuevas posteriores, pero un backfill concurrente puede aparecer
en la siguiente actualización. Esto NO acredita snapshot transaccional ni
capacidad de producción para años de datos a 15s. Medir carga representativa
antes del despliegue; si hace falta agregación/paginación de presentación
server-side, usar la API existente, no otro almacén/arquitectura en Desktop.

Verificación sintética: `tests/test_api_history.py`, regresiones existentes de
Historial/PDF/API y guarda de inclusión en ambos jobs Linux. No sustituye
aceptación real del servidor, Jetson, cámara o autonomía offline DEC-088.
