# Desktop B — Automatizaciones, ejecuciones y Reglas: auditoría contractual

2026-10-20. Desktop #27/Fase31 OPEN. Web auditado en874339c, Desktop sobre
a58ef69; lector posterior7e309aa publicado conf300aeb y writer d36da49 publicado
conc558d5d. Controller76539fb publicado con053f828; vista/editor f6fa780 publicado
con26529ea. Seguimiento publicado Web2256351/Desktop5135638 amplía contrato de
lectura aditivamente en el mismo backend; sin cambio Main, esquema, scheduler
o hardware. Sucesor88a370c publicado con4d38cd9 conecta el modal a esa proyección.
Seguimiento2026-10-21:3f86568 publicado cona2c05eb añade duplicar pausada/eliminar
versionado. Auditoría humana Smart Rules aceptada por el usuario2026-10-21;
Web0fda12f local implementa el contrato pausado descrito abajo, sin habilitación física.

## Resultado y diferencias que sí impiden un wiring correcto

| Frontera | Contrato real | Consecuencia mínima para Desktop |
|---|---|---|
| Automatizaciones humanas | GET/POST `automations`, GET/PATCH/DELETE `automations/{rule_uuid}`, scopes `automation:read/write`, sitio y administrador para WRITE. | Consumir la API existente, sin actor/ID Core ni otro login. Crear siempre pausada. |
| Concurrencia | POST exige otra `Idempotency-Key`; UUID conserva intención. GET/PATCH devuelven ETag entero fuerte; PATCH/DELETE exigen `If-Match: "<version>"`, obsoleto412. | Conservar versión de la definición leída. No sobrescribir ni reintentar una mutación tras412/timeout. APIClient ya distingue412 como version_conflict en d36da49 publicado. No hace falta otro sistema de versiones. |
| Definiciones | API anida `action` y `schedule`; Desktop actual consume filas planas/datetime e IDs Core. Acciones set_state/run_for/nutrient_dose y horarios once/daily/weekdays. | Adaptación explícita por claves/UUID y unidades. No pasar DTO directamente a AutomationService Core, ni convertir dosis ml a duración. |
| Próxima ejecución | Repositorio API crea/actualiza `next_run_at=null`, incluso al habilitar. Desktop Core actual calcula cursor al habilitar. | `is_enabled=true` no demuestra un horario ejecutable. Lector conserva null, no inventa próxima ejecución en UI ni activa otro scheduler. |
| Listado | Páginas `limit`1..100/cursor firmado, descendentes por created_at/UUID; no total agregado ni snapshot fijo entre páginas. | f6fa780 publicado drena cursores en worker antes de render; duplicados/error tardío no dan lista parcial. Captions consultadas, no total global atómico. Coste/memoria O(N), sin cache/spool/pager UI ni agregado backend nuevo. |
| Ejecuciones | Web2256351 publicado añade rule_uuid y projection=history al GET existente, con acción de la ejecución; default lean anterior intacto. No nombre/versión histórica almacenados. | Consumidor5135638 y modal88a370c publicados, global/por UUID, últimas200 explícitas, sin reconstruir acciones/nombres ni filtrar una página global. |
| Reglas inteligentes humanas | Ausente en el corte original; Web0fda12f local añade5 operaciones humanas sobre Core v7/OpenAPI, separadas de sync/smart-rules. | Consumir ese contrato con sesión humana; no usar feed/credencial Edge. Crear pausada y mutar solo pausadas/versionadas, todavía sin consumidor Desktop. |
| Ejecución autónoma | DEC-035/036 ya sitúan dominio headless en Edge; composición actual tiene SmartRuleRunner/feed, no runner/feed de calendarios. Web tampoco instala un scheduler de horarios en routes/console.php. | Sin feed versionado de horarios, dedupe de ocurrencias, equivalencia/rollback no hay prueba de autonomía programada. Mantener esa deuda/gate; no duplicar engine en cliente ni prometer operación física. |

La API humana actual utiliza Core central ligado a un sitio, no un Core
multi-tenant general. No inferir infraestructura SaaS ya desplegada. Read success,
`dispatched`, `command_uuid` y `is_enabled` no son ACK físico ni autonomía demostrada.

## Fuentes revisadas

- Web `routes/api.php`, `AutomationController`, requests Create/PatchAutomation,
  `Repositories/Core/AutomationRepository`, `SmartRuleFeedRepository`,
  `docs/api/openapi.json`, `API_V1_DESIGN.md`, `WB_004_IMPLEMENTATION.md`.
- Desktop `automation_view.py`, `rule_history.py`, `smart_rule_view.py`, servicios
  Automation/SmartRule, repositorio SmartRule, ScheduleCalculator y APIClient.
- Edge `ports/central_api.py`, `composition.py`, `runtime.py`, README.
- DEC-035/036/082/086 y DESKTOP_CONTROL_TRANSPORT_PROPOSAL.md. No se cambian
  autoridad OFF/logout, scheduler/offline ni calibración por inferencia.

## Lecturas implementadas:7e309aa publicado conf300aeb

`services/api_automations.py` prepara solo tres lecturas humanas existentes:
rules, rule(UUID), executions. Misma APIHumanSession/cliente/config/sitio y
`automation:read` revalidados. Generación obligatoria antes de worker, guardas
antes/después de I/O. No Qt/DB/fallback, cálculo de horarios, mutaciones, loop
de paginación, polling/cache o wiring Main/vistas.

DTO frozen anidados, estados/versión/fechas UTC/IANA/días ISO y segundos/ml
preservados. No IDs Core. Validación discriminada de acción/horario, dosis
decimal(10,3), bool no es entero, duplicados/página inválida/repetición de cursor
fallan sin lista parcial. Página incluye has_more/next_cursor, no se declara
snapshot completo. Ejecución `dispatched` se conserva sin ACK; diagnóstico libre
validado pero no retenido. No se expone un filtro que el servidor no admite.

25 nuevas +1 guarda CI ambos jobs/paths.345 focalizadas PASS Windows8.520s y
Linux8.305s sin skips locales, compile3/pip check/diff PASS. Linux efímero sin
red/workspace readonly, HTTPS sintético con transporte/sesión reales.6 tests
Laravel AutomationApiTest/33 aserciones PASS1.86s, SQLite en memoria con entorno
testing sanitizado. No aceptación contra servidor/Jetson ni prueba de ejecución
real. El test OpenAPI se omite explícitamente en checkout Desktop sin repo Web.

## Definiciones create/update: d36da49 publicado conc558d5d

Mismo APIAutomations/APIHumanSession/cliente/sitio, `automation:write` con
admin/scopes revalidados. POST201 genera rule_uuid e Idempotency-Key distintos;
exige respuesta pausada/version1. PATCH200 conserva UUID, exige If-Match fuerte
de la versión leída y valida version+1. Admite solo nombre/acción/horario, no
is_enabled/delete. Transporte distingue412; no nueva API/backend/contrato.

Valida/desliga input JSON antes de auth/I/O, mantiene segundos/ml/IANA/UTC y
compara el instante once con normalización de formato, no cálculo de ocurrencia.
Una escritura y GET automático por mismo UUID, sin retry. registered identifica
la respuesta validada; current puede diferir por otra edición concurrente.
GET coincidente no transforma timeout en escritura confirmada. Resultado
not_sent/confirmed/rejected/unconfirmed es registro de definición API, nunca
ACK físico. Cambio de sesión/config descarta payload de cuenta, no finge rollback.
No habilitación/borrado, controller/vistas/Main, DB/Core, cache/spool o scheduler.

24 nuevas +1 guarda CI ambos jobs/paths,410 focalizadas PASS Windows6.670s y
Linux8.752s sin skips locales; compile4/pip check/diff PASS.6 Laravel
AutomationApiTest/33 aserciones PASS2.25s SQLite memoria. HTTPS sintético con
sesión/transporte reales, contenedor Linux sin red/readonly; no prueba de
integración contra servidor desplegado. Un OpenAPI adicional se omite cuando
Web sibling no está presente. Push autorizado cumplido; propia CI39495437655
sobre c558d5d FAILURE ambos intento1 por cuota uploader: UI/API1670 amd64/1625
ARM64 PASS (7 skips OpenAPI/job), scripts27 amd64 PASS, media27 ARM64 PASS.
Build/runtime/lifecycle/renders ejecutados PASS; media amd64 y subida posterior
de paquete SKIPPED tras uploader. No CI verde ni nuevos borrados/reruns; log
sigue indicando recálculo6–12h sin garantizar saldo suficiente después.

## Controller de definiciones:76539fb publicado con053f828

APIAutomationController reutiliza patrón BackgroundCall/owner aplicación de
APIControlController, sin crear otro framework. Un slot create/update, busy
hasta respuesta/GET/entrega Qt; JSON desligado antes de encolar y generación
capturada antes de worker. Red no usa QWidget. Desprender formulario no cancela
WRITE/GET ni login; cierre de admisión no equivale a logout/OFF o abortar una
operación admitida. Root futuro debe invalidar sesión/esperar busy. Guardas de
sesión/config/UUID y después de señales reentrantes evitan resultado/admisión
de otra cuenta. Textos distinguen registro de definición y ejecución,412 y
resultado incierto sin retry/overwrite. No wiring vistas/Main ni scheduler.
19 nuevas+guarda CI ambos jobs/paths,430 focalizadas Windows7.395s/Linux8.267s
PASS sin skips, compile3/pip check/diff PASS. Qt offscreen/HTTPS sintético/Linux
sin red/readonly, no servidor/DB/hardware reales. Push autorizado cumplido;
propia CI39500819490 FAILURE ambos intento1 por cuota uploader:1689/1644 UI/API
PASS (7 skips OpenAPI/job), scripts28 amd64/media27 ARM64 PASS; media amd64
SKIPPED tras uploader. No CI verde ni nuevos borrados/reruns.

## Vista/editor opcionales:f6fa780 publicado con26529ea

Source y controller de la misma APIHumanSession se inyectan explícitamente,
no hay Core/DB/actor en rama API. Source drena cursores completos y catálogos
antes de presentar; no instantánea DB consistente ni memoria acotada/SLA,
O(N) como listado actual. Dup/cursor repetido/continuación vacía/error tardío
fallan sin datos parciales. No nuevo cache/spool/pager UI ni timer. Vista/editor/
catálogo modal/timer15s existentes reutilizados, roles/session revalidados y
desprender UI no cancela operación/login de proceso. Create pausada; PATCH
solo diferencias de formulario/If-Match conserva horarios subsegundo no tocados.
ml3 decimales, segundos/IANA/UTC, asociación nutriente/bomba activa/única.
READ/render fallidos se recuperan automáticamente;412/timeout no disparan WRITE.
Acciones API aún no portadas (activar/eliminar/duplicar/historial) bloqueadas,
también si se invoca método directamente; Main Core intacto, no Edge/scheduler.
19 nuevas+guarda CI,654 focalizadas Windows22.172s/Linux30.220s PASS sin skips;
96 finales Windows4.532s/Linux7.388s y19 posteriores Windows0.910s/Linux0.898s
PASS. compile5/pip check/diff PASS. Fallos iniciales de wiring/MRO/recursión READ
al perder sesión corregidos y cubiertos; no resultado verde atribuido a esos
intentos fallidos. HTTPS sintético/Qt offscreen/Linux sin red/readonly, no
aceptación visual manual/backend desplegado. Push autorizado cumplido; propia
CI39509710857 FAILURE ambos intento1 por cuota uploader:1708/1663 UI/API PASS
(7 skips OpenAPI/job), scripts29 amd64/media27 ARM64 PASS; media amd64 SKIPPED
tras uploader. No CI verde ni nuevos borrados/reruns.

## Historial de acción: Web2256351 y Desktop5135638 publicados conbf3ab65

Core ya conserva actuator_id/nutrient_id/action_key/target_state/duration_seconds/
amount_ml por ejecución; no se añade esquema/backfill. Web filtra por rule_uuid
antes de LIMIT, incluso soft-deleted, y solo con projection=history devuelve
action desde e, no r. Las keys proceden del catálogo referido por la ejecución,
sin excluir inactivos ni recuperar nombres actuales. No hay nombre/versión de
regla históricos: el modal futuro debe identificar UUID, no prometerlos.

Default lean y cursores globales previos intactos; projection opt-in evita
romper consumidores estrictos Desktop/Mobile. Cursores nuevos ligados al
recurso/sitio Core/regla/proyección, cambiar consulta requiere reinicio. Regla
conocida sin filas200 vacío, desconocida404. Lectura humana automation:read,
sitio/rol existentes; sin side effects, engine, ACK o credencial Edge.

APIAutomations.history comparte APIHumanSession y validadores tipados; una
página explícita por llamada, generación obligatoria, filtro/duplicados/límites/
cursor comprobados. DTO frozen con acción de ocurrencia, segundos/ml/OFF=0
preservados; diagnóstico libre no retenido. Sin consulta de definición actual,
fallback DB, cache/spool/paginador ni wiring modal/Main por este bloque.

13 nuevas+guarda CI ambos jobs/paths;406 focalizadas PASS Windows7.850s y
Linux9.209s sin skips locales. Linux efímero sin red/readonly, Qt/HTTPS sintéticos,
sin servidor real.11 AutomationApiTest/87 aserciones y262 Laravel/2736 aserciones
memoria PASS10.73s; compile3/PHP-l/JSON/pip check/diff PASS. OpenAPI adicional
omitido explícitamente sin Web sibling. Push autorizado cumplido; CI Web
39512254928 backend SUCCESS262/2736, frontend FAILURE npm audit2 high. Propia
CI Desktop39512267271 FAILURE ambos intento1 cuota uploader:1721/1676 UI/API
PASS (8 skips/job), scripts30 amd64/media27 ARM64 PASS; media amd64 SKIPPED.
No CI verde integral ni nuevos borrados/reruns.

## Modal histórico:88a370c publicado con4d38cd9

Reutiliza RuleExecutionHistoryDialog/BackgroundCall/guardas y timer15s de la
página, sin timer/pager/cache nuevo. APIAutomationSource.history reúne hasta
200 últimas ejecuciones, misma ventana anterior Core declarada en aviso, no
total/snapshot global atómico. Filtro en servidor; no consulta reglas/catálogos
actuales para reconstruir acción/nombre. Tabla read-only identifica regla por
UUID y acción guardada, conserva segundos/ml/OFF=0 y despachado != ACK.
Lectura también operator/sin writer. Main todavía Core, no nuevo scheduler.

Timer actual refresca modal abierto/reintenta READ/render, no WRITE; datos
iguales conservan tabla/scroll. Una consulta en vuelo por slot, cierre/reapertura
espera operación anterior y descarta su entrega; cambio de sesión invalida
modal/payload sin cerrar login por ocultarlo. No errores como vacío ni datos
parciales al fallar página posterior. Botones/callbacks no portados siguen
bloqueados (activar/duplicar/eliminar).

12 nuevas (10 Qt/2 source) en módulos ya cubiertos por ambos jobs/paths;
480 focalizadas Windows14.619s/Linux18.815s sin skips,62 finales/compile6/
pip check/diff PASS. HTTPS/Qt sintéticos; Core historial/modales/lectores
incluidos. Reopen fixture corregida para capturar respuesta antes del bloqueo,
no adjudicar a un callback antiguo datos del request siguiente. Render Linux
default960×520 inspeccionado (.hydrobox-review-20261020/api-history-linux.png,
fuera de Git). Captura Windows offscreen salió sin glifos; no se usa como
evidencia visual ni demuestra un fallo nativo de la aplicación; causa no
determinada aquí. No acceptance manual/servidor/Jetson/hardware. Push cumplido;
propia CI39569554043 FAILURE ambos intento1 cuota uploader:1733/1688 UI/API PASS
(8 skips/job), scripts30 amd64/media27 ARM64 PASS; media amd64 SKIPPED. No verde.

Webbc289da publicado corrige bloqueo npm audit con solo Vite7.3.7 y
follow-redirects1.16.1; mismas majors/rangos, sin cambio assets/backend. audit0,
build/20 Node PASS locales; propia CI39569533585 SUCCESS ambos intento1,
262 Laravel/2736 aserciones,20 Node/ambos audits/build PASS. No rebajar audit.
Ver Web/docs/FRONTEND_TAILWIND4_IMPLEMENTATION.md.

## Duplicación y eliminación:3f86568 publicado cona2c05eb (2026-10-21)

Duplica la definición API seleccionada/consultada, no garantiza copiar cambios
posteriores de otro cliente. Reutiliza POST/create/controller con UUID e
idempotencia nuevos, nombre total<=100 incluido« (copia)», acción/horario/segundos/ml/
subsegundos conservados, siempre pausada. Nunca PATCH al original ni catálogo
actual que cambie silenciosamente la asociación de bomba de esa copia; servidor
valida admisibilidad. No endpoint/backend/versión de esquema nuevos.

DELETE existente con If-Match de versión mostrada y confirmación actual; Core
ya elimina lógicamente, pausa/limpia next_run_at y conserva ejecuciones.
APIAutomations/APIAutomationController comparten slot/sesión y resultado previo,
sin otro framework. Solo204 vacío valida eliminación;412 rechazado, timeout
incierto sin retry. GET automático no eleva un404/403 enmascarado a confirmación,
ni una lista vacía después del timeout. UI se refresca automáticamente, cambio
de sesión invalida confirmación/entrega y desprender UI no cancela lo admitido.
Eliminar definición no demuestra cancelar acciones despachadas ni ACK físico.

16 nuevas:6 consumidor/4 controller/6 UI, módulos ya en ambos jobs y paths.
496 focalizadas Windows13.919s/Linux27.955s sin skips,88 finales focales en su
corte y compile7/pip check/diff PASS. HTTPS/Qt sintéticos/Linux sin red/readonly;
contrato OpenAPI DELETE existente contrastado, Core UI regresiones incluidas.
Fixture ajustada para devolver204 vacío tras invalidar sesión (invalidate retorna
ticket, no una respuesta HTTP). Sin pruebas servidor/hardware ni cambios
Web/Mobile/DB/Edge. Push autorizado cumplido; propia CI39631658185 sobrea2c05eb
FAILURE ambos intento1 por cuota uploader. Suites UI/API1749/1704 enumeradas,
8 OpenAPI omitidas/job por checkout standalone:1741/1696 ejecutadas PASS;
scripts30 amd64/media27 ARM64 PASS, casos nuevos ejecutados en ambos. Build,
runtime/lifecycle/renders ejecutados PASS; media amd64 y subida de paquete
posterior SKIPPED tras uploader. No CI integral verde ni nuevos borrados/reruns.
Activar sigue bloqueado. Warning Node20 del uploader no causó el fallo de cuota;
su mantenimiento queda en CI-01, no autoriza cambiar actions ni ocultar el gate.

## CI del bloque publicado anterior y almacenamiento: bloqueo externo

Push autorizado73a23fc/a58ef69 cumplido, remoto exacto
a58ef694d8417701e55cebd07563ddf799218f32. Run39490648627 intento1 FAILURE
amd64 y ARM64 **por cuota del uploader**, no por fallo de las suites principales:

- UI/API1621 amd64 y1576 ARM64 PASS,5 skips OpenAPI por checkout standalone;
  26 APIControlViewTests por job confirmadas, scripts25 amd64 PASS.
- Build/runtime/lifecycle/renders ejecutados PASS. Media27 ARM64 PASS.
  Prueba opcional media amd64 y subida de paquete posterior SKIPPED porque
  el uploader anterior falló. No atribuirles resultado verde ni borrar el run.
- Mensaje exacto: `Artifact storage quota has been hit`. El log indica
  recálculo cada6–12h; no garantiza disponibilidad inmediata tras limpieza.

Inventario inicial:189 artifacts,8154530311 bytes (~8.15GB). No rerun ciego,
cambio de plan/cuenta ni `continue-on-error` aplicado. No reducir cobertura ni
desactivar uploader para obtener una CI aparentemente verde.

**Limpieza autorizada y cumplida2026-10-20:** únicamente95 artifacts
binarios con nombres `hydrobox-desktop-amd64-deb` / `hydrobox-desktop-arm64-deb`
de rama feature/db-v2, excluyendo todos los de los tres últimos runs verdes
39397734807,39396289732,39394992650. Candidatos6724048363 bytes (~6.72GB).
Se revalidó igualdad exacta de candidatos antes del DELETE y de IDs restantes
después:95 eliminados/6724048363 bytes,94 intactos/1430481948 bytes. Conservados
sus seis paquetes, todas las84 matrices/capturas y las4 evidencias ecosistema.
Código, commits, runs y logs intactos. Los binarios eliminados ya no se descargan
de GitHub ni tienen recuperación garantizada; recompilar desde un commit no
garantiza recuperar bytes idénticos. No repetir ni ampliar ese borrado.

Push autorizado7e309aa/f300aeb cumplido, remoto exacto
f300aeb0b9f00b887ccc9c65fce1227b3826f605. Propia CI39493320734 intento1
FAILURE ambos también por cuota todavía rechazada tras limpieza: UI/API1646 amd64/1601 ARM64
PASS con6 skips OpenAPI/job; scripts26 amd64 PASS; media27 ARM64 PASS. Build,
runtime/lifecycle/renders ejecutados PASS; media amd64 y subida posterior de
paquete SKIPPED tras uploader fallido. No atribuir verde a pasos omitidos ni al
conjunto. El recálculo6–12h lo informa GitHub; la limpieza no lo hace inmediato.
No se ha comprobado saldo disponible tras recálculo ni se garantiza que baste.
No repetir run hasta tener motivo para esperar que cuota permita uploads.

## Orden siguiente, sin arquitectura nueva

1. Limpieza y push de lector ya cumplidos. Conservar ambos runs fallidos como
   evidencia; cuando cuota permita, verificar CI completa de candidata posterior
   o rerun, incluidos media amd64 y artifacts omitidos. No hace falta repetir
   además a58ef69 si la candidata posterior cubre todo. No afirmar verde todavía.
2. Push f6fa780/26529ea cumplido; CI39509710857 bloqueada por cuota también.
   Push Web2256351/Desktop5135638/bf3ab65 cumplido, runs propios arriba.
   Push Webbc289da/Desktop88a370c/4d38cd9 cumplido; runs propios arriba.
   Push Desktop3f86568/a2c05eb cumplido por autorización; propia CI39631658185
   sobrea2c05eb FAILURE ambos por cuota uploader; detalle/omisiones arriba.
   No prometer resolver cuota ni borrar/repetir runs ciegamente.
3. Listado/crear/editar/historial/duplicar/eliminar opcionales conectados, estos
   últimos publicados/probados; activar calendarios sigue pendiente/gated. No Main.
4. Alcance humano pausado aceptado y extensión Web0fda12f local implementada.
   Publicar con autorización/verificar CI propia y preparar consumidor Desktop.
   Wiring UI conserva refresco automático y no presenta páginas parciales
   como totales ni errores como ausencia. No registrar esto como implementado.
5. Completar ports/cuentas/root/cámara; sincronización/runner de horarios y
   autoridad OFF/offline siguen con sus gates y evidencia separada antes de
   habilitar control productivo. #27/Fase31 no se cierra con este lector.

## Smart Rules humanas: auditoría y contrato mínimo ACEPTADO,2026-10-21

Fuentes contrastadas: Webbc289da (`routes/api.php`, OpenAPI,
`RequireApiV1Access`, `HumanTokenService`, `RequireConfiguredCoreSite`,
`ApiV1Idempotency`, `SmartRuleFeedRepository`, `SyncApiTest`); Desktopa2c05eb
(`SmartRuleService`, `SmartRuleRepository`, DDL30/migration007 y DEC-075/076);
Edge `SmartRuleFeedCoordinator`, `SmartRuleRunner` y composición. Sin cambios
de runtime, DB, contrato ejecutable, Main o hardware en este corte documental.

Hallazgos que determinan el alcance:

- Core v7 YA conserva `smart_rules`, UUID/version, claves mediante catálogos,
  nombre, parámetros de umbral y baja lógica. No hace falta otra tabla/modelo
  de dominio, migración ni lenguaje de reglas. La API Web aún no tiene CRUD
  humano para esa tabla. Calendarios y umbrales son recursos distintos.
- El feed Edge solo entrega activas/no eliminadas, omite nombre y está ligado
  a dispositivo/sitio, revisión y cursor propios. No sirve como listado humano.
  Edge instala la instantánea completa y evalúa reglas activas; un PATCH de
  una activa, incluso sin tocar `is_enabled`, puede cambiar comportamiento
  físico. Una baja no garantiza OFF inmediato ni cancela órdenes despachadas.
- Reutilizar auth humana, membresía/sitio, throttles y scopes existentes
  `automation:read`/`automation:write`: operador lee, solo admin escribe.
  No scopes/token/login nuevos ni identidad Edge para Desktop. El backend
  sigue ligado a UN Core/sitio configurado; esto no implementa multi-tenancy.
- `created_by_user_id` referencia usuarios Core, no cuentas API. Mantener null
  como Automation actual, nunca copiar IDs/API UUID allí. La idempotencia sí
  conserva principal y sitio con su mecanismo existente; no afirmar auditoría
  nueva del autor de cada regla.

Alcance propuesto eneca5d69 y después aceptado explícitamente por el usuario:

| Operación humana nueva en `/api/v1/sites/{site_key}` | Precondición / resultado |
|---|---|
| GET `smart-rules` | `automation:read`; activas y pausadas no eliminadas, páginas1..100/cursor ligado a recurso/sitio;200. Sin snapshot global prometido ni consulta al feed. |
| GET `smart-rules/{rule_uuid}` | Mismo permiso;200 y ETag entero fuerte, desconocida/eliminada404. |
| POST `smart-rules` | Admin+`automation:write`, UUID propio e Idempotency-Key UUID;201, versión1, SIEMPRE pausada. |
| PATCH `smart-rules/{rule_uuid}` | Admin+scope, If-Match fuerte y regla PAUSADA;200/version+1. Validar definición combinada bajo lock, no actualizar otra versión. |
| DELETE `smart-rules/{rule_uuid}` | Admin+scope, If-Match fuerte y regla PAUSADA;204 vacío, deleted_at/version+1, conservar evidencia existente. |

No aceptar `is_enabled` en POST/PATCH, ni endpoint enable/pause en este tramo.
PATCH/DELETE de activa:409 `smart_rule.active_mutation_blocked`, sin cambios.
Comprobar existencia y versión bajo lock ANTES de esa guarda:404 si falta,
412 `resource.version_conflict` si obsoleta. Precondición ausente/malformada422,
como Automation. La limitación no modifica ni deshabilita reglas existentes:
se muestran en lectura y siguen con la autoridad vigente. Cualquier operación
sobre activas queda pendiente, no se sustituye silenciosamente por una pausa.

Payload humano plano, separado de `SmartRuleDefinition` del feed:
`rule_uuid`, `name`, `sensor_key`, `direction`, `threshold`, `hysteresis`,
`debounce_seconds`, `cooldown_seconds`, `freshness_seconds`, `priority`,
`actuator_key`, `active_state`, `inactive_state`. PATCH parcial sin UUID;
rechazar claves desconocidas/IDs/actuator_type/procedencia/versión en body.
Respuesta añade `version`, `actuator_type` derivado del catálogo, `is_enabled`,
`deleted_at`, `created_at`, `updated_at`; nunca IDs numéricos. Definir schemas
humanos NUEVOS, no ampliar el schema Edge `const:true` ni el manifest Mobile.

Validación del mismo dominio DEC-075: nombre trim1..100; sensor/actuador activos
al crear/editar; solo water_pump/light/fan; above/below; estados enteros0/1
distintos; debounce0..3600/cooldown0..86400/freshness1..3600/prioridad0..100.
Umbral finito ±99999999.9999, hysteresis0..99999999.9999. Propuesta decimal
humana exacta: strings decimales con hasta4 lugares, normalizados a4 en READ;
sin float/NaN/INF ni redondeo silencioso. No cambia los números del feed Edge
ni el redondeo histórico del servicio Core. Campos requeridos explícitos al
crear, sin introducir defaults divergentes. GET no exige catálogos activos:
debe poder mostrar una regla antigua aunque su sensor/actuador esté inactivo.

Reutilizar `ApiV1Idempotency` con operación propia `smart-rules.create` y
payload validado/normalizado. Misma key+intención reproduce respuesta original;
otra intención409. UUID ya existente, incluso eliminado,409: no resucitar ni
adoptar una regla previa usando otra key. La respuesta reproducida NO acredita
estado actual: cliente reconcilia por GET. Versionado/soft-delete transaccionales
y UUID único existentes, sin segunda escritura Core desde el cliente.

Pruebas mínimas para implementar, no confundir con evidencia ya ejecutada:
auth/rol/scope/sitio/principal Edge rechazado; create pausado; replay/conflictos
de key/UUID/tombstone; lectura de ambas clases; PATCH parcial/ETag412 y baja204;
activa409 sin mutación; enteros/decimales/bordes/catálogos/inmutables inválidos;
paginación y cursor de otro recurso/sitio rechazado; ninguna escritura en
commands/outbox/estado físico. Comparar feed/revisión activos antes/después de
CRUD pausado y pasar regresión Sync/OpenAPI/manifest Mobile sin modificarlos.
SQLite en memoria verifica HTTP; locks/CHECK/precisión se verifican además en
MariaDB10.6 efímera sobre Core v7, nunca en DB persistente. Desktop consumirá
después la misma sesión/worker/timer existentes; sin retry WRITE ni Actualizar
obligatorio, sin cache/spool/otro scheduler. No inventar historial de Smart
Rules a partir de `automation_executions`, que pertenece a calendarios.

Evidencia ejecutada sobre código EXISTENTE durante la auditoría:
49 pruebas Desktop servicio/vistas/responsiveness PASS Windows2.314s/Linux2.238s;
28 Laravel Automation/Sync/contrato Sync PASS225 aserciones3.23s con SQLite
memoria y entorno testing sanitizado;8 Edge feed/runner PASS Linux0.086s,
simulación/SQLite temporal, contenedor sin red/workspace readonly.
No son tests de endpoints humanos todavía inexistentes ni HIL. Intentos
iniciales:2 tests Repository no pudieron conectar sin fixture DB y NO se cuentan
como PASS ni se ejecutó su CRUD; PHP fue bloqueado por sandbox y pasó con
permiso nativo; suite Edge Windows se interrumpió sin resultado, sustituida por
la comprobación Linux, sin atribuirle aceptación Windows. No se modificó DB
persistente. Evidencia histórica de auditoría, no de los endpoints posteriores.

## Implementación Web0fda12f publicada,2026-10-21

Cinco rutas humanas nuevas en backend existente; misma autenticación/scopes/
sitio e idempotencia. SmartRuleRepository PHP usa la tabla canónica v7, no otro
modelo persistido ni migración. DTO público sin IDs/created_by_user_id; actor
Core null como Automation. POST201 pausado y version1; PATCH parcial combinado
bajo lock/DELETE204 lógico de pausadas con If-Match.404/412/activa409 se resuelven
en ese orden; versión UINT32 agotada409, no overflow. No enable/pause/hardware.
Decimales strings exactos12,4, rangos/JSON integer estrictos, claves/catálogos
activos para escribir; lectura conserva catálogos inactivos. UUID existente/
tombstone409 sin resurrección; replay de key reproduce respuesta histórica.
Páginas UUID ascendente/índice único existente, cursor firmado scoped; no total
ni snapshot global. Ningún nuevo cache/worker/scheduler ni feed Edge modificado.

34 nuevas HTTP+1 contractual incluidas en la suite de CI normal. Suite local
completa297 Laravel/2965 aserciones PASS15.02s SQLite memoria/sanitizado;
48 finales PASS1232 aserciones2.36s. Tres adicionales MariaDB10.6.23/Core v7
reales PASS25 aserciones1.80s: precisión/CHECK/soft-delete/estado físico intacto y
writer concurrente realmente observado en INNODB_LOCK_WAITS, después412.
Helper reproducible Web/scripts/verify-smart-rule-core.ps1 instala DDL/seeds
canónicos en contenedor RAM propio/loopback aleatorio y guard UUID antes de
mutar; retiro validado por label/nombre. Estas3 requieren sibling Desktop y no
corren en CI Web standalone por defecto: no atribuirles CI futura automáticamente.
El primer fixture de rol operator falló por usar ese nombre en users.role;
corregido a usuario (rol público operator), sin alterar auth ni enum.
PHP-l8/Pint/diff PASS; comparación de TODAS las rutas/schemas OpenAPI previas
byte-shape igual, manifest Mobile intacto. No dependencias/assets/UI/código Edge
ni DB persistente cambiados. Publicación autorizada cumplida Web0fda12f y
Desktopb6d3083/99eb7e7. Propia CI Web39658334073 SUCCESS backend/frontend
intento1:297 Laravel/2965 aserciones5.09s,20 Node, audits/build PASS. Las3 Core
adicionales anteriores NO se atribuyen a esa CI. Desktop docs-only sin run nuevo.
#27/Fase31 y B siguen abiertos; esto no es integración Main ni aceptación física.

## Consumidor Desktop b8ffcbf publicado,2026-10-21

APISmartRules llama al contrato humano publicado usando la MISMA
APIHumanSession/cliente/config y revalidación de rol/sitio/scopes existentes.
Lecturas: una página explícita con cursor opaco o una definición por UUID;
DTO frozen conserva Decimal exacto, enteros/cero y updated_at nullable.
Create siempre pausada/201/version1 con UUID e Idempotency-Key propios;
PATCH parcial/If-Match/version+1 y DELETE204 vacío. No enable/pause, scheduler,
credencial Edge ni ID/DB Core. La API sigue rechazando activas409 y stale412.

Validar/desligar entrada plana antes de auth/I/O, sin floats ni redondeo para
DECIMAL(12,4). Un WRITE y GET posterior separado: registered != current, GET
coincidente no confirma respuesta perdida,403/404 no prueba borrado, ningún
retry de WRITE. Cambio de sesión/config descarta payload previo, sin inventar
rollback de una respuesta válida. No fuente/controller/UI/Main nuevos aún.

32 nuevas +una guarda de inclusión en ambos jobs/paths de Linux. Suite final
387 Windows3.153s/Linux2.403s PASS sin skips; incluye sesión/login/catálogos/
monitoreo/control/Automation y controllers existentes. Linux sin red, código
readonly y /tmp efímero, sin DB/hardware. Compile3/pip check/diff PASS.
Contraste OpenAPI humano con sibling Web incluido; standalone omitirá solo ese
caso, como los demás consumidores. Un primer fixture HTTP envolvía dos veces
data/meta y falló antes de login; corregido a CatalogResponse(data), sin cambiar
runtime ni auth para acomodar la prueba. No prueba física, UI integrada ni CI
remota de ese corte local. Publicación b8ffcbf/7f58485 posteriormente autorizada
y cumplida. Propia CI39664964900 sobre7f58485 FAILURE ambos intento1 por cuota
uploader: UI/API1781/1736 enumeradas,9 OpenAPI omitidas/job,1772/1727 ejecutadas
PASS; las32 del consumidor son31 ejecutadas+1 omitida/job. Scripts31 amd64 y27
media ARM64 PASS; build/runtime/lifecycle/renders ejecutados PASS, media amd64
y upload posterior SKIPPED. No CI integral verde, rerun ni nuevo borrado.

## Controller/fuente Desktop6e685ea publicado,2026-10-21

APISmartRuleController hereda el lifecycle de APIAutomationController mediante
hooks acotados de servicio/validación/resultado/mensaje; default Automation
conserva sus mensajes/operaciones. No se copia su executor ni se introduce otro
login/persistencia/scheduler. Un BackgroundCall por controller, parent app;
busy hasta WRITE+GET+entrega Qt, inputs planos desligados antes de encolar,
guardas de contexto y señales reentrantes. Detach/hide no aborta lo iniciado
ni logout; close_admission no sustituye barrera root ni OFF. Mensajes Smart
Rules distinguen conflicto/pausa/persistencia de ejecución física, sin diagnósticos
privados. No enable/pause humano.

APISmartRuleSource usa esa misma sesión para listado completo por cursores y
dos catálogos del editor. Regla activa/destino inactivo sigue visible; editor
ofrece sensores activos y water_pump/light/fan activos, nunca dosis. Duplicado,
cursor repetido o error tardío no devuelve lista parcial; lectura posterior
puede recuperar sin reset manual. Datos frozen/Decimal/UUID/versión. Coste y
memoria O(N), lecturas NO snapshot global atómico, sin recorte100/200 ni
cache/spool/nuevo timer. No inventar historial Smart desde calendarios.

19 controller+13 source+guarda CI;455 focalizadas Windows6.370s/Linux7.099s
PASS sin skips, incluyendo vistas/controller Automation originales. Linux
efímero sin red/DB/hardware, código readonly. Compile6/pip check/diff PASS.
Ambos módulos añadidos a paths y suites de ambos jobs. Esa CI futura todavía
NO había ejecutado6e685ea. Publicación autorizada6e685ea/3e9efe6 cumplida después;
propia CI39689732207 FAILURE ambos intento1 SOLO cuota artifacts:1813/1768 UI/API
enumeradas,9 omitidas/job (1804/1759 ejecutadas PASS),19 controller+13 source
por job. Scripts32 amd64/media27 ARM64 PASS; media amd64/upload posterior
SKIPPED. No CI verde integral, nuevos borrados ni reruns.

## Lista/editor API opcionales Desktope7c90a5 publicado con4ad81db,2026-10-21

SmartRuleView acepta source/controller de la MISMA sesión, sin construir Core
ni pedir actor local en esa ruta; Main aún no los inyecta. Reutiliza lifecycle
API de Automation con hooks mínimos de mapping/título y su timer15s/workers;
sin historial Smart inventado, cache/spool ni Actualizar obligatorio. Ocultar/
logout/editor obsoleto descarta presentación, no aborta WRITE de proceso.
Operador/sin writer es lectura. Activas visibles pero edit/delete/toggle
bloqueados en botones Y métodos; no habilitación implícita. Crear pausada,
editar solo PATCH cambiado/versionado y DELETE con confirmación; READ automático
no reclasifica respuesta perdida ni reintenta WRITE.

Editor API usa texto decimal exacto hasta4 lugares y validación humana
existente, no QDoubleSpinBox2/float. Mantiene números originales al editar solo
nombre; sobreprecisión/exponentes/coma/fuera de rango se rechazan, sin recorte
a un prefijo válido. Campos Core originales intactos. Destino inactivo no se
sustituye silenciosamente; permanece visible por key cuando falta nombre.

17 nuevas+guarda CI.477 finales Windows6.137s/Linux5.889s PASS sin skips;
186 focalizadas UI/Core Windows10.373s PASS. Compile5/pip check/diff PASS. Linux
sin red/DB/hardware/código readonly. Capturas sintéticas Grafito en
workspace/.hydrobox-review-20261021, editor con espacio1080p simulado inspeccionado;
no acceptance nativa. Primer render Windows offscreen sin texto no cuenta como
QA aprobada; Linux verificado. Primer fixture de limpieza Qt duplicaba delete
de un hijo destruido, corregido en test sin modificar lifecycle productivo.
Una invocación inicial incluyó test_rule_reads inexistente; corregida al módulo
real test_rule_read_responsiveness, sin contar ese intento como suite verde.

Push autorizado cumplido. Propia CI39691397787 FAILURE ambos intento1 SOLO
cuota uploader:1821/1776 UI/API ejecutadas PASS+9 omitidas/job,17 nuevas vistas/job,
scripts33 amd64/media27 ARM64 PASS; media amd64/upload posterior SKIPPED.
Avisos/ACK auditados después, consumidor203c141/59a8ff6 publicado; propia
CI39696266972 cuota uploader. Panel/owner opcionales d6f677c/4d81286 publicados,710
Windows/Linux PASS sin skips; Main todavía Core. Ver DESKTOP_API_ALERTS_AUDIT.md.
No habilitar Main por estas integraciones opcionales.
Propia CI39697606288 cuota uploader. Auditoría posterior de cuentas y gate
funcional propuesto en DESKTOP_API_ACCOUNTS_AUDIT.md; aún sin API de cuentas.
#27/Fase31 OPEN; DEC-088/A13–A18 siguen obligatorios y pendientes.
