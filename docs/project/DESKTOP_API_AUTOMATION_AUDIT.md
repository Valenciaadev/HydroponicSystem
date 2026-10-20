# Desktop B — Automatizaciones, ejecuciones y Reglas: auditoría contractual

2026-10-20. Desktop #27/Fase31 OPEN. Web auditado en874339c, Desktop sobre
a58ef69; lector posterior7e309aa publicado conf300aeb y writer d36da49 publicado
conc558d5d. Controller76539fb publicado con053f828; vista/editor f6fa780 LOCAL.
No cambio de Main, backend, esquema,
contrato compartido, scheduler o hardware por este bloque.

## Resultado y diferencias que sí impiden un wiring correcto

| Frontera | Contrato real | Consecuencia mínima para Desktop |
|---|---|---|
| Automatizaciones humanas | GET/POST `automations`, GET/PATCH/DELETE `automations/{rule_uuid}`, scopes `automation:read/write`, sitio y administrador para WRITE. | Consumir la API existente, sin actor/ID Core ni otro login. Crear siempre pausada. |
| Concurrencia | POST exige otra `Idempotency-Key`; UUID conserva intención. GET/PATCH devuelven ETag entero fuerte; PATCH/DELETE exigen `If-Match: "<version>"`, obsoleto412. | Conservar versión de la definición leída. No sobrescribir ni reintentar una mutación tras412/timeout. APIClient ya distingue412 como version_conflict en d36da49 publicado. No hace falta otro sistema de versiones. |
| Definiciones | API anida `action` y `schedule`; Desktop actual consume filas planas/datetime e IDs Core. Acciones set_state/run_for/nutrient_dose y horarios once/daily/weekdays. | Adaptación explícita por claves/UUID y unidades. No pasar DTO directamente a AutomationService Core, ni convertir dosis ml a duración. |
| Próxima ejecución | Repositorio API crea/actualiza `next_run_at=null`, incluso al habilitar. Desktop Core actual calcula cursor al habilitar. | `is_enabled=true` no demuestra un horario ejecutable. Lector conserva null, no inventa próxima ejecución en UI ni activa otro scheduler. |
| Listado | Páginas `limit`1..100/cursor firmado, descendentes por created_at/UUID; no total agregado ni snapshot fijo entre páginas. | f6fa780 local drena cursores en worker antes de render; duplicados/error tardío no dan lista parcial. Captions consultadas, no total global atómico. Coste/memoria O(N), sin cache/spool/pager UI ni agregado backend nuevo. |
| Ejecuciones | GET global `automation-executions`, sin filtro `rule_uuid`; devuelve UUIDs, scheduled_for UTC, estado y command_uuid nullable, no nombre/snapshot de acción. | No filtrar solo una página y decir «no hay ejecuciones de esta regla». No reconstruir una acción histórica a partir de una definición actual/editada. Extensión aditiva de filtro y proyección, con contrato/tests, antes de mantener el modal actual completo. |
| Reglas inteligentes humanas | No existe CRUD humano en routes/api.php ni OpenAPI. `sync/smart-rules` exige identidad Edge/device, entrega solo activas y omite nombre/deleted para gestión. | No usar credencial/feed de dispositivo desde Desktop ni equiparar Automatizaciones con umbrales. Falta API humana aditiva de gestión versionada con validaciones del dominio v7. |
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

## Vista/editor opcionales:f6fa780 LOCAL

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
aceptación visual manual/backend desplegado. Su publicación/CI propia pendiente.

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
2. Push controller76539fb/053f828 cumplido; CI39500819490 bloqueada por cuota
   también. Publicar f6fa780/continuidad solo con nueva autorización y verificar
   su CI propia; la del controller no cubre vistas nuevas.
3. Listado/crear/editar opcionales ya conectados. Historial aún bloqueado: seguir
   con auditoría y extensión aditiva mínima de filtro/proyección por regla.
   No reconstruir acción histórica desde definición actual, habilitar ejecución
   ni tocar Main por inferencia.
4. Cubrir filtro/proyección de ejecuciones y CRUD humano Smart Rules con
   extensiones aditivas diseñadas/probadas, conservando feed Edge existente.
   Wiring UI conserva refresco automático y no presenta páginas parciales
   como totales ni errores como ausencia. No registrar esto como implementado.
5. Completar ports/cuentas/root/cámara; sincronización/runner de horarios y
   autoridad OFF/offline siguen con sus gates y evidencia separada antes de
   habilitar control productivo. #27/Fase31 no se cierra con este lector.
